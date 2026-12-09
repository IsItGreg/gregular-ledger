import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import manage
import server
import test_engine as engine

APPLE = engine.APPLE


class HouseholdTests(unittest.TestCase):
    setUp = engine.EngineTests.setUp
    tearDown = engine.EngineTests.tearDown
    account = engine.EngineTests.account
    transaction = engine.EngineTests.transaction
    import_file = engine.EngineTests.import_file
    def test_owner_scopes_include_shared_once(self):
        self.account('partner', 'credit')
        self.account('shared', 'checking')
        self.db.execute('UPDATE accounts SET owner="partner" WHERE id="partner"')
        self.db.execute('UPDATE accounts SET owner="shared" WHERE id="shared"')
        self.transaction(-1000)
        self.transaction(-2000, account='partner')
        self.transaction(-3000, account='shared')
        amounts = {owner: server.summary(self.db, '2026-10', owner)['spent'] for owner in ('all', 'me', 'partner', 'shared')}
        self.assertEqual(amounts, {'all': 6000, 'me': 1000, 'partner': 2000, 'shared': 3000})

    def test_transaction_override_survives_account_owner_change(self):
        first = self.transaction(-1000)
        second = self.transaction(-2000)
        server.update_tx(self.db, second, {'owner': 'partner'})
        self.db.execute('UPDATE accounts SET owner="shared" WHERE id="card"')
        rows = {t['id']: t for t in server.tx_list(self.db)}
        self.assertEqual(rows[first]['owner'], 'shared')
        self.assertEqual(rows[second]['owner'], 'partner')
        self.assertEqual(server.summary(self.db, '2026-10', 'partner')['spent'], 2000)
        server.update_tx(self.db, second, {'owner': None})
        self.assertEqual(server.summary(self.db, '2026-10', 'shared')['spent'], 3000)

    def test_invalid_owner_is_rejected(self):
        tx = self.transaction(-1000)
        with self.assertRaises(server.ValidationError):
            server.update_tx(self.db, tx, {'owner': 'someone-else'})
        with self.assertRaises(server.ValidationError):
            server.summary(self.db, '2026-10', 'someone-else')

    def test_household_manual_input_does_not_leak_into_personal_view(self):
        self.transaction(100000, 'income', None)
        self.db.execute('INSERT INTO monthly_inputs VALUES (?,?,?)', ('2026-10', 200000, 50000))
        self.db.execute('INSERT INTO scoped_monthly_inputs VALUES (?,?,?,?)', ('2026-10', 'partner', 300000, 75000))
        self.assertEqual(server.summary(self.db, '2026-10')['income'], 200000)
        self.assertEqual(server.summary(self.db, '2026-10', 'me')['income'], 100000)
        self.assertEqual(server.summary(self.db, '2026-10', 'partner')['income'], 300000)

    def test_direct_payroll_into_savings_then_withdrawal_counts_once(self):
        self.account('saving', 'savings')
        self.account('checking', 'checking')
        self.db.execute('UPDATE accounts SET last_four="1111" WHERE id="saving"')
        self.db.execute('UPDATE accounts SET last_four="2222" WHERE id="checking"')
        self.transaction(500000, 'income', None, account='saving', name='Payroll')
        self.transaction(-100000, 'transfer', None, account='saving', name='Withdrawal to Checking XXXXXXX2222')
        self.transaction(100000, 'transfer', None, account='checking', name='Deposit from Savings XXXXXXX1111')
        self.assertEqual(server.reconcile_transfers(self.db)['paired'], 1)
        s = server.summary(self.db, '2026-10')
        self.assertEqual((s['income'], s['savings'], s['spent']), (500000, 400000, 0))
        self.assertEqual(server.reconcile_transfers(self.db)['paired'], 0)

    def test_savings_direct_expense_and_card_payment_reduce_net_saved(self):
        self.account('saving', 'savings')
        self.transaction(100000, 'income', None, account='saving')
        self.transaction(-10000, 'expense', 'housing', account='saving')
        self.transaction(-20000, 'transfer', None, account='saving')
        summary = server.summary(self.db, '2026-10')
        self.assertEqual(summary['savings'], 70000)
        self.assertEqual(summary['spent'], 10000)

    def test_between_savings_accounts_does_not_create_savings(self):
        self.account('saving1', 'savings')
        self.account('saving2', 'savings')
        self.transaction(-10000, 'transfer', None, account='saving1')
        self.transaction(10000, 'transfer', None, account='saving2')
        self.assertEqual(server.summary(self.db, '2026-10')['savings'], 0)

    def test_cross_month_savings_transfer_uses_savings_posted_date(self):
        self.account('checking')
        self.account('saving', 'savings')
        source = self.transaction(-10000, 'transfer', None, account='checking', date='2026-09-30')
        dest = self.transaction(10000, 'transfer', None, account='saving', date='2026-10-01')
        server.create_link(self.db, {'kind':'transfer', 'from_id':source, 'to_id':dest})
        self.assertEqual(server.summary(self.db, '2026-09')['savings'], 0)
        self.assertEqual(server.summary(self.db, '2026-10')['savings'], 10000)

    def test_shared_savings_is_not_also_counted_in_personal_view(self):
        self.account('checking')
        self.account('saving', 'savings')
        self.db.execute('UPDATE accounts SET owner="shared" WHERE id="saving"')
        source = self.transaction(-10000, 'transfer', None, account='checking')
        dest = self.transaction(10000, 'transfer', None, account='saving')
        server.create_link(self.db, {'kind':'transfer', 'from_id':source, 'to_id':dest})
        self.assertEqual(server.summary(self.db, '2026-10', 'me')['savings'], 0)
        self.assertEqual(server.summary(self.db, '2026-10', 'shared')['savings'], 10000)
        self.assertEqual(server.summary(self.db, '2026-10')['savings'], 10000)

    def test_ambiguous_transfer_is_not_auto_paired(self):
        self.account('saving', 'savings')
        self.account('checking', 'checking')
        self.db.execute('UPDATE accounts SET last_four="1111" WHERE id="saving"')
        self.transaction(-10000, 'transfer', None, account='saving', name='Withdrawal')
        self.transaction(10000, 'transfer', None, account='checking', name='Deposit from Savings XXXXXXX1111')
        self.transaction(10000, 'transfer', None, account='checking', name='Deposit from Savings XXXXXXX1111')
        result = server.reconcile_transfers(self.db)
        self.assertEqual(result['paired'], 0)
        self.assertEqual(result['ambiguous'], 1)

    def test_equal_opposite_amounts_without_evidence_are_not_paired(self):
        self.account('checking')
        self.transaction(-10000, 'transfer', None, name='Outgoing')
        self.transaction(10000, 'transfer', None, account='checking', name='Incoming')
        self.assertEqual(server.reconcile_transfers(self.db)['paired'], 0)

    def test_card_payment_matches_correct_issuer(self):
        self.account('checking')
        self.account('other-card', 'credit')
        self.db.execute('UPDATE accounts SET provider="amex" WHERE id="card"')
        self.db.execute('UPDATE accounts SET provider="chase" WHERE id="other-card"')
        self.transaction(-10000, 'transfer', None, account='checking', name='Withdrawal from AMEX EPAYMENT ACH PMT')
        amex = self.transaction(10000, 'transfer', None, name='Payment thank you')
        chase = self.transaction(10000, 'transfer', None, account='other-card', name='Payment thank you')
        self.assertEqual(server.reconcile_transfers(self.db)['paired'], 1)
        self.assertTrue(next(t for t in server.tx_list(self.db) if t['id'] == amex)['links'])
        self.assertFalse(next(t for t in server.tx_list(self.db) if t['id'] == chase)['links'])

    def test_managed_import_is_idempotent_and_keeps_annotations(self):
        path = Path(self.tmp.name) / 'source.csv'
        path.write_text(APPLE)
        manifest = [{'path': str(path), 'name': 'Managed card', 'kind': 'credit', 'provider': 'apple', 'owner': 'me'}]
        results = manage.ingest(self.db, manifest, data_dir=self.tmp.name)
        self.assertEqual(results[0]['added'], 4)
        tx = server.tx_list(self.db)[0]
        server.update_tx(self.db, tx['id'], {'note': 'Keep this', 'owner': 'partner'})
        self.db.commit()
        repeated = manage.ingest(self.db, manifest, data_dir=self.tmp.name)
        self.assertTrue(repeated[0]['already_present'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM transactions').fetchone()[0], 4)
        kept = server.get_one(self.db, 'transactions', tx['id'])
        self.assertEqual((kept['note'], kept['owner']), ('Keep this', 'partner'))

    def test_cardholder_assignment_preserves_explicit_override(self):
        first = self.transaction(-1000, raw_row=json.dumps({'Card Member': 'Example Partner'}))
        second = self.transaction(-2000, raw_row=json.dumps({'Card Member': 'Example Partner'}), owner='shared')
        self.assertEqual(manage.assign_cardholders(self.db, {'Example Partner': 'partner'}), 1)
        rows = {t['id']: t['owner'] for t in server.tx_list(self.db)}
        self.assertEqual(rows[first], 'partner')
        self.assertEqual(rows[second], 'shared')

    def test_category_refresh_keeps_manual_categories_and_splits(self):
        tx = self.transaction(-1000, category='shopping', name='Example Train', raw_row=json.dumps({'Category': 'Transportation-Rail Services'}), reviewed=0)
        edited = self.transaction(-2000, category='shopping', name='Example Train', category_source='you', reviewed=0)
        self.assertEqual(manage.categorize(self.db), 1)
        rows = {t['id']: t for t in server.tx_list(self.db)}
        self.assertEqual(rows[tx]['category_id'], 'transport')
        self.assertEqual(rows[edited]['category_id'], 'shopping')

    def test_managed_type_rules_preserve_decisions_and_signs(self):
        self.db.execute('UPDATE accounts SET provider="capitalone_bank" WHERE id="card"')
        outgoing = self.transaction(-10000, name='Withdrawal from Example Investments', reviewed=0)
        reviewed = self.transaction(-20000, name='Withdrawal from Example Investments', reviewed=1)
        edited = self.transaction(-30000, name='Withdrawal from Example Investments', reviewed=0, category_source='you')
        incoming = self.transaction(10000, 'income', None, name='Deposit from Example Investments', reviewed=0)
        rules = [{'provider':'capitalone_bank','pattern':'Example Investments','type':'savings_contribution','review':True}]
        self.assertEqual(manage.apply_transaction_rules(self.db, rules), 1)
        rows = {t['id']: t for t in server.tx_list(self.db)}
        self.assertEqual(rows[outgoing]['type'], 'savings_contribution')
        self.assertEqual(rows[outgoing]['review_reason'], 'Confirm transaction type')
        self.assertEqual(rows[reviewed]['type'], 'expense')
        self.assertEqual(rows[edited]['type'], 'expense')
        self.assertEqual(rows[incoming]['type'], 'income')
        self.assertEqual(manage.apply_transaction_rules(self.db, rules), 0)

    def test_bank_balance_uses_latest_row_on_same_day(self):
        self.account('checking')
        self.transaction(1000, 'income', None, account='checking', raw_row=json.dumps({'Balance': '100.00'}), source_row=2)
        self.transaction(500, 'income', None, account='checking', raw_row=json.dumps({'Balance': '90.00'}), source_row=3)
        account = next(a for a in server.summary(self.db, '2026-10')['coverage'] if a['id'] == 'checking')
        self.assertEqual(account['balance'], 10000)

    def test_surplus_deducts_all_spending_without_deducting_savings_again(self):
        self.account('checking')
        self.account('saving', 'savings')
        self.transaction(500000, 'income', None, account='checking')
        self.transaction(-200000, 'expense', 'housing')
        self.transaction(-50000, 'expense', 'travel')
        self.transaction(-25000, 'expense', None)
        source = self.transaction(-100000, 'transfer', None, account='checking')
        dest = self.transaction(100000, 'transfer', None, account='saving')
        server.create_link(self.db, {'kind': 'transfer', 'from_id': source, 'to_id': dest})
        s = server.summary(self.db, '2026-10')
        self.assertEqual((s['spent'], s['surplus'], s['savings']), (275000, 225000, 100000))
        self.assertEqual(s['history'][-1]['surplus'], 225000)

    def test_surplus_keeps_shortfalls_negative_and_refunds_reduce_costs(self):
        self.transaction(100000, 'income', None)
        self.transaction(-150000, 'expense', 'housing')
        self.transaction(10000, 'refund', 'housing')
        self.assertEqual(server.summary(self.db, '2026-10')['surplus'], -40000)

    def test_savings_override_and_legacy_targets_do_not_cap_surplus(self):
        self.transaction(100000, 'income', None)
        self.transaction(-10000, 'expense', 'housing')
        self.db.execute('INSERT INTO monthly_inputs VALUES (?,?,?)', ('2026-10', None, 20000))
        self.db.execute('UPDATE settings SET value=? WHERE key="targets"', (json.dumps({'needs':50,'savings':20,'wants':30}),))
        s = server.summary(self.db, '2026-10')
        self.assertEqual((s['surplus'], s['savings']), (90000, 20000))

    def test_surplus_in_personal_views_adds_up_to_household(self):
        self.account('partner')
        self.db.execute('UPDATE accounts SET owner="partner" WHERE id="partner"')
        self.transaction(200000, 'income', None)
        self.transaction(-50000, 'expense', 'housing')
        self.transaction(100000, 'income', None, account='partner')
        self.transaction(-20000, 'expense', None, account='partner')
        self.assertEqual(server.summary(self.db, '2026-10')['surplus'], 230000)
        self.assertEqual(server.summary(self.db, '2026-10', 'me')['surplus'], 150000)
        self.assertEqual(server.summary(self.db, '2026-10', 'partner')['surplus'], 80000)

    def test_patterns_exclude_missing_months_and_include_category_zero_months(self):
        self.transaction(100000, 'income', None, date='2020-07-01')
        self.transaction(-30000, 'expense', 'travel', date='2020-07-02')
        self.transaction(100000, 'income', None, date='2020-09-01')
        self.transaction(-10000, 'expense', 'groceries', date='2020-09-02')
        p = server.spending_patterns(self.db, 3, end_month='2020-09')
        self.assertEqual(p['missing_months'], ['2020-08'])
        self.assertEqual(p['recorded_months'], 2)
        self.assertEqual(p['averages']['spent'], 20000)
        self.assertEqual(p['totals']['needs'], 10000)
        self.assertEqual(p['totals']['wants'], 30000)
        self.assertEqual(p['averages']['needs'], 5000)
        self.assertEqual(p['averages']['wants'], 15000)
        travel = next(c for c in p['categories'] if c['id']=='travel')
        self.assertEqual(travel['average'], 15000)
        self.assertEqual((travel['prior_average'], travel['latest'], travel['change']), (30000,0,-30000))

    def test_patterns_default_excludes_current_incomplete_month(self):
        today = server.dt.date.today()
        self.transaction(-50000, date=today.isoformat())
        p = server.spending_patterns(self.db, 3)
        self.assertEqual(p['end_month'], (today.replace(day=1)-server.dt.timedelta(days=1)).strftime('%Y-%m'))
        self.assertEqual(p['totals']['spent'], 0)
        self.assertIsNone(p['averages']['spent'])
        self.assertIsNone(p['averages']['needs'])
        self.assertIsNone(p['averages']['wants'])
        with self.assertRaises(server.ValidationError):
            server.spending_patterns(self.db, 3, end_month=today.strftime('%Y-%m'))
        with self.assertRaises(server.ValidationError):
            server.spending_patterns(self.db, 5)

    def test_patterns_preserve_splits_refunds_and_do_not_add_groups_twice(self):
        purchase = self.transaction(-30000, date='2020-06-03')
        server.update_tx(self.db, purchase, {'allocations':[{'category_id':'groceries','amount':'100.00'},{'category_id':'travel','amount':'200.00'}]})
        receipt = self.transaction(15000, 'reimbursement', None, date='2020-10-01')
        server.create_link(self.db, {'kind':'reimbursement','from_id':receipt,'to_id':purchase,'amount':'150.00'})
        later = self.transaction(-10000, 'expense', 'travel', date='2020-09-02')
        self.db.execute('INSERT INTO groups (id,name) VALUES (?,?)', ('trip','Trip'))
        self.db.executemany('INSERT INTO transaction_groups VALUES (?,?)', [(purchase,'trip'),(later,'trip')])
        self.db.execute('INSERT INTO groups (id,name) VALUES (?,?)', ('project','Overlapping project'))
        self.db.executemany('INSERT INTO transaction_groups VALUES (?,?)', [(purchase,'project'),(later,'project')])
        self.db.commit()
        p = server.spending_patterns(self.db, 3, end_month='2020-09')
        self.assertEqual(p['totals']['spent'], 10000)
        self.assertEqual(len(p['groups']), 2)
        self.assertEqual(p['groups'][0]['net'], 25000)
        self.assertEqual(p['groups'][0]['period_net'], 10000)
        earlier = server.spending_patterns(self.db, 6, end_month='2020-09')
        self.assertEqual(earlier['totals']['spent'], 25000)
        self.assertEqual(sum(c['total'] for c in earlier['categories']), 25000)
        self.assertEqual(earlier['averages']['needs'], 2500)
        self.assertEqual(earlier['averages']['wants'], 10000)

    def test_pattern_bucket_averages_include_net_credits_and_uncategorized_spending(self):
        self.transaction(-1000, 'expense', 'groceries', date='2020-07-01')
        self.transaction(3000, 'refund', 'groceries', date='2020-09-01')
        self.transaction(-4000, 'expense', 'shopping', date='2020-09-02')
        self.transaction(-500, 'expense', None, date='2020-09-03')
        p = server.spending_patterns(self.db, 3, end_month='2020-09')
        self.assertEqual(p['recorded_months'], 2)
        self.assertEqual(p['averages']['needs'], -1000)
        self.assertEqual(p['averages']['wants'], 2000)
        self.assertEqual(p['averages']['uncategorized'], 250)
        self.assertEqual(sum(p['totals'][k] for k in ('needs','wants','uncategorized')), p['totals']['spent'])

    def test_patterns_scope_owner_and_hide_comparison_without_final_month(self):
        self.account('partner')
        self.db.execute('UPDATE accounts SET owner="partner" WHERE id="partner"')
        self.transaction(-10000, date='2020-07-01')
        self.transaction(-50000, date='2020-07-01', account='partner')
        p = server.spending_patterns(self.db, 3, owner='me', end_month='2020-09')
        self.assertEqual(p['totals']['spent'], 10000)
        self.assertEqual(p['changes'], [])
        self.assertEqual(server.spending_patterns(self.db, 3, owner='partner', end_month='2020-09')['totals']['spent'], 50000)


if __name__ == '__main__':
    unittest.main()
