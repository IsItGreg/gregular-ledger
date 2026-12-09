import unittest
import server
import test_engine as engine

class BreakdownTests(unittest.TestCase):
    setUp=engine.EngineTests.setUp
    tearDown=engine.EngineTests.tearDown
    account=engine.EngineTests.account
    transaction=engine.EngineTests.transaction

    def test_serialized_parts_reconcile_splits_refunds_and_reimbursements(self):
        purchase=self.transaction(-10001)
        server.update_tx(self.db,purchase,{'allocations':[{'category_id':'groceries','amount':'60.00'},{'category_id':'shopping','amount':'40.01'}]})
        receipt=self.transaction(3000,'reimbursement',None,date='2026-11-02')
        server.create_link(self.db,{'kind':'reimbursement','from_id':receipt,'to_id':purchase,'amount':'30.00'})
        refund=self.transaction(1000,'refund','groceries')
        self.transaction(-99999,duplicate_state='pending')
        data=server.bootstrap(self.db,'2026-10')
        totals={key:0 for key in ('needs','wants','uncategorized')}
        for tx in data['transactions']:
            if tx['date'].startswith('2026-10'):
                for part in tx['spending_parts']:
                    totals[part['bucket']]+=part['amount']
        for key,amount in totals.items():self.assertEqual(amount,data['summary']['amounts'][key])
        self.assertEqual(sum(totals.values()),6001)

    def test_savings_detail_counts_paired_flows_once_and_unrepresented_contributions(self):
        self.account('saving','savings')
        source=self.transaction(-50000,'savings_contribution',None)
        dest=self.transaction(50000,'transfer',None,account='saving')
        server.create_link(self.db,{'kind':'transfer','from_id':source,'to_id':dest})
        other=self.transaction(-7000,'savings_contribution',None)
        withdrawal=self.transaction(-2000,'transfer',None,account='saving')
        result=server.summary(self.db,'2026-10')
        self.assertEqual(sum(p['amount'] for p in result['savings_activity']),result['imported_savings'])
        self.assertEqual(result['savings'],55000)
        self.assertNotIn(source,[p['transaction_id'] for p in result['savings_activity']])
        self.db.execute('INSERT INTO monthly_inputs VALUES (?,?,?)',('2026-10',None,60000))
        result=server.summary(self.db,'2026-10')
        self.assertEqual(result['savings'],60000)
        self.assertEqual(sum(p['amount'] for p in result['savings_activity']),55000)
