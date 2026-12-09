import hashlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

import server


APPLE = '''Transaction Date,Clearing Date,Description,Merchant,Category,Type,Amount (USD)
10/01/2026,10/02/2026,WHOLE FOODS MARKET,Whole Foods,Groceries,Purchase,42.50
10/03/2026,10/04/2026,COFFEE PROJECT,Coffee Project,Food,Purchase,6.50
10/05/2026,10/05/2026,ONLINE PAYMENT THANK YOU,Payment,,Payment,100.00
10/06/2026,10/07/2026,MERCHANT REFUND,Merchant,,Refund,12.50
'''
CAPITAL = '''Transaction Date,Posted Date,Card No.,Description,Category,Debit,Credit
10/01/2026,10/02/2026,1234,AMAZON,Shopping,49.99,
10/03/2026,10/03/2026,1234,PAYMENT THANK YOU,Payment,,100.00
10/04/2026,10/05/2026,1234,RETURN,Shopping,,10.00
'''
AMEX = '''Date,Description,Card Member,Account #,Amount,Category
10/01/2026,DELTA AIR LINES,Someone,1001,250.00,Travel
10/03/2026,ONLINE PAYMENT THANK YOU,Someone,1001,-400.00,
10/04/2026,MERCHANT REFUND,Someone,1001,-12.00,
'''
CHASE = (Path(__file__).parent / 'fixtures' / 'chase.csv').read_text(encoding='utf-8')
CAPITAL_BANK = (Path(__file__).parent / 'fixtures' / 'capital-one-bank.csv').read_text(encoding='utf-8')


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = server.db_connect(data_dir=self.tmp.name)
        server.initialize(self.db)
        self.account('card', 'credit')

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def account(self, name, kind='checking'):
        self.db.execute('INSERT INTO accounts (id,name,provider,kind,created_at) VALUES (?,?,?,?,?)', (name, name, 'generic', kind, server.now()))
        self.db.commit()
        return name

    def transaction(self, amount, kind='expense', category='groceries', date='2026-10-01', account='card', name='Example', **extra):
        tx_id = server.ident()
        self.db.execute('''INSERT INTO transactions
          (id,account_id,date,transaction_date,description,merchant,amount,type,category_id,reviewed,fingerprint,created_at)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',
          (tx_id, account, date, date, name, name, amount, kind, category, 1, server.ident(), server.now()))
        if extra:
            self.db.execute('UPDATE transactions SET %s WHERE id=?' % ','.join(k+'=?' for k in extra), list(extra.values())+[tx_id])
        self.db.commit()
        return tx_id

    def import_file(self, content=APPLE, decisions=None, filename='file.csv', accept_errors=False, account='card', provider='auto'):
        draft = server.preview_import(self.db, {'account_id':account, 'filename':filename, 'content':content, 'provider':provider})
        result = server.commit_import(self.db, {'draft_id':draft['draft_id'], 'decisions':decisions or {}, 'accept_errors':accept_errors}, data_dir=self.tmp.name)
        return result

    def test_apple_signs_dates_and_types(self):
        p = server.parse_csv(APPLE)
        self.assertEqual(p['provider'], 'apple')
        self.assertEqual([r['amount'] for r in p['rows']], [-4250, -650, 10000, 1250])
        self.assertEqual([r['type'] for r in p['rows']], ['expense', 'expense', 'transfer', 'refund'])
        self.assertEqual(p['rows'][0]['date'], '2026-10-02')
        self.assertEqual(p['rows'][0]['transaction_date'], '2026-10-01')

    def test_capital_debit_credit(self):
        p = server.parse_csv(CAPITAL)
        self.assertEqual(p['provider'], 'capitalone')
        self.assertEqual([r['amount'] for r in p['rows']], [-4999, 10000, 1000])
        self.assertEqual(p['rows'][1]['type'], 'transfer')
        self.assertEqual(p['rows'][2]['type'], 'refund')

    def test_capital_bank_detection_direction_and_two_digit_dates(self):
        for provider in ('auto', 'capitalone', 'capitalone_bank', 'generic'):
            with self.subTest(provider=provider):
                parsed = server.parse_csv(CAPITAL_BANK, provider, account_kind='checking')
                self.assertEqual(parsed['errors'], [])
                self.assertFalse(parsed['needs_mapping'])
                self.assertEqual(len(parsed['rows']), 10)
                self.assertEqual(parsed['rows'][0]['date'], '2026-10-19')
                self.assertEqual([r['amount'] for r in parsed['rows']], [15000, -7500, -2500, -2000, -3000, 200, 50000, -40000, 5000, 10000])
                if provider != 'generic':
                    self.assertEqual(parsed['provider'], 'capitalone_bank')
                self.assertEqual(parsed['mapping']['description'], 'Transaction Description')
                self.assertTrue(all(r['source_id'] is None for r in parsed['rows']))

    def test_capital_mobile_card_payment_matches_both_sides_without_changing_spending(self):
        self.account('checking', 'checking')
        card = ('Transaction Date,Posted Date,Card No.,Description,Category,Debit,Credit\n'
                '2026-10-01,2026-10-02,1234,EXAMPLE SHOP,Shopping,50.00,\n'
                '2026-10-03,2026-10-04,1234,CAPITAL ONE MOBILE PYMT,Payment,,50.00\n'
                '2026-10-04,2026-10-05,1234,EXAMPLE SHOP,Shopping,,5.00\n')
        bank = ('Account Number,Transaction Description,Transaction Date,Transaction Type,Transaction Amount,Balance\n'
                '5678,Withdrawal from CAPITAL ONE MOBILE PMT,10/04/26,Debit,50.00,100.00\n')
        self.db.execute("UPDATE accounts SET provider='capitalone' WHERE id='card'")
        self.import_file(card)
        self.import_file(bank, account='checking')
        transactions = server.tx_list(self.db)
        payments = [t for t in transactions if 'CAPITAL ONE MOBILE' in t['description']]
        self.assertEqual([t['type'] for t in payments], ['transfer', 'transfer'])
        self.assertEqual(server.reconcile_transfers(self.db)['paired'], 1)
        summary = server.summary(self.db, '2026-10')
        self.assertEqual((summary['spent'], summary['income']), (4500, 0))

    def test_capital_bank_payroll_and_interest_are_income_not_refunds(self):
        parsed = server.parse_csv(CAPITAL_BANK, account_kind='checking')
        self.assertEqual([parsed['rows'][i]['type'] for i in (5, 6)], ['income', 'income'])
        self.assertFalse(parsed['rows'][5]['review_type'])
        self.assertFalse(parsed['rows'][6]['review_type'])
        self.assertTrue(parsed['rows'][8]['review_type'])
        self.assertFalse(any(r['type'] == 'refund' for r in parsed['rows']))

    def test_capital_bank_internal_transfers_and_card_payments_not_expenses(self):
        parsed = server.parse_csv(CAPITAL_BANK, account_kind='checking')
        for i in (0, 1, 2, 3, 4, 9):
            self.assertEqual(parsed['rows'][i]['type'], 'transfer')
        self.assertEqual(parsed['rows'][7]['type'], 'expense')

    def test_capital_bank_savings_and_shared_savings_transfers(self):
        content = ('Account Number,Transaction Description,Transaction Date,Transaction Type,Transaction Amount,Balance\n'
                   '0000002222,Withdrawal to 360 Checking XXXXXXX1111,10/19/26,Debit,150.00,800.00\n'
                   '0000002222,Withdrawal to 360 Performance Savings XXXXXXX3333,10/18/26,Debit,40.00,950.00\n'
                   '0000002222,Monthly Interest Paid,10/17/26,Credit,2.50,990.00\n'
                   '0000002222,Deposit from EXAMPLE PAYROLL,10/16/26,Credit,500.00,987.50\n')
        for kind in ('checking', 'savings'):
            parsed = server.parse_csv(content, account_kind=kind)
            self.assertEqual([r['type'] for r in parsed['rows']], ['transfer', 'transfer', 'income', 'income'])
            self.assertEqual([r['amount'] for r in parsed['rows']], [-15000, -4000, 250, 50000])

    def test_capital_bank_rejects_credit_card_account(self):
        with self.assertRaisesRegex(server.ValidationError, 'Checking or Savings account'):
            server.parse_csv(CAPITAL_BANK, account_kind='credit')
        with self.assertRaisesRegex(server.ValidationError, 'credit card'):
            server.parse_csv(CAPITAL, 'capitalone_bank', account_kind='checking')

    def test_bank_debit_credit_direction_takes_precedence_over_sign_setting(self):
        parsed = server.parse_csv(CAPITAL_BANK, 'capitalone_bank', account_kind='checking', amount_sign='outgoing')
        self.assertEqual(parsed['rows'][0]['amount'], 15000)
        self.assertEqual(parsed['rows'][1]['amount'], -7500)
        content = 'Date,Description,Amount,Transaction Type\n10/01/26,EXAMPLE PAYROLL,100,Credit\n10/02/26,EXAMPLE STORE,25,Debit\n'
        parsed = server.parse_csv(content, 'generic', account_kind='checking')
        self.assertEqual([r['amount'] for r in parsed['rows']], [10000, -2500])
        self.assertEqual([r['type'] for r in parsed['rows']], ['income', 'expense'])

    def test_capital_bank_import_reimport_and_incoming_review(self):
        self.account('checking', 'checking')
        result = self.import_file(CAPITAL_BANK, account='checking')
        self.assertEqual((result['added'], result['errors']), (10, 0))
        txs = server.tx_list(self.db)
        self.assertEqual(next(t for t in txs if 'Zelle' in t['description'])['review_reason'], 'Confirm transaction type')
        self.assertEqual(next(t for t in txs if 'PAYROLL' in t['description'])['review_reason'], '')
        total = server.summary(self.db, '2026-10')
        self.assertEqual(total['spent'], 40000)
        self.assertEqual(total['income'], 55200)
        repeated = self.import_file(CAPITAL_BANK, account='checking')
        self.assertEqual((repeated['added'], repeated['skipped']), (0, 10))
        overlap = self.import_file(CAPITAL_BANK + '\n', account='checking')
        self.assertEqual((overlap['added'], overlap['pending']), (0, 10))
        self.assertEqual(server.summary(self.db, '2026-10')['spent'], 40000)

    def test_chase_auto_detection_amount_signs_and_types(self):
        for provider in ('auto', 'chase'):
            with self.subTest(provider=provider):
                parsed = server.parse_csv(CHASE, provider)
                self.assertEqual(parsed['provider'], 'chase')
                self.assertEqual(parsed['errors'], [])
                self.assertEqual([r['amount'] for r in parsed['rows']], [-4250, -650, 10000, 1250, -9500, 325])
                self.assertEqual([r['type'] for r in parsed['rows']], ['expense', 'expense', 'transfer', 'refund', 'expense', 'refund'])
                self.assertTrue(all(r['source_id'] is None for r in parsed['rows']))

    def test_chase_uses_post_date_for_month_and_preserves_memo(self):
        parsed = server.parse_csv(CHASE)
        first = parsed['rows'][0]
        self.assertEqual(first['transaction_date'], '2026-10-31')
        self.assertEqual(first['date'], '2026-11-02')
        self.assertEqual(first['raw_row']['Memo'], 'Order, picked up')
        self.import_file(CHASE)
        self.assertEqual(server.summary(self.db, '2026-10')['spent'], 0)
        november = server.summary(self.db, '2026-11')
        self.assertEqual(november['spent'], 12825)
        self.assertEqual(november['income'], 0)

    def test_chase_without_optional_memo_column(self):
        parsed = server.parse_csv('Transaction Date,Post Date,Description,Category,Type,Amount\n10/01/2026,10/02/2026,EXAMPLE SHOP,Shopping,Sale,-25.00\n')
        self.assertEqual(parsed['provider'], 'chase')
        self.assertEqual(parsed['errors'], [])
        self.assertEqual(parsed['rows'][0]['amount'], -2500)

    def test_chase_file_reimport_and_overlap_review(self):
        self.assertEqual(self.import_file(CHASE)['added'], 6)
        repeated = self.import_file(CHASE)
        self.assertEqual((repeated['added'], repeated['skipped'], repeated['pending']), (0, 6, 0))
        overlapping = self.import_file(CHASE + '11/09/2026,11/10/2026,EXAMPLE NEW STORE,Shopping,Sale,-20.00,\n')
        self.assertEqual((overlapping['added'], overlapping['skipped'], overlapping['pending']), (1, 0, 6))

    def test_chase_duplicate_purchases_within_export_remain_distinct(self):
        content = ('Transaction Date,Post Date,Description,Category,Type,Amount,Memo\n'
                   '10/01/2026,10/02/2026,EXAMPLE CAFE,Food & Drink,Sale,-6.50,\n'
                   '10/01/2026,10/02/2026,EXAMPLE CAFE,Food & Drink,Sale,-6.50,\n')
        result = self.import_file(content)
        self.assertEqual((result['added'], result['skipped'], result['pending']), (2, 0, 0))
        self.assertEqual(server.summary(self.db, '2026-10')['spent'], 1300)

    def test_amex_positive_charge_negative_credit(self):
        p = server.parse_csv(AMEX)
        self.assertEqual(p['provider'], 'amex')
        self.assertEqual([r['amount'] for r in p['rows']], [-25000, 40000, 1200])
        self.assertEqual([r['type'] for r in p['rows']], ['expense', 'transfer', 'refund'])

    def test_amex_multiline_escaped_quotes_preserve_every_field(self):
        headers = ['Date', 'Description', 'Amount', 'Extended Details',
                   'Appears On Your Statement As', 'Address', 'City/State',
                   'Zip Code', 'Country', 'Reference', 'Category']
        # The sniffing window ends inside the first multiline cell. Escaped
        # quotes appear later; they must not end a field or create fake rows.
        expected = [
            ['10/20/2026', 'SAMPLE STORE', '24.75', 'Details\n' + 'x' * 12500,
             'SAMPLE STORE', '123 Example St', 'EXAMPLE CITY\nNY', '10001',
             'UNITED STATES', "'test-001'", 'Merchandise & Supplies-Groceries'],
            ['10/19/2026', 'SAMPLE HOTEL', '125.00', 'Booking "Garden Room"\nSecond line\nLast line',
             'SAMPLE HOTEL', '"Garden Building"\n456 Sample St', 'EXAMPLE CITY\nNY',
             '10002', 'UNITED STATES', "'test-002'", 'Travel-Lodging'],
            ['10/18/2026', 'MOBILE PAYMENT - THANK YOU', '-149.75', 'Payment\nReceived',
             'MOBILE PAYMENT - THANK YOU', '', '', '', '', "'test-003'", ''],
        ]
        content = io.StringIO(newline='')
        writer = csv.writer(content)
        writer.writerow(headers)
        writer.writerows(expected)
        for provider in ('auto', 'amex'):
            with self.subTest(provider=provider):
                parsed = server.parse_csv(content.getvalue(), provider, account_kind='credit')
                self.assertEqual(parsed['provider'], 'amex')
                self.assertEqual(parsed['errors'], [])
                self.assertEqual(len(parsed['rows']), len(expected))
                self.assertEqual([row['raw_row'] for row in parsed['rows']],
                                 [dict(zip(headers, values)) for values in expected])
                self.assertEqual([row['source_id'] for row in parsed['rows']],
                                 ["'test-001'", "'test-002'", "'test-003'"])
                self.assertEqual([row['amount'] for row in parsed['rows']], [-2475, -12500, 14975])
                self.assertEqual([row['type'] for row in parsed['rows']], ['expense', 'expense', 'transfer'])

    def test_amex_multiline_import_and_overlap_keep_reference_ids(self):
        content = io.StringIO(newline='')
        writer = csv.writer(content)
        writer.writerow(['Date', 'Description', 'Amount', 'Extended Details', 'Address', 'Reference', 'Category'])
        writer.writerow(['10/01/2026', 'EXAMPLE CAFE', '12.50',
                         'First line\nSecond line', '"Cafe Annex"\n123 Example St',
                         "'sample-reference'", 'Restaurant-Restaurant'])
        csv_content = content.getvalue()
        self.assertEqual(self.import_file(csv_content, provider='amex')['added'], 1)
        # A different file with the same transaction must match the stable bank
        # reference instead of creating a second purchase or a possible match.
        result = self.import_file(csv_content + '\r\n', provider='amex')
        self.assertEqual((result['added'], result['skipped'], result['pending'], result['errors']), (0, 1, 0, 0))
        tx = server.tx_list(self.db)[0]
        self.assertEqual(json.loads(tx['raw_row'])['Address'], '"Cafe Annex"\n123 Example St')
        self.assertEqual(tx['source_id'], "'sample-reference'")

    def test_semicolon_csv_with_multiline_escaped_quotes(self):
        content = io.StringIO(newline='')
        writer = csv.writer(content, delimiter=';')
        writer.writerow(['Date', 'Description', 'Amount'])
        writer.writerow(['10/01/2026', 'A "quoted" merchant\nSecond line', '-12.50'])
        parsed = server.parse_csv(content.getvalue(), 'generic')
        self.assertEqual(parsed['errors'], [])
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['rows'][0]['description'], 'A "quoted" merchant\nSecond line')
        self.assertEqual(parsed['rows'][0]['amount'], -1250)

    def test_generic_bank_and_explicit_sign(self):
        content = 'Date,Description,Amount\n2026-10-01,Payroll,2000\n2026-10-02,Rent,-1000\n'
        rows = server.parse_csv(content, account_kind='checking')['rows']
        self.assertEqual([r['amount'] for r in rows], [200000, -100000])
        self.assertEqual(rows[0]['type'], 'income')
        rows = server.parse_csv(content, 'generic', amount_sign='outgoing')['rows']
        self.assertEqual(rows[0]['amount'], -200000)

    def test_generic_credit_incoming_is_not_income(self):
        self.assertEqual(server.parse_csv('Date,Description,Amount\n2026-10-01,Merchant credit,25\n', account_kind='credit')['rows'][0]['type'], 'refund')

    def test_custom_mapping(self):
        content = 'When,Who,Total\n10/01/2026,Little Shop,15\n'
        self.assertTrue(server.parse_csv(content)['needs_mapping'])
        result = server.parse_csv(content, mapping={'date':'When','description':'Who','amount':'Total'}, amount_sign='outgoing')
        self.assertEqual(result['rows'][0]['amount'], -1500)

    def test_csv_quoted_comma_and_bom(self):
        result = server.parse_csv('\ufeffDate,Description,Amount\r\n10/01/2026,"Coffee, tea",-6.50\r\n')
        self.assertEqual(result['rows'][0]['description'], 'Coffee, tea')
        self.assertFalse(result['errors'])

    def test_malformed_and_currency_rows_are_visible_errors(self):
        result = server.parse_csv('Date,Description,Amount,Currency\nnot-a-date,Shop,5,USD\n10/01/2026,Shop,5,EUR\n10/02/2026,Shop,3.999,USD\n')
        self.assertEqual(len(result['errors']),3)
        self.assertFalse(result['rows'])

    def test_money_uses_exact_cents(self):
        self.assertEqual(server.cents('$1,234.56'),123456)
        self.assertEqual(server.cents('(12.50)'),-1250)
        for val in ('NaN', 'Infinity','0.001'):
            with self.assertRaises(server.ValidationError):
                server.cents(val)

    def test_import_same_file_twice_is_idempotent(self):
        first = self.import_file()
        before = server.summary(self.db,'2026-10')['spent']
        second = self.import_file(filename='renamed.csv')
        self.assertEqual(first['added'],4)
        self.assertEqual(second['added'],0)
        self.assertEqual(second['skipped'],4)
        self.assertEqual(before,server.summary(self.db,'2026-10')['spent'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM transactions').fetchone()[0],4)

    def test_preserves_raw_file_exactly(self):
        content = '\ufeff'+APPLE+'\n'
        self.import_file(content)
        path = self.db.execute('SELECT raw_path FROM imports').fetchone()[0]
        self.assertEqual(Path(path).read_text(encoding='utf-8'),content)

    def test_overlapping_exports_are_held_not_silently_deleted(self):
        self.import_file()
        extra = APPLE+'10/08/2026,10/09/2026,NEW SHOP,New Shop,,Purchase,20.00\n'
        result = self.import_file(extra)
        self.assertEqual(result['added'],1)
        self.assertEqual(result['pending'],4)
        self.assertEqual(result['skipped'],0)
        self.assertEqual(server.summary(self.db,'2026-10')['pending_count'],4)

    def test_user_can_explicitly_skip_exact_matches(self):
        self.import_file()
        extra = APPLE+'10/08/2026,10/09/2026,NEW SHOP,New Shop,,Purchase,20.00\n'
        result = self.import_file(extra,{str(n):'skip' for n in range(2,6)})
        self.assertEqual((result['added'],result['skipped'],result['pending']),(1,4,0))

    def test_two_identical_purchases_in_one_file_are_preserved(self):
        data = 'Date,Description,Amount\n10/01/2026,COFFEE,-6.50\n10/01/2026,COFFEE,-6.50\n'
        result = self.import_file(data,provider='generic')
        self.assertEqual(result['added'],2)
        self.assertEqual(server.summary(self.db,'2026-10')['spent'],1300)

    def test_extra_identical_occurrence_in_overlap_is_new(self):
        data = 'Date,Description,Amount\n10/01/2026,COFFEE,-6.50\n'
        self.import_file(data,provider='generic')
        result = self.import_file(data+'10/01/2026,COFFEE,-6.50\n',provider='generic')
        self.assertEqual((result['added'],result['pending']),(1,1))

    def test_stable_bank_id_dedupes_across_files(self):
        data = 'Date,Description,Amount,Transaction ID\n10/01/2026,COFFEE,-6.50,id-1\n'
        self.import_file(data,provider='generic')
        result = self.import_file(data+'10/02/2026,SHOP,-20,id-2\n',provider='generic')
        self.assertEqual((result['added'],result['skipped'],result['pending']),(1,1,0))

    def test_changed_bank_id_row_is_reviewed(self):
        data = 'Date,Description,Amount,Transaction ID\n10/01/2026,COFFEE,-6.50,id-1\n'
        self.import_file(data,provider='generic')
        result = self.import_file(data.replace('-6.50','-8.50'),provider='generic')
        self.assertEqual(result['pending'],1)

    def test_same_purchase_on_other_account_is_not_duplicate(self):
        self.import_file()
        self.account('second','credit')
        self.assertEqual(self.import_file(account='second')['added'],4)

    def test_user_edits_survive_reimport(self):
        self.import_file()
        original = server.tx_list(self.db)[-1]
        server.update_tx(self.db,original['id'],{'category_id':'shopping','merchant':'My name','tags':['trip'],'note':'Keep me','reviewed':True})
        self.db.commit()
        self.import_file()
        changed = server.get_one(self.db,'transactions',original['id'])
        self.assertEqual((changed['merchant'],changed['note'],changed['category_id']),('My name','Keep me','shopping'))

    def test_invalid_rows_require_acknowledgment(self):
        data = APPLE+'bad,bad,Shop,Shop,,Purchase,20.00\n'
        draft = server.preview_import(self.db,{'account_id':'card','filename':'test.csv','content':data})
        with self.assertRaises(server.ValidationError):
            server.commit_import(self.db,{'draft_id':draft['draft_id']},data_dir=self.tmp.name)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM imports').fetchone()[0],0)

    def test_pending_and_excluded_do_not_affect_reports(self):
        self.transaction(-1000)
        pending=self.transaction(-1000,duplicate_state='pending')
        self.assertEqual(server.summary(self.db,'2026-10')['spent'],1000)
        server.update_tx(self.db,pending,{'duplicate_state':'kept'})
        self.assertEqual(server.summary(self.db,'2026-10')['spent'],2000)
        server.update_tx(self.db,pending,{'duplicate_state':'excluded'})
        self.assertEqual(server.summary(self.db,'2026-10')['spent'],1000)

    def test_transfers_do_not_count_as_spending_or_income(self):
        self.transaction(-50000,'transfer',None)
        self.transaction(50000,'transfer',None)
        s=server.summary(self.db,'2026-10')
        self.assertEqual((s['spent'],s['income']),(0,0))

    def test_pair_savings_transfer_counts_once(self):
        checking=self.account('checking')
        saving=self.account('saving','savings')
        source=self.transaction(-50000,'transfer',None,account=checking)
        dest=self.transaction(50000,'transfer',None,account=saving)
        server.create_link(self.db,{'kind':'transfer','from_id':source,'to_id':dest})
        self.assertEqual(server.summary(self.db,'2026-10')['savings'],50000)
        self.assertEqual(server.summary(self.db,'2026-10')['spent'],0)

    def test_pair_savings_withdrawal_subtracts(self):
        self.account('checking')
        self.account('saving','savings')
        source=self.transaction(-5000,'transfer',None,account='saving')
        dest=self.transaction(5000,'transfer',None,account='checking')
        server.create_link(self.db,{'kind':'transfer','from_id':source,'to_id':dest})
        totals=server.summary(self.db,'2026-10')
        self.assertEqual(totals['savings'],-5000)
        self.assertEqual((totals['income'],totals['spent'],totals['surplus']),(0,0,0))

    def test_reimbursement_partial_link_reduces_original_month(self):
        expense=self.transaction(-10000,date='2026-09-01')
        receipt=self.transaction(6000,'income',None,date='2026-10-01')
        server.create_link(self.db,{'kind':'reimbursement','from_id':receipt,'to_id':expense,'amount':'60.00'})
        self.assertEqual(server.summary(self.db,'2026-09')['spent'],4000)
        october=server.summary(self.db,'2026-10')
        self.assertEqual((october['spent'],october['income'],october['cash_reimbursements']),(0,0,6000))

    def test_over_reimbursement_rejected(self):
        expense=self.transaction(-5000)
        receipt=self.transaction(10000,'income',None)
        with self.assertRaises(server.ValidationError):
            server.create_link(self.db,{'kind':'reimbursement','from_id':receipt,'to_id':expense,'amount':'100.00'})

    def test_expected_reimbursement_does_not_reduce_spending(self):
        self.transaction(-10000,expected_reimbursement=1)
        self.assertEqual(server.summary(self.db,'2026-10')['spent'],10000)

    def test_refund_is_not_counted_twice(self):
        expense=self.transaction(-10000,date='2026-09-01')
        receipt=self.transaction(10000,'refund','groceries',date='2026-10-01')
        server.create_link(self.db,{'kind':'refund','from_id':receipt,'to_id':expense,'amount':'100.00'})
        self.assertEqual(server.summary(self.db,'2026-09')['spent'],0)
        self.assertEqual(server.summary(self.db,'2026-10')['spent'],0)

    def test_split_totals_exact_and_reimbursements_proportional(self):
        tx=self.transaction(-10001)
        server.update_tx(self.db,tx,{'allocations':[{'category_id':'groceries','amount':'60.00'},{'category_id':'shopping','amount':'40.01'}]})
        receipt=self.transaction(3000,'income',None)
        server.create_link(self.db,{'kind':'reimbursement','from_id':receipt,'to_id':tx,'amount':'30.00'})
        s=server.summary(self.db,'2026-10')
        self.assertEqual(s['spent'],7001)
        self.assertEqual(s['amounts']['needs']+s['amounts']['wants'],7001)
        with self.assertRaises(server.ValidationError):
            server.update_tx(self.db,tx,{'allocations':[{'category_id':'groceries','amount':'99'}]})

    def test_linked_transactions_cannot_be_excluded_or_retyped(self):
        expense=self.transaction(-5000)
        receipt=self.transaction(5000,'refund',None)
        server.create_link(self.db,{'kind':'refund','from_id':receipt,'to_id':expense,'amount':'50'})
        for patch in ({'duplicate_state':'excluded'},{'type':'income'}):
            with self.assertRaises(server.ValidationError):
                server.update_tx(self.db,receipt,patch)

    def test_rule_precedes_keyword_suggestion(self):
        self.db.execute('INSERT INTO rules (id,pattern,match_type,category_id,created_at) VALUES (?,?,?,?,?)',('rule','Whole Foods','exact','other-wants',server.now()))
        self.assertEqual(server.classify(self.db,'Whole Foods','WHOLE FOODS MARKET'),('other-wants','rule'))

    def test_remember_categorizes_existing_merchant_matches_and_future_imports(self):
        tx = self.transaction(-1000, name='New Store')
        other_card = self.account('other card', 'credit')
        match = self.transaction(-1500, name='NEW-STORE', date='2026-09-01', account=other_card, reviewed=0)
        refund = self.transaction(500, kind='refund', name='New Store', category=None, reviewed=0)
        different = self.transaction(-1000, name='New Store Express', category=None, reviewed=0)
        reviewed = self.transaction(-1000, name='New Store')
        manual = self.transaction(-1000, name='New Store', category_source='you', reviewed=0)
        duplicate = self.transaction(-1000, name='New Store', duplicate_state='pending', reviewed=0)
        transfer = self.transaction(-1000, name='New Store', kind='transfer', category=None, reviewed=0)
        split = self.transaction(-1000, name='New Store', reviewed=0)
        self.db.execute("INSERT INTO allocations VALUES ('split',?,'groceries',1000)", (split,))
        preserved = [different, reviewed, manual, duplicate, transfer, split]
        before = [server.get_one(self.db, 'transactions', tx_id) for tx_id in preserved]

        self.assertTrue(server.update_tx(self.db, tx, {'category_id': 'shopping', 'reviewed': True})['ok'])
        self.assertEqual(server.get_one(self.db, 'transactions', match)['reviewed'], 0)
        result = server.update_tx(self.db, tx, {'category_id': 'shopping', 'reviewed': True, 'remember': True})
        self.assertEqual(result['merchant_updated'], 2)
        visible = {row['id']: row for row in server.tx_list(self.db)}
        for tx_id in (match, refund):
            self.assertEqual(visible[tx_id]['category_id'], 'shopping')
            self.assertEqual(visible[tx_id]['category_source'], 'rule')
            self.assertEqual(visible[tx_id]['review_reason'], '')
        self.assertEqual(before, [server.get_one(self.db, 'transactions', tx_id) for tx_id in preserved])
        self.assertEqual(server.classify(self.db, 'New Store', 'NEW STORE'), ('shopping', 'rule'))

        repeated = server.update_tx(self.db, match, {'category_id': 'shopping', 'reviewed': True, 'remember': True})
        self.assertEqual(repeated['merchant_updated'], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM rules WHERE match_field='merchant'").fetchone()[0], 1)

    def test_group_net_spans_months(self):
        self.db.execute('INSERT INTO groups VALUES (?,?,?,?)',('trip','Trip','','#888'))
        first=self.transaction(-10000,date='2026-08-01')
        second=self.transaction(-20000,date='2026-10-01')
        for tx in (first,second):
            server.update_tx(self.db,tx,{'group_ids':['trip']})
        receipt=self.transaction(5000,'income',None)
        server.create_link(self.db,{'kind':'reimbursement','from_id':receipt,'to_id':first,'amount':'50'})
        group=server.bootstrap(self.db,'2026-10')['groups'][0]
        self.assertEqual((group['gross'],group['net'],group['count']),(30000,25000,2))

    def test_manual_totals_replace_imported_not_add(self):
        self.transaction(500000,'income',None)
        self.transaction(-100000,'savings_contribution',None)
        self.db.execute('INSERT INTO monthly_inputs VALUES (?,?,?)',('2026-10',600000,150000))
        s=server.summary(self.db,'2026-10')
        self.assertEqual((s['income'],s['savings']),(600000,150000))
        self.assertEqual((s['imported_income'],s['imported_savings']),(500000,100000))

    def test_leftover_is_not_savings(self):
        self.transaction(500000,'income',None)
        self.transaction(-100000)
        s=server.summary(self.db,'2026-10')
        self.assertEqual((s['unallocated'],s['savings']),(400000,0))

    def test_demo_is_separate(self):
        demo=server.db_connect(True,self.tmp.name)
        server.initialize(demo)
        server.seed_demo(demo)
        self.assertGreater(demo.execute('SELECT count(*) FROM transactions').fetchone()[0],100)
        self.assertEqual(self.db.execute('SELECT count(*) FROM transactions').fetchone()[0],0)
        demo.close()


if __name__=='__main__':
    unittest.main()
