const assert=require('node:assert/strict');
const {test}=require('node:test');
const flows=require('../web/transaction-flows.js');
const receipt=(kind,amount,to_id='purchase')=>({kind,amount,to_id,from_id:'receipt'});
const purchase=(links=[],extra={})=>({id:'purchase',type:'expense',amount:-10000,links,...extra});

test('reimbursement filters distinguish received payments from expected payments and refunds',()=>{
 const unpaid=purchase([],{expected_reimbursement:true});
 const partial=purchase([receipt('reimbursement',2500)]);
 const full=purchase([receipt('reimbursement',6000),receipt('reimbursement',4000)]);
 const refunded=purchase([receipt('refund',10000)],{reimbursed:10000});
 const incoming={id:'receipt',type:'reimbursement',amount:10000,links:full.links};
 const entries=[unpaid,partial,full,refunded,incoming];
 assert.deepEqual(entries.map(flows.reimbursementStatus),['none','partial','full','none','none']);
 assert.deepEqual(entries.filter(t=>flows.matchesReimbursement(t,'hide-full')),[unpaid,partial,refunded,incoming]);
 assert.deepEqual(entries.filter(t=>flows.matchesReimbursement(t,'hide-any')),[unpaid,refunded,incoming]);
 assert.deepEqual(entries.filter(t=>flows.matchesReimbursement(t,'only')),[partial,full]);
 assert.deepEqual(entries.filter(t=>flows.matchesReimbursement(t,'all')),entries);
});

test('a reimbursed purchase with the rest refunded has no remaining personal cost',()=>{
 const tx=purchase([receipt('reimbursement',6000),receipt('refund',4000)]);
 assert.equal(flows.reimbursementStatus(tx),'full');
 assert.equal(flows.matchesReimbursement(tx,'hide-full'),false);
});

test('unrelated links and transfers do not make a purchase reimbursed',()=>{
 const tx=purchase([receipt('reimbursement',10000,'other-purchase'),receipt('transfer',10000)]);
 assert.equal(flows.reimbursementStatus(tx),'none');
 assert.equal(flows.reimbursementStatus(purchase([receipt('reimbursement',10000)],{type:'transfer'})),'none');
 assert.equal(flows.reimbursementStatus(purchase([receipt('reimbursement',0)])),'none');
 assert.equal(flows.matchesReimbursement({id:'new',type:'expense',amount:-100},'hide-any'),true);
});
const rows=[
  {id:'pay',type:'income',amount:10000},
  {id:'buy',type:'expense',amount:-5000},
  {id:'refund',type:'refund',amount:1000},
  {id:'repay',type:'reimbursement',amount:500},
  {id:'transfer-in',type:'transfer',amount:3000},
  {id:'transfer-out',type:'transfer',amount:-3000},
  {id:'save',type:'savings_contribution',amount:-2000},
  {id:'withdraw',type:'savings_withdrawal',amount:2000},
];
const groups=flows.groups(rows),keys=flows.keys(groups);
const ids=selection=>rows.filter(row=>flows.matches(row,selection)).map(row=>row.id);
test('directions partition the ledger by amount and include transfers and savings',()=>{
  const incoming=groups.find(group=>group.id==='in').options.map(option=>option.id);
  const outgoing=groups.find(group=>group.id==='out').options.map(option=>option.id);
  assert.deepEqual(ids(incoming),['pay','refund','repay','transfer-in','withdraw']);
  assert.deepEqual(ids(outgoing),['buy','transfer-out','save']);
  assert.equal(new Set([...ids(incoming),...ids(outgoing)]).size,rows.length);
});
test('arbitrary combinations are a union and transfers keep their direction',()=>{
  assert.deepEqual(ids(['in:income','in:refund','out:transfer']),['pay','refund','transfer-out']);
  assert.deepEqual(ids(['in:transfer']),['transfer-in']);
});
test('clearing means no rows, selecting all means every row',()=>{
  assert.deepEqual(ids([]),[]);
  assert.equal(ids(null).length,rows.length);
  assert.deepEqual(flows.toggle(null,keys,false,keys),[]);
  assert.equal(flows.toggle([],keys,true,keys),null);
});
test('parent toggles preserve other groups and expose mixed states',()=>{
  const incoming=groups[0].options.map(option=>option.id);
  const outgoing=groups[1].options.map(option=>option.id);
  const selection=flows.toggle(null,incoming,false,keys);
  assert.deepEqual(selection,outgoing);
  assert.equal(flows.summary(selection,groups),'Outflows');
  const mixed=flows.toggle(selection,['in:income'],true,keys);
  assert.equal(flows.checkState(mixed,incoming),'mixed');
  assert.equal(flows.checkState(mixed,outgoing),'all');
  assert.equal(flows.toggle(mixed,incoming,true,keys),null);
});
test('existing income and spending drilldowns retain their meaning',()=>{
  assert.deepEqual(ids(flows.fromType('income',groups)),['pay']);
  assert.deepEqual(ids(flows.fromType('spending',groups)),['buy','refund']);
  assert.deepEqual(ids(flows.fromType('transfer',groups)),['transfer-in','transfer-out']);
  assert.equal(flows.fromType('',groups),null);
});
test('zero amounts and unusual type/sign combinations remain selectable',()=>{
  const unusual=[{type:'expense',amount:20},{type:'refund',amount:-20},{type:'expense',amount:0}];
  const options=flows.groups(unusual),all=flows.keys(options);
  assert.equal(new Set(all).size,all.length);
  for(const row of unusual){assert.ok(all.includes(flows.key(row)));assert.ok(flows.matches(row,all));}
  assert.equal(flows.key(unusual[2]),'zero');
  assert.equal(flows.matches(unusual[2],all.filter(id=>id.startsWith('out:'))),false);
});
test('both sides of a savings withdrawal show the same route and opposite directions',()=>{
  const link={kind:'transfer',from_id:'s',to_id:'c'};
  const source={id:'s',account_id:'saving',account_kind:'savings',account_name:'360 Performance Savings · 7364',type:'transfer',amount:-600000,links:[link]};
  const dest={id:'c',account_id:'checking',account_kind:'checking',account_name:'360 Checking · 7909',type:'savings_withdrawal',amount:600000,links:[link]};
  for(const tx of [source,dest]){
    const view=flows.transfer(tx,[source,dest]);
    assert.equal(view.from,source);assert.equal(view.to,dest);assert.equal(view.savingsChange,-600000);assert.equal(view.matched,true);
  }
  assert.equal(flows.transfer(source,[source,dest]).label,'Transfer out');
  assert.equal(flows.transfer(dest,[source,dest]).label,'Transfer in');
  assert.equal(flows.accountLabel(source),'Savings · 7364');
  assert.equal(flows.accountLabel(dest),'Checking · 7909');
});
test('movement between savings accounts has no net savings effect',()=>{
  const link={kind:'transfer',from_id:'a',to_id:'b'};
  const source={id:'a',account_kind:'savings',type:'transfer',amount:-10000,links:[link]};
  const dest={id:'b',account_kind:'investment',type:'transfer',amount:10000,links:[link]};
  assert.equal(flows.transfer(source,[source,dest]).savingsChange,0);
});
test('missing counterparts stay unknown, and income is not presented as a transfer',()=>{
  const tx={id:'c',account_name:'Checking',type:'savings_withdrawal',amount:1000,links:[{kind:'transfer',from_id:'missing',to_id:'c'}]};
  const view=flows.transfer(tx,[tx]);
  assert.equal(view.matched,false);assert.equal(view.from,null);assert.equal(view.to,tx);assert.equal(view.savingsChange,null);
  assert.equal(flows.transfer({type:'income',amount:1000},[]),null);
});
test('unpaired M1 contributions identify the provider and keep savings separate from spending',()=>{
 const tx={id:'m1',type:'savings_contribution',amount:-10000,savings_parts:[{external:true,destination_name:'M1',amount:10000}]};
 const flow=flows.transfer(tx,[tx]);
 assert.equal(flow.label,'Savings contribution');assert.equal(flow.externalName,'M1');
 assert.equal(flow.matched,false);assert.equal(flow.savingsChange,10000);
});
test('income-source filters combine sources and preserve legacy single-source links',()=>{
 const income=[{type:'income',income_source:'job_pay'},{type:'income',income_source:'interest'},{type:'income',income_source:'gift'},{type:'reimbursement',income_source:'job_pay'}];
 assert.deepEqual(income.filter(tx=>flows.matchesIncomeSource(tx,['job_pay','interest'])).map(tx=>tx.income_source),['job_pay','interest']);
 assert.equal(income.filter(tx=>flows.matchesIncomeSource(tx,[])).length,0);
 assert.equal(income.filter(tx=>flows.matchesIncomeSource(tx,'job_pay')).length,1);
 assert.equal(income.filter(tx=>flows.matchesIncomeSource(tx,null)).length,4);
 assert.equal(income.filter(tx=>flows.matchesIncomeSource(tx,'')).length,4);
 const ids=['job_pay','interest','gift'];
 let selected=flows.toggle(null,ids,false,ids);
 selected=flows.toggle(selected,['job_pay'],true,ids);selected=flows.toggle(selected,['interest'],true,ids);
 assert.deepEqual(selected,['job_pay','interest']);
 assert.equal(flows.checkState(selected,ids),'mixed');
 assert.equal(flows.toggle(selected,ids,true,ids),null);
});
