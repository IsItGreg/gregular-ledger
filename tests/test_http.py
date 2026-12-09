import http.client
import io
import json
import sqlite3
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import server


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.original_data = server.DATA
        server.DATA = Path(self.directory.name)
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.http.server_port
        self.csrf = self.request('/api/bootstrap?month=2026-10')[1]['csrf']

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        server.DATA = self.original_data
        self.directory.cleanup()

    def request(self, path, body=None, method=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        default_headers = {'Content-Type':'application/json','X-CSRF-Token':getattr(self,'csrf','')}
        if headers:
            default_headers.update(headers)
        connection.request(method or ('POST' if body is not None else 'GET'), path, None if body is None else json.dumps(body), default_headers)
        response = connection.getresponse()
        content = response.read()
        result = json.loads(content) if 'application/json' in response.getheader('Content-Type','') else content
        status = response.status
        connection.close()
        return status, result

    def account(self):
        status, result = self.request('/api/accounts',{'name':'My card','kind':'credit','provider':'apple'})
        self.assertEqual(status,200)
        return result['id']

    def test_simplefin_handoff_keeps_csv_history_and_repeated_sync_is_idempotent(self):
        self.import_csv()
        ledger = self.request('/api/bootstrap?month=2026-10')[1]
        original = ledger['transactions'][0]
        self.assertEqual(ledger['accounts'][0]['last_updated_at'], ledger['imports'][0]['imported_at'])
        after = server.dt.date.fromisoformat(original['date'])
        posted = int(server.dt.datetime.combine(after, server.dt.time(), server.dt.timezone.utc).timestamp())
        remote = {'id': 'bridge-card', 'name': 'Demo card', 'currency': 'USD', 'transactions': [
            {'id': 'overlap', 'posted': posted, 'amount': '-44.00', 'description': 'Different Bridge description'},
            {'id': 'late', 'posted': posted + 86400, 'transacted_at': posted - 86400,
             'amount': '-42.50', 'description': 'Whole  Foods Market'},
            {'id': 'new', 'posted': posted + 86400, 'amount': '-21.9900', 'description': 'Whole Foods'},
            {'id': 'pending', 'posted': 0, 'amount': '-2.00', 'description': 'Pending', 'pending': True},
        ]}
        credential = server.DATA / server.simplefin.CREDENTIAL
        credential.write_text('private credential fixture')
        with patch.object(server.simplefin, 'fetch_accounts', return_value={'accounts': [remote]}):
            self.assertEqual(self.request('/api/simplefin/discover?demo=1', {})[0], 400)
            status, discovered = self.request('/api/simplefin/discover', {})
            self.assertEqual(status, 200)
            self.assertEqual(discovered['accounts'][0]['id'], 'bridge-card')
            status, first = self.request('/api/simplefin/sync', {'accounts': {'bridge-card': original['account_id']}})
            self.assertEqual(status, 200)
            counts = first['last_result']
            self.assertEqual((counts['added'], counts['matched'], counts['pending'], counts['errors']), (1, 1, 0, 0))
            self.assertEqual(first['links']['bridge-card']['after'], original['date'])
            repeated = self.request('/api/simplefin/sync', {})[1]
            self.assertEqual(repeated['last_result']['skipped'], 2)
            self.assertGreater(repeated['links']['bridge-card']['last_synced_at'], first['links']['bridge-card']['last_synced_at'])
            remote['transactions'][2]['amount'] = '-23.00'
            changed = self.request('/api/simplefin/sync', {})[1]
            self.assertEqual(changed['last_result']['changed'], 1)
        with patch.object(server.simplefin, 'fetch_accounts', return_value={'accounts': []}):
            missing = self.request('/api/simplefin/sync', {})[1]
            self.assertEqual(missing['last_result']['accounts'], 0)
        ledger = self.request('/api/bootstrap?month=2026-10')[1]
        self.assertEqual(ledger['accounts'][0]['last_updated_at'], changed['last_sync'])
        transactions = {row['id']: row for row in ledger['transactions']}
        self.assertEqual(transactions[original['id']], original)
        bridge_rows = [row for row in transactions.values() if row['id'] != original['id']]
        by_amount = {row['amount']: row for row in bridge_rows}
        self.assertEqual(set(by_amount), {-2199, -4250})
        self.assertEqual(by_amount[-2199]['duplicate_state'], 'clear')
        self.assertEqual(by_amount[-4250]['duplicate_state'], 'excluded')
        self.assertEqual(by_amount[-4250]['duplicate_of'], original['id'])
        self.assertNotIn('private credential fixture', json.dumps(ledger))
        with zipfile.ZipFile(io.BytesIO(self.request('/api/backup')[1])) as backup:
            self.assertNotIn(server.simplefin.CREDENTIAL, backup.namelist())

    def test_simplefin_does_not_auto_exclude_identical_purchases_across_cutoff(self):
        self.import_csv()
        original = self.request('/api/bootstrap?month=2026-10')[1]['transactions'][0]
        cutoff = server.dt.date.fromisoformat(original['date'])
        posted = int(server.dt.datetime.combine(cutoff, server.dt.time(), server.dt.timezone.utc).timestamp())
        purchase = {'amount': '-42.50', 'description': 'Whole Foods Market', 'transacted_at': posted - 86400}
        remote = {'id': 'bridge-card', 'name': 'Demo card', 'currency': 'USD', 'transactions': [
            dict(purchase, id='first', posted=posted),
            dict(purchase, id='second', posted=posted + 86400),
        ]}
        with patch.object(server.simplefin, 'fetch_accounts', return_value={'accounts': [remote]}):
            self.assertEqual(self.request('/api/simplefin/discover', {})[0], 200)
            code, response = self.request('/api/simplefin/sync', {'accounts': {'bridge-card': original['account_id']}})
        self.assertEqual(code, 200)
        counts = response['last_result']
        self.assertEqual((counts['added'], counts['matched'], counts['pending']), (0, 0, 1))

    def test_simplefin_keeps_distinct_posted_ids_that_coexist_in_a_feed(self):
        account_id = self.account()
        remote = {'id': 'bridge-card', 'name': 'Demo card', 'currency': 'USD'}
        posted = int(server.dt.datetime(2026, 12, 6, tzinfo=server.dt.timezone.utc).timestamp())
        fare = {'posted': posted, 'amount': '-3.00', 'description': 'Transit'}
        purchase = {'posted': posted, 'amount': '-12.00', 'description': 'Coffee shop'}
        remote['transactions'] = [dict(fare, id='first'), dict(purchase, id='old-id')]

        with patch.object(server.simplefin, 'fetch_accounts', return_value={'accounts': [remote]}):
            self.assertEqual(self.request('/api/simplefin/discover', {})[0], 200)
            status, first = self.request('/api/simplefin/sync', {'accounts': {remote['id']: account_id}})
            self.assertEqual(status, 200)
            self.assertEqual(first['last_result']['added'], 2)

            remote['transactions'] = [
                dict(fare, id='first'),
                dict(fare, id='same-day'),
                dict(fare, id='next-day', posted=posted + 86400),
                dict(purchase, id='new-id', posted=posted + 86400),
            ]
            status, second = self.request('/api/simplefin/sync', {})
            self.assertEqual(status, 200)
            counts = second['last_result']
            self.assertEqual((counts['added'], counts['pending'], counts['skipped']), (2, 1, 1))

        ledger = self.request('/api/bootstrap?month=2026-12')[1]
        fares = [tx for tx in ledger['transactions'] if tx['description'] == fare['description']]
        self.assertEqual(len(fares), 3)
        self.assertTrue(all(tx['duplicate_state'] == 'clear' for tx in fares))
        self.assertEqual([tx['description'] for tx in ledger['transactions'] if tx['duplicate_state'] == 'pending'],
                         [purchase['description']])

    def test_patterns_endpoint_validates_range_and_owner(self):
        status, result = self.request('/api/patterns?months=12&end=2020-09&owner=shared')
        self.assertEqual(status, 200)
        self.assertEqual((result['months'],result['end_month'],result['owner']), (12,'2020-09','shared'))
        self.assertEqual(result['recorded_months'], 0)
        self.assertIsNone(result['averages']['spent'])
        self.assertEqual(self.request('/api/patterns?months=5')[0], 400)
        self.assertEqual(self.request('/api/patterns?owner=someone')[0], 400)
        self.assertEqual(self.request('/api/patterns?end='+server.dt.date.today().strftime('%Y-%m'))[0], 400)

    def test_income_details_api_filters_export_and_atomic_bulk_validation(self):
        self.import_csv()
        account=self.request('/api/accounts',{'name':'Income checking','provider':'generic','kind':'checking'})[1]
        status,preview=self.request('/api/import/preview',{'account_id':account['id'],'filename':'income.csv','provider':'generic','content':'Date,Description,Amount\n10/10/2026,EXAMPLE PAYROLL,1000.00\n10/11/2026,Monthly Interest Paid,2.00\n'})
        self.assertEqual(status,200)
        self.assertEqual(self.request('/api/import/commit',{'draft_id':preview['draft_id']})[0],200)
        ledger=self.request('/api/bootstrap?month=2026-10')[1]
        payroll=next(tx for tx in ledger['transactions'] if tx['merchant']=='EXAMPLE PAYROLL')
        expense=next(tx for tx in ledger['transactions'] if tx['type']=='expense')
        self.assertEqual(payroll['income_source'],'job_pay')
        body={'income_source':'equity','income_frequency':'one_off'}
        self.assertEqual(self.request('/api/transactions/'+payroll['id'],body,'PATCH')[0],200)
        ledger=self.request('/api/bootstrap?month=2026-10')[1]
        self.assertEqual(ledger['summary']['income_sources']['equity'],100000)
        self.assertEqual(ledger['summary']['income_frequencies']['recurring'],200)
        self.assertEqual(self.request('/api/transactions/bulk',{'ids':[payroll['id'],expense['id']],'changes':{'income_frequency':'recurring'}})[0],400)
        ledger=self.request('/api/bootstrap?month=2026-10')[1]
        self.assertEqual(next(tx for tx in ledger['transactions'] if tx['id']==payroll['id'])['income_frequency'],'one_off')
        status,export=self.request('/api/export')
        self.assertEqual(status,200)
        self.assertIn(b'Income source,Income timing',export)
        self.assertIn(b'Share sale / equity payout,One-off',export)

    def test_transaction_rule_preview_backfill_edit_and_future_only_tags(self):
        self.import_csv()
        body={'pattern':'Whole Foods','match_type':'contains','category_id':'housing',
              'transaction_type':'expense','tags':['rent'],'direction':'outgoing','apply_existing':True}
        status, preview=self.request('/api/rules/preview',body)
        self.assertEqual((status,preview['matched'],preview['would_update']), (200,1,1))
        before=self.request('/api/bootstrap?month=2026-10')[1]['transactions'][0]
        self.assertEqual(before['category_id'],'groceries')
        self.assertEqual(before['tags'],[])
        status, result=self.request('/api/rules',body)
        self.assertEqual((status,result['applied']), (200,1))
        tx=self.request('/api/bootstrap?month=2026-10')[1]['transactions'][0]
        self.assertEqual((tx['category_id'],tx['tags']), ('housing',['rent']))
        body.update(tags=['rent','recurring'],include_reviewed=True)
        status, edited=self.request('/api/rules/'+result['id'],body,method='PATCH')
        self.assertEqual((status,edited['applied']), (200,1))
        self.assertEqual(self.request('/api/rules/'+result['id'],{},method='DELETE')[0],200)
        after=self.request('/api/bootstrap?month=2026-10')[1]['transactions'][0]
        self.assertEqual(after['tags'],['rent','recurring'])
        status, tag_rule=self.request('/api/rules',{'pattern':'A different payee','tags':['work']})
        self.assertEqual(status,200)
        rules=self.request('/api/bootstrap?month=2026-10')[1]['rules']
        self.assertEqual(rules[0]['id'],tag_rule['id'])
        self.assertIsNone(rules[0]['category_id'])

    def import_csv(self,account=None):
        account = account or self.account()
        content = 'Transaction Date,Clearing Date,Description,Merchant,Type,Amount (USD)\n10/01/2026,10/02/2026,WHOLE FOODS MARKET,Whole Foods,Purchase,42.50\n'
        status,draft=self.request('/api/import/preview',{'account_id':account,'filename':'source.csv','content':content})
        self.assertEqual(status,200)
        status,result=self.request('/api/import/commit',{'draft_id':draft['draft_id']})
        self.assertEqual(status,200)
        return result

    def test_serves_local_app_without_external_scripts(self):
        status,content=self.request('/')
        self.assertEqual(status,200)
        self.assertIn(b'/app.js',content)
        self.assertIn(b'/transaction-flows.js',content)
        self.assertNotIn(b'https://',content)
        status,script=self.request('/transaction-flows.js')
        self.assertEqual(status,200)
        self.assertIn(b'const TransactionFlows',script)
        self.assertEqual(self.request('/reimbursement-matcher.js')[0],200)
        self.assertIn(b'/navigation.js',content)
        self.assertEqual(self.request('/navigation.js')[0],200)
        self.assertIn(b'/table-selection.js',content)
        self.assertEqual(self.request('/table-selection.js')[0],200)
        self.assertIn(b'/breakdown.js',content)
        self.assertEqual(self.request('/breakdown.js')[0],200)

    def test_reimbursement_matcher_candidates_and_atomic_multi_expense_save(self):
        self.import_csv()
        status,account=self.request('/api/accounts',{'name':'Checking','kind':'checking','provider':'generic'})
        self.assertEqual(status,200)
        status,preview=self.request('/api/import/preview',{'account_id':account['id'],'filename':'receipt.csv','provider':'generic','content':'Date,Description,Amount\n10/03/2026,Coffee Project,-6.50\n10/10/2026,Expense repayment,49.00\n'})
        self.assertEqual(status,200)
        self.assertEqual(self.request('/api/import/commit',{'draft_id':preview['draft_id']})[0],200)
        txs=self.request('/api/bootstrap?month=2026-10')[1]['transactions']
        receipt=next(tx for tx in txs if tx['merchant']=='Expense repayment')
        status,preview=self.request('/api/reimbursements/candidates?receipt_id='+receipt['id'])
        self.assertEqual(status,200)
        self.assertEqual(preview['receipt']['available'],4900)
        expenses=[tx for tx in preview['candidates'] if tx['merchant'] in {'Whole Foods','Coffee Project'}]
        self.assertEqual(len(expenses),2)
        fixed=next(tx for tx in expenses if tx['merchant']=='Whole Foods')
        request={'receipt_id':receipt['id'],'owner':'me','date_from':'2026-10-01','date_to':'2026-10-10',
                 'selected':[{'transaction_id':fixed['id'],'amount':'42.50'}]}
        status,remainder=self.request('/api/reimbursements/suggest',request)
        self.assertEqual(status,200)
        self.assertEqual((remainder['fixed_total'],remainder['suggestion_target']),(4250,650))
        self.assertTrue(remainder['suggestions'])
        self.assertTrue(all(a['transaction_id']!=fixed['id'] for s in remainder['suggestions'] for a in s['allocations']))
        self.assertEqual(self.request('/api/reimbursements/candidates?receipt_id='+receipt['id'])[1]['receipt']['used'],0)
        self.assertEqual(self.request('/api/reimbursements/suggest',dict(request,all_dates='false'))[0],400)
        self.assertEqual(self.request('/api/reimbursements/suggest',dict(request,selected=[{'transaction_id':fixed['id'],'amount':'999'}]))[0],400)
        body={'receipt_id':receipt['id'],'allocations':[{'transaction_id':tx['id'],'amount':str(tx['remaining']/100)} for tx in expenses]}
        status,saved=self.request('/api/reimbursements/allocate',body)
        self.assertEqual(status,200)
        self.assertEqual((saved['linked'],saved['remaining']),(2,0))
        self.assertEqual(self.request('/api/reimbursements/allocate',body)[1]['linked'],0)
        txs=self.request('/api/bootstrap?month=2026-10')[1]['transactions']
        self.assertEqual(next(tx for tx in txs if tx['id']==receipt['id'])['type'],'reimbursement')
        self.assertEqual(self.request('/api/reimbursements/candidates?receipt_id='+receipt['id']+'&owner=unknown')[0],400)
        base='/api/reimbursements/candidates?receipt_id='+receipt['id']
        self.assertEqual(self.request(base+'&date_from=2026-10-09&date_to=2026-10-01')[0],400)
        self.assertEqual(self.request(base+'&date_from=bad')[0],400)
        status,filtered=self.request(base+'&date_from=1900-01-01&date_to=1900-01-02')
        self.assertEqual(status,200)
        self.assertEqual(filtered['candidates'],[])
        self.assertEqual(filtered['date_from'],'1900-01-01')

    def test_reimbursement_completion_preserves_difference_and_deleting_link_reopens(self):
        account=self.account()
        content='Date,Description,Amount\n10/09/2026,Amazon,-19.50\n10/15/2026,Repayment,19.65\n'
        status,preview=self.request('/api/import/preview',{'account_id':account,'filename':'partial.csv','provider':'generic','content':content})
        self.assertEqual(status,200)
        self.assertEqual(self.request('/api/import/commit',{'draft_id':preview['draft_id']})[0],200)
        txs=self.request('/api/bootstrap?month=2026-10')[1]['transactions']
        receipt=next(tx for tx in txs if tx['amount']==1965)
        expense=next(tx for tx in txs if tx['amount']==-1950)
        status,saved=self.request('/api/reimbursements/allocate',{'receipt_id':receipt['id'],'allocations':[{'transaction_id':expense['id'],'amount':'19.50'}]})
        self.assertEqual((status,saved['remaining']),(200,15))
        body={'receipt_id':receipt['id'],'closed':True,'expected_remaining':20}
        self.assertEqual(self.request('/api/reimbursements/status',body)[0],400)
        body['expected_remaining']=15
        self.assertEqual(self.request('/api/reimbursements/status',body)[0],200)
        ledger=self.request('/api/bootstrap?month=2026-10')[1]
        tx=next(tx for tx in ledger['transactions'] if tx['id']==receipt['id'])
        self.assertTrue(tx['reimbursement_complete'])
        self.assertEqual((tx['amount'],tx['reimbursement_remaining'],tx['review_reason']),(1965,15,''))
        self.assertEqual(ledger['summary']['income'],0)
        self.assertEqual(self.request('/api/links/'+tx['links'][0]['id'],{},'DELETE')[0],200)
        tx=next(tx for tx in self.request('/api/bootstrap?month=2026-10')[1]['transactions'] if tx['id']==receipt['id'])
        self.assertFalse(tx['reimbursement_complete'])
        self.assertEqual(tx['review_reason'],'Link reimbursement')

    def test_reimbursement_progress_save_resumes_as_open_with_saved_links(self):
        account=self.account()
        content='Date,Description,Amount\n10/09/2026,Amazon,-19.50\n10/15/2026,Repayment,19.65\n'
        preview=self.request('/api/import/preview',{'account_id':account,'filename':'progress.csv','provider':'generic','content':content})[1]
        self.assertEqual(self.request('/api/import/commit',{'draft_id':preview['draft_id']})[0],200)
        txs=self.request('/api/bootstrap?month=2026-10')[1]['transactions']
        receipt=next(tx for tx in txs if tx['amount']==1965)
        expense=next(tx for tx in txs if tx['amount']==-1950)
        body={'receipt_id':receipt['id'],'mode':'progress','allocations':[{'transaction_id':expense['id'],'amount':'19.50'}]}
        status,saved=self.request('/api/reimbursements/allocate',body)
        self.assertEqual((status,saved['remaining']),(200,15))
        tx=next(tx for tx in self.request('/api/bootstrap?month=2026-10')[1]['transactions'] if tx['id']==receipt['id'])
        self.assertFalse(tx['reimbursement_complete'])
        self.assertEqual(tx['review_reason'],'Link reimbursement')
        resumed=self.request('/api/reimbursements/candidates?receipt_id='+receipt['id'])[1]
        self.assertEqual(resumed['existing'][0]['to_id'],expense['id'])
        self.assertEqual((resumed['receipt']['used'],resumed['receipt']['available']),(1950,15))
        self.assertEqual(self.request('/api/reimbursements/allocate',body)[1]['linked'],0)

    def test_targets_adjust_and_persist(self):
        status,result=self.request('/api/settings',{'targets':{'needs':45,'savings':30,'wants':25}})
        self.assertEqual(status,200)
        self.assertEqual(result['targets']['savings'],30)
        self.assertEqual(self.request('/api/bootstrap?month=2026-10')[1]['summary']['targets']['needs'],45)

    def test_invalid_targets_do_not_change_settings(self):
        for targets in ({'needs':80,'savings':30,'wants':30},{'needs':50.5,'savings':19.5,'wants':30},{'needs':101,'savings':-1,'wants':0}):
            self.assertEqual(self.request('/api/settings',{'targets':targets})[0],400)
        self.assertEqual(self.request('/api/bootstrap?month=2026-10')[1]['summary']['targets'],{'needs':50,'savings':20,'wants':30})

    def test_origin_and_csrf_protection(self):
        body={'name':'Attempt','kind':'credit','provider':'apple'}
        self.assertEqual(self.request('/api/accounts',body,headers={'Origin':'https://example.com'})[0],403)
        self.assertEqual(self.request('/api/accounts',body,headers={'X-CSRF-Token':'wrong'})[0],403)
        self.assertFalse(self.request('/api/bootstrap?month=2026-10')[1]['accounts'])

    def test_rebinding_host_rejected(self):
        self.assertEqual(self.request('/api/bootstrap',headers={'Host':'evil.example'})[0],403)

    def test_full_import_edit_reimport_flow(self):
        account=self.account()
        self.assertEqual(self.import_csv(account)['added'],1)
        tx=self.request('/api/bootstrap?month=2026-10')[1]['transactions'][0]
        status,_=self.request('/api/transactions/'+tx['id'],{'tags':['trip'],'note':'Important','category_id':'shopping','reviewed':True},'PATCH')
        self.assertEqual(status,200)
        self.assertEqual(self.import_csv(account)['skipped'],1)
        updated=self.request('/api/bootstrap?month=2026-10')[1]['transactions'][0]
        self.assertEqual((updated['tags'],updated['note'],updated['category_name']),(['trip'],'Important','Shopping'))

    def test_chase_account_preview_commit_and_reimport(self):
        status, account = self.request('/api/accounts', {'name':'Chase card','kind':'credit','provider':'chase'})
        self.assertEqual(status, 200)
        content = (Path(__file__).parent / 'fixtures' / 'chase.csv').read_text(encoding='utf-8')
        for expected_added, expected_skipped in ((6, 0), (0, 6)):
            status, preview = self.request('/api/import/preview', {'account_id':account['id'], 'filename':'chase.csv', 'content':content, 'provider':'auto'})
            self.assertEqual(status, 200)
            self.assertEqual(preview['provider'], 'chase')
            self.assertEqual(preview['errors'], [])
            status, result = self.request('/api/import/commit', {'draft_id':preview['draft_id']})
            self.assertEqual(status, 200)
            self.assertEqual((result['added'], result['skipped']), (expected_added, expected_skipped))
        data = self.request('/api/bootstrap?month=2026-11')[1]
        self.assertEqual(len(data['transactions']), 6)
        self.assertEqual(data['summary']['income'], 0)
        self.assertEqual(data['summary']['spent'], 12825)

    def test_capital_bank_account_and_import(self):
        self.assertEqual(self.request('/api/accounts', {'name':'Wrong kind', 'kind':'credit', 'provider':'capitalone_bank'})[0], 400)
        status, account = self.request('/api/accounts', {'name':'Checking','kind':'checking','provider':'capitalone_bank'})
        self.assertEqual(status, 200)
        content = (Path(__file__).parent / 'fixtures' / 'capital-one-bank.csv').read_text(encoding='utf-8')
        status, preview = self.request('/api/import/preview', {'account_id':account['id'], 'filename':'bank.csv', 'content':content, 'provider':'auto'})
        self.assertEqual(status, 200)
        self.assertEqual(preview['provider'], 'capitalone_bank')
        self.assertEqual(preview['errors'], [])
        status, result = self.request('/api/import/commit', {'draft_id':preview['draft_id']})
        self.assertEqual(status, 200)
        self.assertEqual(result['added'], 10)
        data = self.request('/api/bootstrap?month=2026-10')[1]
        incoming = next(t for t in data['transactions'] if t['review_reason'] == 'Confirm transaction type')
        self.assertEqual(incoming['type'], 'income')
        self.request('/api/transactions/'+incoming['id'], {'reviewed':True}, 'PATCH')
        data = self.request('/api/bootstrap?month=2026-10')[1]
        self.assertEqual(next(t for t in data['transactions'] if t['id']==incoming['id'])['review_reason'], '')

    def test_invalid_split_rolls_back_other_edits(self):
        self.import_csv()
        tx=self.request('/api/bootstrap?month=2026-10')[1]['transactions'][0]
        status,_=self.request('/api/transactions/'+tx['id'],{'merchant':'Changed','allocations':[{'category_id':'groceries','amount':'1.00'}]},'PATCH')
        self.assertEqual(status,400)
        self.assertEqual(self.request('/api/bootstrap?month=2026-10')[1]['transactions'][0]['merchant'],tx['merchant'])

    def test_backup_contains_consistent_db_and_original_csv(self):
        self.import_csv()
        status,content=self.request('/api/backup')
        self.assertEqual(status,200)
        archive=zipfile.ZipFile(io.BytesIO(content))
        self.assertIn('budget.sqlite3',archive.namelist())
        self.assertEqual(len([n for n in archive.namelist() if n.startswith('raw/')]),1)
        db_file=Path(self.directory.name)/'restored.sqlite3'
        db_file.write_bytes(archive.read('budget.sqlite3'))
        with sqlite3.connect(str(db_file)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM transactions').fetchone()[0],1)

    def test_manual_inputs_override_and_can_be_cleared(self):
        status,_=self.request('/api/monthly-inputs',{'month':'2026-10','income':'6000','savings':'1500'})
        self.assertEqual(status,200)
        s=self.request('/api/bootstrap?month=2026-10')[1]['summary']
        self.assertEqual((s['income'],s['savings']),(600000,150000))
        self.request('/api/monthly-inputs',{'month':'2026-10','income':'','savings':''})
        self.assertEqual(self.request('/api/bootstrap?month=2026-10')[1]['summary']['income'],0)

    def test_owner_filter_and_account_ownership_edit(self):
        self.import_csv()
        original = self.request('/api/bootstrap?month=2026-10')[1]
        account = original['accounts'][0]
        self.assertEqual(self.request('/api/bootstrap?month=2026-10&owner=partner')[1]['summary']['spent'], 0)
        self.assertEqual(self.request('/api/accounts/'+account['id'], {'owner':'partner'}, 'PATCH')[0], 200)
        self.assertEqual(self.request('/api/bootstrap?month=2026-10&owner=partner')[1]['summary']['spent'], 4250)
        self.assertEqual(self.request('/api/bootstrap?month=2026-10&owner=me')[1]['summary']['spent'], 0)
        self.assertEqual(self.request('/api/bootstrap?month=2026-10')[1]['summary']['spent'], 4250)
        self.assertEqual(self.request('/api/bootstrap?owner=invalid')[0], 400)

    def test_people_labels_and_transaction_override(self):
        self.import_csv()
        self.assertEqual(self.request('/api/people', {'me':'Example','partner':'Other'})[0], 200)
        original = self.request('/api/bootstrap?month=2026-10')[1]
        tx = original['transactions'][0]
        self.assertEqual(original['people']['partner'], 'Other')
        self.assertEqual(self.request('/api/transactions/'+tx['id'], {'owner':'shared'}, 'PATCH')[0], 200)
        self.assertEqual(self.request('/api/bootstrap?month=2026-10&owner=shared')[1]['summary']['spent'], 4250)
        status, export = self.request('/api/export?owner=partner')
        self.assertEqual(status, 200)
        self.assertNotIn(b'Whole Foods', export)

    def test_scoped_monthly_inputs_do_not_override_household(self):
        self.request('/api/monthly-inputs', {'month':'2026-10', 'owner':'partner', 'income':'3000', 'savings':'500'})
        self.assertEqual(self.request('/api/bootstrap?month=2026-10&owner=partner')[1]['summary']['income'], 300000)
        self.assertEqual(self.request('/api/bootstrap?month=2026-10')[1]['summary']['income'], 0)

    def test_demo_requests_leave_personal_data_empty(self):
        demo=self.request('/api/bootstrap?demo=1&month=2026-10')[1]
        self.assertTrue(demo['demo'])
        self.assertGreater(len(demo['transactions']),100)
        real=self.request('/api/bootstrap?month=2026-10')[1]
        self.assertFalse(real['demo'])
        self.assertEqual(real['transactions'],[])

    def test_csv_export_and_unknown_routes(self):
        self.import_csv()
        status,content=self.request('/api/export')
        self.assertEqual(status,200)
        self.assertIn(b'Whole Foods',content)
        self.assertEqual(self.request('/api/not-found')[0],404)
        self.assertEqual(self.request('/../server.py')[0],404)


if __name__=='__main__':
    unittest.main()
