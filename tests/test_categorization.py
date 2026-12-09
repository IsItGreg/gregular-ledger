import json
import unittest

import manage
import server
import test_engine as engine


class CategorizationTests(unittest.TestCase):
    setUp = engine.EngineTests.setUp
    tearDown = engine.EngineTests.tearDown
    transaction = engine.EngineTests.transaction
    account = engine.EngineTests.account

    def test_convenience_stores_are_not_assumed_to_be_fuel(self):
        for merchant in ('7-ELEVEN 33616','7ELEVEN #123','CUMBERLAND FARMS 020'):
            for hint in ('Gas/Automotive','Transportation-Fuel','Grocery'):
                with self.subTest(merchant=merchant,hint=hint):
                    decision=server.category_decision(self.db,merchant,merchant,hint)
                    self.assertIsNone(decision['category_id'])
                    self.assertIn('Convenience-store',decision['reason'])

    def test_explicit_rule_overrides_convenience_store_ambiguity(self):
        server.save_rule(self.db,dict(pattern='7-ELEVEN',category_id='groceries'))
        self.assertEqual(server.classify(self.db,'7-ELEVEN 33616','7-ELEVEN 33616','Gas/Automotive'),('groceries','rule'))

    def test_keywords_do_not_match_inside_other_words(self):
        self.assertEqual(server.classify(self.db,'Zelle money sent to Geraldine Osorio',''),(None,''))
        self.assertEqual(server.classify(self.db,'Current Coffee',''),('dining-coffee','suggestion'))
        self.assertEqual(server.classify(self.db,'SKI RENTAL SHOP',''),(None,''))
        self.assertEqual(server.classify(self.db,'VISTA BAHN SKI RENTAVAIL CO',''),(None,''))
        self.assertEqual(server.classify(self.db,'RENT PAYMENT',''),('housing','suggestion'))
        self.assertEqual(server.classify(self.db,'ALDI #123',''),('groceries','suggestion'))

    def test_conflicting_keywords_are_not_resolved_alphabetically(self):
        decision=server.category_decision(self.db,'HOTEL RESTAURANT','')
        self.assertIsNone(decision['category_id'])
        self.assertIn('different categories',decision['reason'])

    def test_bank_hints_are_specific_and_do_not_override_clear_merchants(self):
        for hint in ('Gas/Automotive','Other Travel','Merchandise & Supplies-Internet Purchase'):
            self.assertEqual(server.classify(self.db,'EXAMPLE SHOP','',hint),(None,''))
        self.assertEqual(server.classify(self.db,'MTA*NYCT PAYGO','','Other Travel'),('transport','suggestion'))
        self.assertEqual(server.classify(self.db,'EXAMPLE TRAIN','','Transportation-Rail Services'),('transport','bank suggestion'))
        self.assertEqual(server.classify(self.db,'EXAMPLE FOOD','','Restaurants'),('dining-coffee','bank suggestion'))

    def test_refresh_retracts_only_unsupported_automatic_suggestions(self):
        raw=json.dumps({'Category':'Gas/Automotive'})
        automatic=self.transaction(-363,name='7-ELEVEN 33616',category='transport',category_source='bank suggestion',raw_row=raw,reviewed=0,note='Keep note',tags='["trip"]')
        manual=self.transaction(-500,name='7-ELEVEN 33616',category='shopping',category_source='you',raw_row=raw,reviewed=0)
        confirmed=self.transaction(-600,name='7-ELEVEN 33616',category='transport',category_source='bank suggestion',raw_row=raw,reviewed=1)
        rule=self.transaction(-700,name='7-ELEVEN 33616',category='groceries',category_source='rule',raw_row=raw,reviewed=0)
        split=self.transaction(-800,name='7-ELEVEN 33616',category='transport',category_source='bank suggestion',raw_row=raw,reviewed=0)
        self.db.execute('INSERT INTO allocations (id,transaction_id,category_id,amount) VALUES (?,?,?,?)',(server.ident(),split,'groceries',800))
        before={row['id']:dict(row) for row in self.db.execute('SELECT * FROM transactions')}
        spent=server.summary(self.db,'2026-10')['spent']
        self.assertEqual(manage.categorize(self.db),1)
        for row in self.db.execute('SELECT * FROM transactions'):
            original=before[row['id']]
            if row['id']==automatic:
                self.assertIsNone(row['category_id'])
                changed={key for key in original if row[key]!=original[key]}
                self.assertEqual(changed,{'category_id','category_source'})
            else:
                self.assertEqual(dict(row),original)
        self.assertEqual(server.summary(self.db,'2026-10')['spent'],spent)
        tx=next(tx for tx in server.tx_list(self.db) if tx['id']==automatic)
        self.assertEqual(tx['bank_category'],'Gas/Automotive')
        self.assertIn('Convenience-store',tx['category_reason'])


if __name__=='__main__':
    unittest.main()
