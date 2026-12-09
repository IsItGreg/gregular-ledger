import unittest

import server
import test_engine as engine


class IncomeTests(unittest.TestCase):
    setUp=engine.EngineTests.setUp
    tearDown=engine.EngineTests.tearDown
    transaction=engine.EngineTests.transaction
    account=engine.EngineTests.account
    import_file=engine.EngineTests.import_file

    def test_statement_suggestions_are_limited_and_do_not_write_metadata(self):
        payroll=self.transaction(10000,'income',None,name='Deposit from EXAMPLE PAYROLL')
        interest=self.transaction(125,'income',None,name='Monthly Interest Paid')
        ambiguous=self.transaction(50000,'income',None,name='Check Deposit (Mobile)')
        rows={tx['id']:tx for tx in server.tx_list(self.db)}
        self.assertEqual((rows[payroll]['income_source'],rows[payroll]['income_frequency']),('job_pay','unclassified'))
        self.assertEqual((rows[interest]['income_source'],rows[interest]['income_frequency']),('interest','recurring'))
        self.assertEqual(rows[ambiguous]['income_source'],'unclassified')
        self.assertTrue(rows[interest]['income_source_suggested'])
        self.assertIsNone(server.get_one(self.db,'transactions',interest)['income_source'])

    def test_job_income_and_timing_are_independent_and_overrides_win(self):
        bonus=self.transaction(50000,'income',None,name='EXAMPLE PAYROLL')
        server.update_tx(self.db,bonus,{'income_source':'job_pay','income_frequency':'one_off'})
        row=server.tx_list(self.db)[0]
        self.assertEqual((row['income_source'],row['income_frequency']),('job_pay','one_off'))
        self.assertFalse(row['income_source_suggested'])
        server.update_tx(self.db,bonus,{'income_source':'unclassified','income_frequency':'unclassified'})
        self.assertEqual(server.tx_list(self.db)[0]['income_source'],'unclassified')
        server.update_tx(self.db,bonus,{'income_source':None})
        self.assertEqual(server.tx_list(self.db)[0]['income_source'],'job_pay')

    def test_breakdowns_preserve_totals_and_exclude_transfers_and_reimbursements(self):
        self.transaction(100000,'income',None,income_source='job_pay',income_frequency='recurring')
        self.transaction(30000,'income',None,income_source='gift',income_frequency='one_off')
        self.transaction(500000,'income',None,income_source='equity',income_frequency='one_off')
        self.transaction(5000,'transfer',None,income_source='gift',income_frequency='one_off')
        self.transaction(5000,'reimbursement',None,income_source='job_pay',income_frequency='recurring')
        self.transaction(100,'income',None,name='Monthly Interest Paid')
        totals=server.summary(self.db,'2026-10')
        self.assertEqual(totals['income'],630100)
        self.assertEqual(sum(totals['income_sources'].values()),totals['income'])
        self.assertEqual(totals['income_sources']['interest'],100)
        self.assertEqual(totals['income_frequencies']['recurring'],100100)
        self.assertEqual(totals['income_frequencies']['one_off'],530000)

    def test_person_and_patterns_breakdowns_use_the_same_recorded_period(self):
        self.account('partner')
        self.db.execute("UPDATE accounts SET owner='partner' WHERE id='partner'")
        self.transaction(10000,'income',None,date='2020-08-01',income_source='job_pay',income_frequency='recurring')
        self.transaction(5000,'income',None,date='2020-09-01',income_source='gift',income_frequency='one_off',account='partner')
        me=server.spending_patterns(self.db,3,'me','2020-09')
        all_people=server.spending_patterns(self.db,3,'all','2020-09')
        self.assertEqual(me['totals']['income_sources']['gift'],0)
        self.assertEqual(all_people['totals']['income_sources']['gift'],5000)
        self.assertEqual(sum(all_people['totals']['income_sources'].values()),all_people['totals']['income'])

    def test_manual_monthly_total_does_not_invent_source_allocations(self):
        self.transaction(10000,'income',None,income_source='job_pay')
        self.db.execute('INSERT INTO monthly_inputs VALUES (?,?,?)',('2026-10',50000,None))
        totals=server.summary(self.db,'2026-10')
        self.assertEqual(totals['income'],50000)
        self.assertEqual(sum(totals['income_sources'].values()),10000)
        self.assertTrue(totals['manual_income'])

    def test_invalid_metadata_does_not_change_transaction(self):
        expense=self.transaction(-1000)
        income=self.transaction(1000,'income',None)
        for tx,body in ((expense,{'income_source':'gift'}),(income,{'income_source':'bogus'}),
                        (income,{'income_frequency':[]}),(income,{'income_source':'job_pay','income_frequency':'weekly'})):
            before=server.get_one(self.db,'transactions',tx)
            with self.assertRaises(server.ValidationError):server.update_tx(self.db,tx,body)
            self.assertEqual(server.get_one(self.db,'transactions',tx),before)

    def test_metadata_survives_reimport_without_changing_source_identity(self):
        content='Date,Description,Amount\n10/01/2026,EXAMPLE PAYROLL,1000\n'
        self.account('checking')
        self.import_file(content,account='checking',provider='generic')
        tx=server.tx_list(self.db)[0]
        server.update_tx(self.db,tx['id'],{'income_source':'job_pay','income_frequency':'one_off'})
        self.db.commit()
        self.import_file(content,account='checking',provider='generic')
        after=server.get_one(self.db,'transactions',tx['id'])
        self.assertEqual((after['income_source'],after['income_frequency']),('job_pay','one_off'))
        for field in ('amount','fingerprint','raw_row','date','account_id'):
            self.assertEqual(after[field],tx[field])
