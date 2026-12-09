import json
import itertools
import random
import unittest
from unittest.mock import patch

import server
import test_engine as engine


class ReimbursementTests(unittest.TestCase):
    setUp=engine.EngineTests.setUp
    tearDown=engine.EngineTests.tearDown
    account=engine.EngineTests.account
    transaction=engine.EngineTests.transaction

    def batch(self,receipt,*items):
        return {'receipt_id':receipt,'allocations':[{'transaction_id':tx,'amount':amount} for tx,amount in items]}

    def test_one_payment_covers_several_months_categories_and_a_group(self):
        first=self.transaction(-5000,date='2026-01-01',category='groceries',expected_reimbursement=1)
        second=self.transaction(-4000,date='2026-02-01',category='travel',expected_reimbursement=1)
        third=self.transaction(-3000,date='2026-03-01',category='shopping',expected_reimbursement=1)
        receipt=self.transaction(12000,'income',None,date='2026-04-01',name='Expense repayment')
        self.db.execute('INSERT INTO groups VALUES (?,?,?,?)',('trip','Trip','','#888'))
        for tx in (first,second,third):self.db.execute('INSERT INTO transaction_groups VALUES (?,?)',(tx,'trip'))
        body=self.batch(receipt,(first,'50.00'),(second,'40.00'),(third,'30.00'))
        report=server.allocate_reimbursement(self.db,body)
        self.assertEqual((report['linked'],report['remaining']),(3,0))
        for month in ('2026-01','2026-02','2026-03'):
            self.assertEqual(server.summary(self.db,month)['spent'],0)
        self.assertEqual(server.summary(self.db,'2026-04')['income'],0)
        self.assertEqual(server.bootstrap(self.db,'2026-04')['groups'][0]['net'],0)
        self.assertEqual(server.allocate_reimbursement(self.db,body)['linked'],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],3)

    def test_custom_dates_find_purchase_or_posted_dates_inclusively_and_ignore_amount(self):
        receipt=self.transaction(1965,'income',None,date='2026-10-15')
        purchase=self.transaction(-1950,date='2026-10-11',transaction_date='2026-10-09',name='Amazon.com*ORDER')
        posted=self.transaction(-700,date='2026-10-06',transaction_date='2026-10-04')
        outside=self.transaction(-1965,date='2026-10-12')
        # One date must be inside; a charge spanning both sides isn't itself in range.
        spanning=self.transaction(-800,date='2026-10-11',transaction_date='2026-10-05')
        data=server.reimbursement_candidates(self.db,receipt,date_from='2026-10-06',date_to='2026-10-09')
        self.assertEqual({t['id'] for t in data['candidates']},{purchase,posted})
        self.assertFalse(data['suggestions'])
        self.assertEqual(data['date_from'],'2026-10-06')
        self.assertIn('in your date range',data['suggestion_note'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)

    def test_custom_dates_support_open_bounds_and_bypass_default_window(self):
        receipt=self.transaction(5000,'income',None,date='2026-10-15')
        old=self.transaction(-5000,date='2024-01-01')
        late=self.transaction(-5000,date='2026-12-01')
        self.assertFalse(server.reimbursement_candidates(self.db,receipt)['candidates'])
        before=server.reimbursement_candidates(self.db,receipt,date_to='2024-01-01')
        after=server.reimbursement_candidates(self.db,receipt,date_from='2026-12-01')
        self.assertEqual({t['id'] for t in before['candidates']},{old})
        self.assertEqual({t['id'] for t in after['candidates']},{late})
        self.assertEqual(before['suggestions'][0]['allocations'][0]['transaction_id'],old)
        for kwargs in [{'date_from':'2026-10-32'},{'date_to':'not-a-date'},
                       {'date_from':'2026-10-10','date_to':'2026-10-01'}]:
            with self.subTest(kwargs=kwargs),self.assertRaises(server.ValidationError):
                server.reimbursement_candidates(self.db,receipt,**kwargs)

    def test_selected_expenses_are_fixed_and_only_the_remainder_is_suggested(self):
        receipt=self.transaction(30000,'income',None,date='2026-10-15')
        first=self.transaction(-5000,date='2026-10-01',name='Amazon.com*FIXED-1')
        second=self.transaction(-7000,date='2026-10-02',name='Amazon.com*FIXED-2')
        missing={self.transaction(-8000,date='2026-10-03',name='Amazon.com*REST-1'),
                 self.transaction(-10000,date='2026-10-04',name='Amazon.com*REST-2')}
        self.transaction(-30000,date='2026-10-05',name='Unrelated full-payment coincidence')
        selected=[{'transaction_id':first,'amount':'50'},{'transaction_id':second,'amount':'70'}]
        before=self.db.total_changes
        result=server.reimbursement_candidates(self.db,receipt,selected=selected)
        self.assertEqual((result['fixed_total'],result['suggestion_target']),(12000,18000))
        self.assertEqual({a['transaction_id'] for a in result['suggestions'][0]['allocations']},missing)
        for suggestion in result['suggestions']:
            self.assertEqual(sum(a['amount'] for a in suggestion['allocations']),18000)
            self.assertFalse({first,second}&{a['transaction_id'] for a in suggestion['allocations']})
        self.assertEqual(self.db.total_changes,before)
        self.assertEqual(server.get_one(self.db,'transactions',receipt)['type'],'income')
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)

    def test_remainder_prefers_selected_merchant_and_never_reuses_a_partial_fixed_expense(self):
        receipt=self.transaction(6000,'income',None,date='2026-10-15')
        fixed=self.transaction(-4000,date='2026-10-01',name='Amazon.com*FIXED')
        other=self.transaction(-4000,date='2026-10-02',name='AMAZON MKTPL*REST')
        self.transaction(-4000,date='2026-10-14',name='Unrelated merchant')
        result=server.reimbursement_candidates(self.db,receipt,selected=[{'transaction_id':fixed,'amount':'20'}])
        self.assertEqual(result['suggestions'][0]['allocations'],[{'transaction_id':other,'amount':4000}])
        self.assertIn('selected expenses',result['suggestions'][0]['reason'])
        self.assertFalse(any(a['transaction_id']==fixed for s in result['suggestions'] for a in s['allocations']))
        done=server.reimbursement_candidates(self.db,receipt,selected=[{'transaction_id':fixed,'amount':'40'},{'transaction_id':other,'amount':'20'}])
        self.assertEqual(done['suggestion_target'],0)
        self.assertFalse(done['suggestions'])

    def test_fixed_expenses_can_be_outside_the_search_dates_but_remaining_matches_cannot(self):
        receipt=self.transaction(10000,'income',None,date='2026-10-15')
        fixed=self.transaction(-3000,date='2026-08-01')
        inside=self.transaction(-7000,date='2026-10-07')
        self.transaction(-7000,date='2026-09-07')
        result=server.reimbursement_candidates(self.db,receipt,date_from='2026-10-01',date_to='2026-10-10',
                                             selected=[{'transaction_id':fixed,'amount':'30'}])
        self.assertEqual({tx['id'] for tx in result['candidates']},{inside})
        self.assertEqual(result['suggestions'][0]['allocations'],[{'transaction_id':inside,'amount':7000}])

    def test_remainder_validates_fixed_expenses_and_current_available_balances(self):
        receipt=self.transaction(10000,'income',None)
        fixed=self.transaction(-5000)
        excluded=self.transaction(-5000,duplicate_state='excluded')
        transfer=self.transaction(-5000,'transfer',None)
        partner=self.transaction(-5000,owner='partner')
        foreign=self.transaction(-5000,currency='EUR')
        paid=self.transaction(-2000)
        server.allocate_reimbursement(self.db,self.batch(receipt,(paid,'20')))
        for selected in [None,{},[{}],[{'transaction_id':'missing','amount':'1'}],
                         [{'transaction_id':fixed,'amount':value} for value in ('10','10')]]:
            if selected is None:continue
            with self.subTest(selected=selected),self.assertRaises(server.ValidationError):
                server.reimbursement_candidates(self.db,receipt,selected=selected)
        for tx,amount in [(fixed,'0'),(fixed,'-1'),(fixed,'50.01'),(fixed,'1.001'),
                          (excluded,'1'),(transfer,'1'),(partner,'1'),(foreign,'1'),(paid,'1')]:
            with self.subTest(tx=tx,amount=amount),self.assertRaises(server.ValidationError):
                server.reimbursement_candidates(self.db,receipt,selected=[{'transaction_id':tx,'amount':amount}])
        rest=self.transaction(-6000)
        with self.assertRaises(server.ValidationError):
            server.reimbursement_candidates(self.db,receipt,selected=[{'transaction_id':fixed,'amount':'50'},
                                                                     {'transaction_id':rest,'amount':'40'}])
        self.transaction(-4000)
        valid=server.reimbursement_candidates(self.db,receipt,selected=[{'transaction_id':fixed,'amount':'40'}])
        self.assertEqual((valid['receipt']['available'],valid['suggestion_target']),(8000,4000))
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],1)

    def test_complete_with_difference_leaves_links_and_financial_totals_unchanged_and_can_reopen(self):
        expense=self.transaction(-1950,date='2026-10-09')
        receipt=self.transaction(1965,'income',None,date='2026-10-15')
        server.allocate_reimbursement(self.db,self.batch(receipt,(expense,'19.50')))
        before=server.summary(self.db,'2026-10')
        links=[dict(row) for row in self.db.execute('SELECT * FROM links')]
        tx=lambda:next(tx for tx in server.tx_list(self.db) if tx['id']==receipt)
        self.assertEqual(tx()['review_reason'],'Link reimbursement')
        result=server.set_reimbursement_status(self.db,{'receipt_id':receipt,'closed':True,'expected_remaining':15})
        self.assertEqual((result['allocated'],result['remaining']),(1950,15))
        self.assertTrue(tx()['reimbursement_complete'])
        self.assertEqual(tx()['review_reason'],'')
        self.assertEqual(tx()['reimbursement_closed_balance'],15)
        self.assertFalse(server.needs_attention(tx()))
        self.assertEqual([dict(row) for row in self.db.execute('SELECT * FROM links')],links)
        after=server.summary(self.db,'2026-10')
        for key in ('income','spent','savings'):self.assertEqual(before[key],after[key])
        server.initialize(self.db)
        self.assertTrue(tx()['reimbursement_complete'])
        server.set_reimbursement_status(self.db,{'receipt_id':receipt,'closed':False})
        self.assertFalse(tx()['reimbursement_complete'])
        self.assertEqual(tx()['review_reason'],'Link reimbursement')

    def test_changing_links_reopens_a_completed_reimbursement(self):
        expense=self.transaction(-1950)
        receipt=self.transaction(1965,'income',None)
        server.allocate_reimbursement(self.db,self.batch(receipt,(expense,'19.50')))
        original_link=self.db.execute('SELECT id FROM links WHERE from_id=?',(receipt,)).fetchone()[0]
        server.set_reimbursement_status(self.db,{'receipt_id':receipt,'closed':True,'expected_remaining':15})
        other=self.transaction(-10)
        server.allocate_reimbursement(self.db,self.batch(receipt,(other,'0.10')))
        tx=lambda:next(tx for tx in server.tx_list(self.db) if tx['id']==receipt)
        self.assertEqual(tx()['reimbursement_remaining'],5)
        self.assertFalse(tx()['reimbursement_complete'])
        self.assertIsNone(tx()['reimbursement_closed_balance'])
        server.set_reimbursement_status(self.db,{'receipt_id':receipt,'closed':True,'expected_remaining':5})
        server.delete_link(self.db,original_link)
        self.assertEqual(tx()['reimbursement_remaining'],1955)
        self.assertEqual(tx()['review_reason'],'Link reimbursement')
        self.assertIsNone(tx()['reimbursement_closed_balance'])

    def test_completion_requires_existing_links_and_an_acknowledged_current_difference(self):
        receipt=self.transaction(1965,'reimbursement',None)
        with self.assertRaises(server.ValidationError):
            server.set_reimbursement_status(self.db,{'receipt_id':receipt,'closed':True,'expected_remaining':1965})
        expense=self.transaction(-1950)
        server.allocate_reimbursement(self.db,self.batch(receipt,(expense,'19.50')))
        for body in [{'closed':'true','expected_remaining':15},{'closed':True},
                     {'closed':True,'expected_remaining':20},{'closed':True,'expected_remaining':'15'},
                     {'closed':True,'expected_remaining':True}]:
            with self.subTest(body=body),self.assertRaises(server.ValidationError):
                server.set_reimbursement_status(self.db,dict(body,receipt_id=receipt))
        self.assertIsNone(server.get_one(self.db,'transactions',receipt)['reimbursement_closed_balance'])
        other=self.transaction(-15)
        server.allocate_reimbursement(self.db,self.batch(receipt,(other,'0.15')))
        tx=next(tx for tx in server.tx_list(self.db) if tx['id']==receipt)
        self.assertTrue(tx['reimbursement_complete'])
        self.assertEqual(tx['review_reason'],'')

    def test_save_progress_persists_links_and_remaining_balance_until_explicitly_finished(self):
        receipt=self.transaction(10000,'income',None)
        first=self.transaction(-3000)
        rest=self.transaction(-7000)
        body=dict(self.batch(receipt,(first,'30')),mode='progress')
        saved=server.allocate_reimbursement(self.db,body)
        self.assertEqual((saved['linked'],saved['remaining']),(1,7000))
        tx=lambda:next(tx for tx in server.tx_list(self.db) if tx['id']==receipt)
        self.assertEqual(tx()['reimbursement_in_progress'],1)
        self.assertEqual(tx()['review_reason'],'Link reimbursement')
        server.initialize(self.db)
        resumed=server.reimbursement_candidates(self.db,receipt)
        self.assertEqual((resumed['receipt']['used'],resumed['receipt']['available']),(3000,7000))
        self.assertEqual(resumed['existing'][0]['to_id'],first)
        self.assertNotIn(first,{t['id'] for t in resumed['candidates']})
        self.assertEqual(server.allocate_reimbursement(self.db,body)['linked'],0)
        server.allocate_reimbursement(self.db,dict(self.batch(receipt,(rest,'70')),mode='complete',expected_remaining=0))
        self.assertTrue(tx()['reimbursement_complete'])
        self.assertEqual(tx()['reimbursement_in_progress'],0)
        self.assertEqual(tx()['review_reason'],'')
        # Retrying the earlier progress save must not reopen a subsequently completed payment.
        self.assertEqual(server.allocate_reimbursement(self.db,body)['linked'],0)
        self.assertTrue(tx()['reimbursement_complete'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],2)

    def test_save_progress_can_leave_fully_allocated_payment_open_for_final_review(self):
        receipt=self.transaction(5000,'income',None)
        expense=self.transaction(-5000)
        server.allocate_reimbursement(self.db,dict(self.batch(receipt,(expense,'50')),mode='progress'))
        tx=lambda:next(tx for tx in server.tx_list(self.db) if tx['id']==receipt)
        self.assertEqual(tx()['reimbursement_remaining'],0)
        self.assertFalse(tx()['reimbursement_complete'])
        self.assertEqual(tx()['review_reason'],'Link reimbursement')
        server.set_reimbursement_status(self.db,{'receipt_id':receipt,'closed':True,'expected_remaining':0})
        self.assertTrue(tx()['reimbursement_complete'])
        server.set_reimbursement_status(self.db,{'receipt_id':receipt,'closed':False})
        self.assertFalse(tx()['reimbursement_complete'])

    def test_finish_matching_requires_difference_approval_and_rolls_back_links_on_failure(self):
        receipt=self.transaction(1965,'income',None)
        expense=self.transaction(-1950)
        base=dict(self.batch(receipt,(expense,'19.50')),mode='complete')
        for extra in [{'expected_remaining':15},
                      {'accept_difference':True,'expected_remaining':16}]:
            with self.subTest(extra=extra),self.assertRaises(server.ValidationError):
                server.allocate_reimbursement(self.db,dict(base,**extra))
            self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)
            self.assertEqual(server.get_one(self.db,'transactions',receipt)['type'],'income')
        with self.assertRaises(server.ValidationError):
            server.allocate_reimbursement(self.db,dict(base,mode={}))
        result=server.allocate_reimbursement(self.db,dict(base,accept_difference=True,expected_remaining=15))
        tx=next(tx for tx in server.tx_list(self.db) if tx['id']==receipt)
        self.assertEqual(result['remaining'],15)
        self.assertTrue(tx['reimbursement_complete'])
        self.assertEqual(tx['reimbursement_closed_balance'],15)
        self.assertEqual(tx['reimbursement_in_progress'],0)

    def test_partial_amounts_and_previously_allocated_money(self):
        one=self.transaction(-10000)
        two=self.transaction(-4000)
        receipt=self.transaction(10000,'income',None)
        server.allocate_reimbursement(self.db,self.batch(receipt,(one,'20.00')))
        result=server.allocate_reimbursement(self.db,self.batch(receipt,(two,'30.00')))
        self.assertEqual((result['allocated'],result['remaining']),(5000,5000))
        candidates=server.reimbursement_candidates(self.db,receipt)
        self.assertEqual((candidates['receipt']['used'],candidates['receipt']['available']),(5000,5000))
        self.assertNotIn(one,[tx['id'] for tx in candidates['candidates']])

    def test_invalid_batches_do_not_partially_save(self):
        one=self.transaction(-5000)
        excluded=self.transaction(-5000,duplicate_state='excluded')
        receipt=self.transaction(10000,'income',None)
        for body in (self.batch(receipt,(one,'50.00'),(excluded,'50.00')),
                     self.batch(receipt,(one,'60.00')),self.batch(receipt,(one,'0.00')),
                     self.batch(receipt,(one,'1.001')),self.batch(receipt,(one,'20'),(one,'20'))):
            with self.subTest(body=body):
                with self.assertRaises(server.ValidationError):server.allocate_reimbursement(self.db,body)
                self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)
                self.assertEqual(server.get_one(self.db,'transactions',receipt)['type'],'income')

    def test_stale_expense_and_overallocated_receipt_are_rechecked(self):
        expense=self.transaction(-5000)
        receipt=self.transaction(5000,'income',None)
        other=self.transaction(4000,'income',None)
        server.reimbursement_candidates(self.db,receipt)
        server.allocate_reimbursement(self.db,self.batch(other,(expense,'40.00')))
        with self.assertRaises(server.ValidationError):server.allocate_reimbursement(self.db,self.batch(receipt,(expense,'50.00')))
        self.assertEqual(server.get_one(self.db,'transactions',receipt)['type'],'income')
        new=self.transaction(-10000)
        with self.assertRaises(server.ValidationError):server.allocate_reimbursement(self.db,self.batch(receipt,(new,'60.00')))

    def test_unexpected_write_failure_rolls_back_every_link_and_receipt_type(self):
        first=self.transaction(-5000)
        second=self.transaction(-5000)
        receipt=self.transaction(10000,'income',None)
        original=server.create_link
        calls=[]
        def fail_second(db,body):
            calls.append(body)
            if len(calls)==2:raise server.ValidationError('Simulated failure')
            return original(db,body)
        with patch.object(server,'create_link',side_effect=fail_second):
            with self.assertRaises(server.ValidationError):server.allocate_reimbursement(self.db,self.batch(receipt,(first,'50'),(second,'50')))
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)
        self.assertEqual(server.get_one(self.db,'transactions',receipt)['type'],'income')

    def test_candidates_respect_owner_dates_remaining_cost_and_duplicate_status(self):
        self.account('partner')
        self.db.execute("UPDATE accounts SET owner='partner' WHERE id='partner'")
        receipt=self.transaction(5000,'income',None,date='2026-10-01')
        valid=self.transaction(-5000,date='2026-09-01',expected_reimbursement=1)
        partner=self.transaction(-5000,date='2026-09-02',account='partner')
        future=self.transaction(-5000,date='2026-11-01')
        old=self.transaction(-5000,date='2024-01-01')
        self.transaction(-5000,date='2026-09-02',duplicate_state='pending')
        ids=lambda result:{row['id'] for row in result['candidates']}
        data=server.reimbursement_candidates(self.db,receipt)
        self.assertEqual(ids(data),{valid})
        self.assertTrue(data['suggestions'])
        self.assertEqual(ids(server.reimbursement_candidates(self.db,receipt,'all',True)),{valid,partner,future,old})
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)

    def test_combination_suggestions_use_remaining_cost_and_do_not_reuse_expenses(self):
        rows=[{'id':str(i),'remaining':amount,'group_ids':['trip'],'expected_reimbursement':True} for i,amount in enumerate((5000,4000,3000))]
        suggestions=server.reimbursement_suggestions(rows,12000)
        self.assertTrue(any(len(item['allocations'])==3 for item in suggestions))
        for suggestion in suggestions:
            ids=[item['transaction_id'] for item in suggestion['allocations']]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertEqual(sum(item['amount'] for item in suggestion['allocations']),12000)

    def test_transfers_and_refunds_with_existing_links_are_not_repurposed(self):
        self.account('bank')
        outgoing=self.transaction(-5000,'transfer',None)
        incoming=self.transaction(5000,'transfer',None,account='bank')
        server.create_link(self.db,{'kind':'transfer','from_id':outgoing,'to_id':incoming})
        with self.assertRaises(server.ValidationError):server.reimbursement_candidates(self.db,incoming)
        expense=self.transaction(-2000)
        refund=self.transaction(2000,'refund',None)
        server.create_link(self.db,{'kind':'refund','from_id':refund,'to_id':expense,'amount':'10'})
        with self.assertRaises(server.ValidationError):server.allocate_reimbursement(self.db,self.batch(refund,(expense,'10')))

    def test_marked_combinations_come_before_unrelated_single_amount_matches(self):
        rows=[{'id':str(i),'remaining':amount,'group_ids':[],'expected_reimbursement':True} for i,amount in enumerate((5000,4000,3000))]
        rows.extend({'id':'other'+str(i),'remaining':12000,'group_ids':[],'expected_reimbursement':False} for i in range(10))
        suggestions=server.reimbursement_suggestions(rows,12000)
        self.assertEqual(len(suggestions[0]['allocations']),3)
        self.assertIn('Marked reimbursable',suggestions[0]['reason'])

    def test_search_finds_expenses_beyond_the_old_24_row_cutoff(self):
        rows=[{'id':f'transit-{i}','remaining':300,'group_ids':[],'expected_reimbursement':False} for i in range(75)]
        rows.extend({'id':name,'remaining':amount,'group_ids':[],'expected_reimbursement':False}
                    for name,amount in [('older-one',12345),('older-two',6379)])
        suggestions=server.reimbursement_suggestions(rows,18724)
        self.assertTrue(suggestions)
        self.assertEqual({a['transaction_id'] for a in suggestions[0]['allocations']},{'older-one','older-two'})
        self.assertEqual(suggestions[0]['evidence'],'amount_only')
        self.assertIn('check these belong together',suggestions[0]['reason'])

    def test_marked_and_group_searches_are_not_cut_off_at_40_and_20(self):
        for marked,group in [(True,[]),(False,['work'])]:
            rows=[{'id':f'noise-{i}','remaining':300,'group_ids':group,'expected_reimbursement':marked} for i in range(65)]
            rows.extend({'id':name,'remaining':amount,'group_ids':group,'expected_reimbursement':marked}
                        for name,amount in [('first',12345),('second',6379)])
            with self.subTest(marked=marked):
                suggestions=server.reimbursement_suggestions(rows,18724)
                self.assertEqual(suggestions[0]['evidence'],'marked' if marked else 'group')
                self.assertEqual(len(suggestions[0]['allocations']),2)

    def test_bitset_search_agrees_with_exhaustive_search_and_never_reuses_a_row(self):
        rng=random.Random(24)
        for _ in range(35):
            rows=[{'id':str(i),'remaining':rng.randrange(1,100)} for i in range(10)]
            target=rng.randrange(1,350)
            expected=next((n for n in range(1,5) if any(sum(t['remaining'] for t in choice)==target
                           for choice in itertools.combinations(rows,n))),None)
            result=server.reimbursement_subset(rows,target,max_items=4)
            self.assertEqual(len(result) if result else None,expected)
            if result:
                self.assertEqual(sum(t['remaining'] for t in result),target)
                self.assertEqual(len(result),len({t['id'] for t in result}))

    def test_remaining_balances_alternatives_and_large_amounts(self):
        rows=[{'id':name,'remaining':amount,'group_ids':[],'expected_reimbursement':False}
              for name,amount in [('a',4000),('b',6000),('c',3000),('d',7000)]]
        suggestions=server.reimbursement_suggestions(rows,10000)
        self.assertEqual(len(suggestions),2)
        self.assertEqual({frozenset(a['transaction_id'] for a in s['allocations']) for s in suggestions},
                         {frozenset(['a','b']),frozenset(['c','d'])})
        self.assertIsNone(server.reimbursement_subset([{'id':'once','remaining':100}],200))
        large=[{'id':'big','remaining':1000001},{'id':'small','remaining':2000003}]
        self.assertEqual(len(server.reimbursement_subset(large,3000004)),2)

    def test_searching_does_not_classify_the_payment_or_write_links(self):
        for day in range(1,26):
            self.transaction(-300,date=f'2026-08-{day:02d}')
        self.transaction(-12345,date='2026-07-01')
        self.transaction(-6379,date='2026-07-02')
        receipt=self.transaction(18724,'income',None,date='2026-08-28')
        data=server.reimbursement_candidates(self.db,receipt)
        self.assertTrue(data['suggestions'])
        self.assertIn('all 27 eligible expenses',data['suggestion_note'])
        self.assertEqual(server.get_one(self.db,'transactions',receipt)['type'],'income')
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)

    def test_original_187_24_batch_ranks_five_split_amazon_charges_first(self):
        # The expense report has 15.96 + 127.18 + 44.10. The bank splits 44.10
        # into 27.51 + 9.93 + 6.66 and posts 15.96 after the reimbursement.
        charges=[('Amazon.com*ORDER-A',1596,'2026-09-01'),
                 ('AMAZON MKTPL*ORDER-B',12718,'2026-08-21'),
                 ('Amazon.com*ORDER-C',2751,'2026-08-16'),
                 ('Amazon.com*ORDER-D',993,'2026-08-14'),
                 ('Amazon.com*ORDER-E',666,'2026-08-14')]
        correct={self.transaction(-amount,date=date,name=name) for name,amount,date in charges}
        # An older four-charge Amazon coincidence must not outrank the true five
        # nearby charges simply because it uses fewer transactions.
        self.transaction(-2384,date='2026-08-26',name='Amazon.com*UNRELATED-A')
        self.transaction(-3131,date='2026-08-07',name='AMAZON MKTPL*UNRELATED-B')
        self.transaction(-491,date='2026-07-26',name='Amazon.com*UNRELATED-C')
        # Several September purchases can also add up by coincidence. They must
        # not displace August expenses just because their absolute dates are close.
        for name,amount,date in [('F',2939,'2026-08-28'),('G',2299,'2026-08-31'),
                                 ('H',2299,'2026-09-06'),('I',3578,'2026-09-06'),('J',5225,'2026-09-08')]:
            self.transaction(-amount,date=date,name=f'Amazon.com*UNRELATED-{name}')
        self.transaction(-1433,date='2026-08-26',name='Game store')
        self.transaction(-4573,date='2026-08-27',name='Restaurant')
        for i in range(35):self.transaction(-300,date='2026-08-28',name=f'Transit {i}')
        receipt=self.transaction(18724,'income',None,date='2026-08-28')
        result=server.reimbursement_candidates(self.db,receipt)
        first=result['suggestions'][0]
        self.assertEqual(first['evidence'],'merchant')
        self.assertEqual({a['transaction_id'] for a in first['allocations']},correct)
        self.assertEqual(sum(a['amount'] for a in first['allocations']),18724)
        self.assertEqual(first['late_charges'],1)
        self.assertEqual((first['date_from'],first['date_to']),('2026-08-14','2026-09-01'))
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)
        september_before=server.summary(self.db,'2026-09')['spent']
        allocations=[(a['transaction_id'],str(a['amount']/100)) for a in first['allocations']]
        linked=server.allocate_reimbursement(self.db,self.batch(receipt,*allocations))
        self.assertEqual((linked['linked'],linked['remaining']),(5,0))
        self.assertEqual(server.summary(self.db,'2026-09')['spent'],september_before-1596)
        late=next(t for t in result['candidates'] if t['id'] in correct and t['days_after_payment'])
        self.assertEqual(server.get_one(self.db,'transactions',late['id'])['date'],'2026-09-01')

    def test_late_posting_grace_is_bounded_and_all_dates_can_expand_it(self):
        receipt=self.transaction(10000,'income',None,date='2026-08-28')
        edge=self.transaction(-4000,date='2026-09-11')
        outside=self.transaction(-6000,date='2026-09-12')
        result=server.reimbursement_candidates(self.db,receipt)
        self.assertEqual({t['id'] for t in result['candidates']},{edge})
        self.assertEqual(result['candidates'][0]['days_after_payment'],14)
        self.assertEqual({t['id'] for t in server.reimbursement_candidates(self.db,receipt,all_dates=True)['candidates']},
                         {edge,outside})

    def test_merchant_identity_combines_order_references_without_merging_processors(self):
        for name in ['Amazon.com*ORDER123','AMAZON MKTPL*ORDER456','AMAZON RETA*ORDER789',
                     'AMZN MKTP US*ORDER321','Amazon Marketplace','AplPay Amazon.com*ORDER111']:
            self.assertEqual(server.reimbursement_merchant(name),('amazon','Amazon'))
        self.assertNotEqual(server.reimbursement_merchant('Amazon Web Services')[0],'amazon')
        self.assertNotEqual(server.reimbursement_merchant('PAYPAL *OTHER SHOP')[0],
                            server.reimbursement_merchant('PAYPAL *DIFFERENT SHOP')[0])

    def test_same_merchant_prioritization_uses_nearby_charges_not_old_coincidences(self):
        rows=[{'id':'older-a','merchant':'Amazon.com*A','date':'2025-12-01','account_name':'Card','remaining':4000,'group_ids':[],'expected_reimbursement':False},
              {'id':'older-b','merchant':'AMAZON MKTPL*B','date':'2025-12-02','account_name':'Card','remaining':6000,'group_ids':[],'expected_reimbursement':False}]
        suggestions=server.reimbursement_suggestions(rows,10000,'2026-08-28')
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0]['evidence'],'amount_only')

    def test_recent_matching_can_prefer_three_nearby_charges_to_an_older_pair(self):
        rows=[{'id':str(i),'remaining':amount} for i,amount in enumerate([2,3,5,6,4])]
        self.assertEqual(len(server.reimbursement_subset(rows,10)),2)
        recent=server.reimbursement_subset(rows,10,prefer_recent=True)
        self.assertEqual({row['id'] for row in recent},{'0','1','2'})

    def test_193_07_batch_exposes_misclassified_coinbase_then_finds_correct_pair(self):
        grocery=self.transaction(-16807,date='2026-07-28',name="Trader Joe's")
        coinbase=self.transaction(-2500,'transfer',None,date='2026-07-27',name='Coinbase',
                                  reviewed=0,category_source='source rule')
        receipt=self.transaction(19307,'income',None,date='2026-08-06')
        result=server.reimbursement_candidates(self.db,receipt)
        self.assertNotIn(coinbase,{t['id'] for t in result['candidates']})
        diagnostic=result['classification_matches'][0]
        self.assertEqual(diagnostic['blocked_ids'],[coinbase])
        self.assertEqual({t['id'] for t in diagnostic['transactions']},{grocery,coinbase})
        self.assertEqual(server.get_one(self.db,'transactions',coinbase)['type'],'transfer')
        with self.assertRaises(server.ValidationError):
            server.allocate_reimbursement(self.db,self.batch(receipt,(grocery,'168.07'),(coinbase,'25.00')))
        self.assertEqual(self.db.execute('SELECT count(*) FROM links').fetchone()[0],0)
        server.update_tx(self.db,coinbase,{'type':'expense','reviewed':True})
        result=server.reimbursement_candidates(self.db,receipt)
        self.assertFalse(result['classification_matches'])
        self.assertEqual({a['transaction_id'] for a in result['suggestions'][0]['allocations']},{grocery,coinbase})
        self.assertEqual(server.allocate_reimbursement(self.db,self.batch(receipt,(grocery,'168.07'),(coinbase,'25.00')))['remaining'],0)

    def test_classification_diagnostics_exclude_confirmed_or_linked_transfers(self):
        receipt=self.transaction(2500,'income',None,date='2026-08-06')
        confirmed=self.transaction(-2500,'transfer',None,date='2026-07-27',reviewed=1)
        custom=self.transaction(-2500,'transfer',None,date='2026-07-27',reviewed=0,category_source='rule')
        self.account('bank')
        paired=self.transaction(-2500,'transfer',None,date='2026-07-27',reviewed=0)
        incoming=self.transaction(2500,'transfer',None,date='2026-07-27',account='bank')
        server.create_link(self.db,{'kind':'transfer','from_id':paired,'to_id':incoming})
        self.assertFalse(server.reimbursement_candidates(self.db,receipt)['classification_matches'])
        for tx_id in [confirmed,custom,paired]:
            self.assertEqual(server.get_one(self.db,'transactions',tx_id)['type'],'transfer')

    def test_nearby_pair_outranks_large_same_merchant_and_old_amount_coincidences(self):
        def row(name,amount,date,merchant):
            return {'id':name,'remaining':amount,'date':date,'merchant':merchant,'account_name':'Card',
                    'expected_reimbursement':False,'group_ids':[]}
        rows=[row('grocery',16807,'2026-07-28',"Trader Joe's"),row('fee',2500,'2026-07-27','Coinbase')]
        rows.extend(row(str(i),amount,'2026-08-01',f'Amazon.com*ORDER-{i}')
                    for i,amount in enumerate([2068,3131,3344,1295,5225,2410,1834]))
        rows.extend([row('old-a',2119,'2026-06-27','Cafe'),row('old-b',17188,'2026-04-20','Restaurant')])
        suggestions=server.reimbursement_suggestions(rows,19307,'2026-08-06')
        self.assertEqual({a['transaction_id'] for a in suggestions[0]['allocations']},{'grocery','fee'})
        self.assertIn('nearby',suggestions[0]['reason'])

    def test_old_classification_matches_require_all_dates(self):
        old=self.transaction(-2500,'transfer',None,date='2026-05-08',reviewed=0)
        receipt=self.transaction(2500,'income',None,date='2026-08-06')
        self.assertFalse(server.reimbursement_candidates(self.db,receipt)['classification_matches'])
        result=server.reimbursement_candidates(self.db,receipt,all_dates=True)
        self.assertEqual(result['classification_matches'][0]['blocked_ids'],[old])
