import unittest
import server
import test_engine as engine


class SavingsDestinationTests(unittest.TestCase):
    setUp = engine.EngineTests.setUp
    tearDown = engine.EngineTests.tearDown
    account = engine.EngineTests.account
    transaction = engine.EngineTests.transaction

    def test_m1_is_a_destination_and_not_checking_or_spending(self):
        self.account('checking', 'checking')
        tx = self.transaction(-10000, 'savings_contribution', None, account='checking',
                              name='Withdrawal from M1 PAYMENTS', date='2020-09-03')
        p = server.spending_patterns(self.db, 3, end_month='2020-09')
        self.assertEqual(p['totals']['spent'], 0)
        self.assertEqual(p['savings']['net'], 10000)
        destination = p['savings']['destinations'][0]
        self.assertEqual(destination['destination_name'], 'M1')
        self.assertEqual(destination['destination_id'], 'external:me:m1')
        self.assertEqual(destination['transaction_ids'], [tx])
        self.assertEqual(destination['average'], 10000)
        data = server.bootstrap(self.db, '2020-09')
        self.assertEqual(next(t for t in data['transactions'] if t['id']==tx)['savings_parts'][0]['destination_name'], 'M1')

    def test_relocating_savings_to_external_fidelity_is_not_a_savings_loss(self):
        self.account('saving', 'savings')
        tx = self.transaction(-58500, 'savings_contribution', None, account='saving',
                              name='Withdrawal from FID BKG SVC LLC MONEYLINE', date='2020-09-03')
        s = server.summary(self.db, '2020-09')
        self.assertEqual(s['savings'], 0)
        self.assertEqual(s['spent'], 0)
        parts = s['savings_activity']
        self.assertEqual(len(parts), 2)
        self.assertEqual({p['destination_name']:p['amount'] for p in parts}, {'saving':-58500, 'Fidelity':58500})
        self.assertEqual({p['transaction_id'] for p in parts}, {tx})
        p = server.spending_patterns(self.db, 3, end_month='2020-09')['savings']
        self.assertEqual((p['added'],p['withdrawn'],p['net']), (58500,58500,0))

    def test_imported_counterparts_count_once_and_cross_month_follows_savings_posting(self):
        self.account('checking', 'checking')
        self.account('saving', 'savings')
        source = self.transaction(-10000, 'savings_contribution', None, account='checking', date='2020-07-31')
        dest = self.transaction(10000, 'transfer', None, account='saving', date='2020-08-01')
        server.create_link(self.db, {'kind':'transfer','from_id':source,'to_id':dest})
        self.assertEqual(server.summary(self.db, '2020-07')['savings'], 0)
        self.assertEqual(server.summary(self.db, '2020-08')['savings'], 10000)
        p = server.spending_patterns(self.db, 3, end_month='2020-09')['savings']
        self.assertEqual(p['net'],10000)
        self.assertEqual(len(p['destinations']),1)
        self.assertEqual(p['destinations'][0]['destination_account_id'],'saving')

    def test_two_imported_savings_accounts_do_not_create_external_contributions(self):
        self.account('saving', 'savings')
        self.account('broker', 'investment')
        source = self.transaction(-10000, 'savings_contribution', None, account='saving')
        dest = self.transaction(10000, 'transfer', None, account='broker')
        server.create_link(self.db, {'kind':'transfer','from_id':source,'to_id':dest})
        parts = server.summary(self.db,'2026-10')['savings_activity']
        self.assertEqual(sum(p['amount'] for p in parts),0)
        self.assertEqual(len(parts),2)
        self.assertTrue(all(not p['external'] for p in parts))

    def test_external_withdrawals_reduce_the_provider_total(self):
        self.transaction(-10000,'savings_contribution',None,name='Withdrawal from M1 PAYMENTS',date='2020-09-01')
        self.transaction(2500,'savings_withdrawal',None,name='Deposit from M1 PAYMENTS',date='2020-09-02')
        p = server.spending_patterns(self.db,3,end_month='2020-09')['savings']
        self.assertEqual((p['added'],p['withdrawn'],p['net']),(10000,2500,7500))
        self.assertEqual(len(p['destinations']),1)

    def test_provider_names_do_not_reclassify_purchases_and_unknown_destinations_stay_unspecified(self):
        self.transaction(-1000,'expense','shopping',name='M1 PAYMENTS',date='2020-09-01')
        self.transaction(-2000,'savings_contribution',None,name='Unspecified transfer',date='2020-09-02')
        p = server.spending_patterns(self.db,3,end_month='2020-09')
        self.assertEqual(p['totals']['spent'],1000)
        self.assertEqual(p['savings']['net'],2000)
        self.assertEqual(p['savings']['destinations'][0]['destination_name'],'Other savings / investments')

    def test_owner_scopes_and_recorded_month_denominator_match_patterns(self):
        self.account('partner')
        self.db.execute("UPDATE accounts SET owner='partner' WHERE id='partner'")
        self.transaction(-10000,'savings_contribution',None,name='Withdrawal from M1 PAYMENTS',date='2020-07-01')
        self.transaction(1000,'income',None,date='2020-09-01')
        self.transaction(-40000,'savings_contribution',None,name='Withdrawal from M1 PAYMENTS',date='2020-09-01',account='partner')
        me = server.spending_patterns(self.db,3,'me','2020-09')
        all_people = server.spending_patterns(self.db,3,'all','2020-09')
        self.assertEqual(me['recorded_months'],2)
        self.assertEqual(me['savings']['average'],5000)
        self.assertEqual(me['savings']['destinations'][0]['average'],5000)
        self.assertEqual(all_people['savings']['net'],50000)
        self.assertEqual(len(all_people['savings']['destinations']),2)
        self.assertEqual({r['destination_owner'] for r in all_people['savings']['destinations']},{'me','partner'})

    def test_manual_override_is_not_assigned_to_an_invented_account(self):
        self.transaction(-10000,'savings_contribution',None,name='Withdrawal from M1 PAYMENTS',date='2020-09-01')
        self.db.execute('INSERT INTO monthly_inputs VALUES (?,?,?)',('2020-09',None,50000))
        p = server.spending_patterns(self.db,3,end_month='2020-09')['savings']
        self.assertEqual(p['net'],10000)
        self.assertEqual(p['manual_adjustment'],40000)
        self.assertEqual(sum(r['net'] for r in p['destinations']),10000)
