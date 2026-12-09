import unittest
import server,manage
import test_engine as engine

class ManagedImportTests(unittest.TestCase):
    setUp=engine.EngineTests.setUp
    tearDown=engine.EngineTests.tearDown
    account=engine.EngineTests.account
    transaction=engine.EngineTests.transaction

    def test_exact_rows_reserve_old_candidates_before_fuzzy_matching(self):
        content='Transaction Date,Posted Date,Card No.,Description,Category,Debit,Credit\n10/21/2026,10/22/2026,1234,MTA*NYCT PAYGO,Transport,3.00,\n'
        parsed=server.parse_csv(content,'capitalone',account_kind='credit')
        draft=server.preview_import(self.db,{'account_id':'card','filename':'old.csv','content':content,'provider':'capitalone'})
        server.commit_import(self.db,{'draft_id':draft['draft_id']},data_dir=self.tmp.name)
        overlap='Transaction Date,Posted Date,Card No.,Description,Category,Debit,Credit\n10/21/2026,10/23/2026,1234,MTA*NYCT PAYGO,Transport,3.00,\n10/21/2026,10/22/2026,1234,MTA*NYCT PAYGO,Transport,3.00,\n'
        new=server.preview_import(self.db,{'account_id':'card','filename':'old.csv','content':overlap,'provider':'capitalone'})
        self.assertEqual([r['status'] for r in new['plan']],['new','exact_match'])
        result=server.commit_import(self.db,{'draft_id':new['draft_id'],'decisions':{'3':'skip'}},data_dir=self.tmp.name)
        self.assertEqual(result['added'],1);self.assertEqual(result['pending'],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM transactions').fetchone()[0],2)

    def test_similar_row_without_an_exact_export_counterpart_stays_for_review(self):
        old='Date,Description,Amount\n10/21/2026,Example shop,-3.00\n'
        draft=server.preview_import(self.db,{'account_id':'card','filename':'old.csv','content':old,'provider':'generic'})
        server.commit_import(self.db,{'draft_id':draft['draft_id']},data_dir=self.tmp.name)
        new=server.preview_import(self.db,{'account_id':'card','filename':'new.csv','content':'Date,Description,Amount\n10/22/2026,Example shop,-3.00\n','provider':'generic'})
        self.assertEqual(new['plan'][0]['status'],'possible_duplicate')

    def test_known_bank_credit_card_payments_are_transfers(self):
        for payee in ['Withdrawal from CAPITAL ONE CRCARDPMT','Withdrawal from WELLS FARGO CARD BPPYMT']:
            content='Account Number,Transaction Description,Transaction Date,Transaction Type,Transaction Amount,Balance\n1234,'+payee+',10/21/2026,Debit,100,1000\n'
            self.assertEqual(server.parse_csv(content,'auto',account_kind='checking')['rows'][0]['type'],'transfer')

    def test_history_suggestions_touch_only_new_rows_and_preserve_explicit_rules(self):
        first=self.transaction(-1000,category='groceries',name='Known market',category_source='you')
        second=self.transaction(-2000,category='groceries',name='Known market',category_source='you')
        new=self.transaction(-3000,category=None,name='Known market',reviewed=0)
        protected=self.transaction(-4000,category='shopping',name='Known market',category_source='rule',reviewed=0)
        result=manage.suggest_categories_from_history(self.db,{new,protected})
        self.assertEqual([r['id'] for r in result],[new])
        self.assertEqual(server.get_one(self.db,'transactions',new)['category_id'],'groceries')
        self.assertEqual(server.get_one(self.db,'transactions',new)['reviewed'],0)
        self.assertEqual(server.get_one(self.db,'transactions',protected)['category_id'],'shopping')
        self.assertEqual(server.get_one(self.db,'transactions',first)['category_source'],'you')

    def test_ambiguous_payees_and_split_history_do_not_teach_blanket_categories(self):
        self.transaction(-1000,name='Amazon',category_source='you')
        self.transaction(-1000,name='Amazon',category_source='you')
        new=self.transaction(-1000,name='Amazon',category=None,reviewed=0)
        self.assertEqual(manage.suggest_categories_from_history(self.db,{new}),[])
        self.transaction(-1000,name='Mixed shop',category='groceries',category_source='you')
        self.transaction(-1000,name='Mixed shop',category='shopping',category_source='you')
        mixed=self.transaction(-1000,name='Mixed shop',category=None,reviewed=0)
        self.assertEqual(manage.suggest_categories_from_history(self.db,{mixed}),[])
