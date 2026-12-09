import json
import unittest

import server
import test_engine as engine


class RuleTests(unittest.TestCase):
    setUp = engine.EngineTests.setUp
    tearDown = engine.EngineTests.tearDown
    account = engine.EngineTests.account
    transaction = engine.EngineTests.transaction
    import_file = engine.EngineTests.import_file

    def rent_rule(self, **extra):
        return dict({'pattern':'Example Landlord','match_type':'contains','match_field':'merchant_description',
                     'category_id':'housing','transaction_type':'expense','tags':['rent'],
                     'direction':'outgoing','account_id':'card','apply_existing':True}, **extra)

    def row(self, tx_id):
        return server.get_one(self.db, 'transactions', tx_id)

    def test_rent_backfill_counts_external_transfer_as_spending_and_preserves_source(self):
        tx = self.transaction(-123456, 'transfer', None, name='ACH TRANSFER TO EXAMPLE LANDLORD', reviewed=0,
                              tags=json.dumps(['shared']), note='Keep my note', raw_row='{"original":"unchanged"}')
        before = self.row(tx)
        preview = server.preview_rule(self.db, self.rent_rule())
        self.assertEqual((preview['matched'],preview['would_update']), (1,1))
        self.assertEqual(self.row(tx)['type'], 'transfer')
        result = server.save_rule(self.db, self.rent_rule())
        self.assertEqual(result['applied'], 1)
        after = self.row(tx)
        self.assertEqual((after['type'],after['category_id']), ('expense','housing'))
        self.assertEqual(json.loads(after['tags']), ['shared','rent'])
        for key in ('id','account_id','date','transaction_date','fingerprint','raw_row','amount','note'):
            self.assertEqual(before[key], after[key])
        self.assertEqual(server.summary(self.db, '2026-10')['spent'],123456)

    def test_future_import_type_tags_and_duplicate_detection(self):
        server.save_rule(self.db, self.rent_rule(apply_existing=False))
        csv = 'Date,Description,Amount\n10/01/2026,ACH TRANSFER TO EXAMPLE LANDLORD,-1234.56\n'
        result = self.import_file(csv, provider='generic')
        self.assertEqual(result['added'], 1)
        tx = server.tx_list(self.db)[0]
        self.assertEqual((tx['type'],tx['category_id'],tx['tags']), ('expense','housing',['rent']))
        self.assertEqual(self.import_file(csv,provider='generic')['added'],0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM transactions').fetchone()[0],1)

    def test_tag_only_rule_preserves_manual_category_and_merges_tags_idempotently(self):
        tx = self.transaction(-1000, name='Example Payee', category='groceries', category_source='you', tags='["existing"]')
        rule = {'pattern':'Example Payee','tags':['rent','rent'],'apply_existing':True,'include_reviewed':True}
        result = server.save_rule(self.db,rule)
        after = self.row(tx)
        self.assertEqual((after['category_id'],after['type'],after['category_source']), ('groceries','expense','you'))
        self.assertEqual(json.loads(after['tags']), ['existing','rent'])
        repeated = server.save_rule(self.db,dict(rule,id=result['id']),result['id'])
        self.assertEqual(repeated['applied'],0)

    def test_tag_only_rule_does_not_confirm_unknown_category(self):
        tx = self.transaction(-1000, name='Example Payee', category=None, reviewed=0)
        server.save_rule(self.db,{'pattern':'Example Payee','tags':['recurring'],'apply_existing':True})
        self.assertEqual(self.row(tx)['reviewed'],0)
        self.assertEqual(server.tx_list(self.db)[0]['review_reason'],'Choose category')

    def test_reviewed_and_manual_edits_require_explicit_inclusion(self):
        a = self.transaction(-1000,'transfer',None,name='Example Landlord',reviewed=1)
        b = self.transaction(-2000,'expense','shopping',name='Example Landlord',reviewed=0,category_source='you')
        p = server.preview_rule(self.db,self.rent_rule())
        self.assertEqual((p['would_update'],p['skipped_reviewed']), (0,2))
        self.assertEqual(server.save_rule(self.db,self.rent_rule())['applied'],0)
        self.assertEqual(server.save_rule(self.db,self.rent_rule(include_reviewed=True))['applied'],2)
        self.assertEqual((self.row(a)['category_id'],self.row(b)['category_id']), ('housing','housing'))

    def test_scoped_rule_uses_original_description_and_preserves_incoming_money(self):
        self.account('other')
        a = self.transaction(-1000,'transfer',None,name='My renamed payee',description='Example Landlord ref 1',reviewed=0)
        b = self.transaction(-1000,'transfer',None,name='Example Landlord',account='other',reviewed=0)
        c = self.transaction(1000,'income',None,name='Example Landlord',reviewed=0)
        self.assertEqual(server.save_rule(self.db,self.rent_rule(match_field='description'))['applied'],1)
        self.assertEqual(self.row(a)['type'],'expense')
        self.assertEqual(self.row(b)['type'],'transfer')
        self.assertEqual(self.row(c)['type'],'income')
        actions = server.rule_actions(self.db,{'merchant':'Example Landlord','description':'Example Landlord','amount':1000,'account_id':'card'})
        self.assertEqual(actions['tags'],[])

    def test_linked_type_changes_and_split_category_changes_are_protected(self):
        self.account('checking')
        linked = self.transaction(-10000,'transfer',None,name='Example Landlord',reviewed=0)
        counterpart = self.transaction(10000,'transfer',None,name='Other side',account='checking')
        server.create_link(self.db,{'kind':'transfer','from_id':linked,'to_id':counterpart})
        split = self.transaction(-10000,'expense',None,name='Example Landlord',reviewed=0)
        server.update_tx(self.db,split,{'allocations':[{'category_id':'groceries','amount':'100'}]})
        result = server.save_rule(self.db,self.rent_rule(include_reviewed=True))
        self.assertEqual((result['protected'],result['applied']), (2,0))
        self.assertEqual(self.row(linked)['type'],'transfer')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM links').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM allocations').fetchone()[0],1)
        tags = server.save_rule(self.db,{'pattern':'Example Landlord','tags':['recurring'],'apply_existing':True,'include_reviewed':True})
        self.assertEqual(tags['applied'],2)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM allocations').fetchone()[0],1)

    def test_rule_precedence_is_per_action_and_tag_union_is_deterministic(self):
        server.save_rule(self.db,self.rent_rule(apply_existing=False))
        server.save_rule(self.db,{'pattern':'Example Landlord','match_type':'exact','category_id':'other-needs','tags':['recurring']})
        actions = server.rule_actions(self.db,{'merchant':'Example Landlord','description':'x','amount':-1000,'account_id':'card'})
        self.assertEqual(actions, {'category_id':'other-needs','transaction_type':'expense','tags':['recurring','rent']})

    def test_pending_duplicates_and_unrelated_payees_are_not_changed(self):
        unrelated = self.transaction(-1000,name='Other Payee',reviewed=0)
        pending = self.transaction(-1000,name='Example Landlord',reviewed=0,duplicate_state='pending')
        server.save_rule(self.db,{'pattern':'Other Payee','category_id':'housing'})
        result = server.save_rule(self.db,self.rent_rule())
        self.assertEqual((result['protected'],result['applied']), (1,0))
        self.assertEqual(self.row(unrelated)['category_id'],'groceries')
        self.assertEqual(self.row(pending)['tags'],'[]')

    def test_invalid_rules_do_not_mutate_data(self):
        for body in ({'pattern':'!!!','tags':['rent']},{'pattern':'x'}, {'pattern':'x','tags':['a'*61]},
                     {'pattern':'x','transaction_type':'rent'},{'pattern':'x','tags':['rent'],'direction':'sideways'}):
            with self.assertRaises(server.ValidationError):
                server.save_rule(self.db,body)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM rules').fetchone()[0],0)

    def test_legacy_schema_migration_preserves_rule_ids_and_transactions(self):
        tx = self.transaction(-1000,name='Example',note='Keep me')
        self.db.execute('DROP TABLE rules')
        self.db.execute('''CREATE TABLE rules (id TEXT PRIMARY KEY,pattern TEXT NOT NULL,match_type TEXT NOT NULL,
                           category_id TEXT NOT NULL REFERENCES categories(id),created_at TEXT NOT NULL)''')
        self.db.execute('INSERT INTO rules VALUES (?,?,?,?,?)',('legacy','Example','exact','housing',server.now()))
        self.db.commit()
        server.initialize(self.db)
        rule = server.get_one(self.db,'rules','legacy')
        self.assertEqual((rule['category_id'],rule['match_field'],rule['tags']),('housing','merchant','[]'))
        self.assertEqual(server.classify(self.db,'Example','unrelated'),('housing','rule'))
        self.assertEqual(self.row(tx)['note'],'Keep me')
        server.save_rule(self.db,{'pattern':'Tag only','tags':['rent']})
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM rules').fetchone()[0],2)


if __name__=='__main__':
    unittest.main()
