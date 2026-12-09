const assert=require('node:assert/strict');
const {test}=require('node:test');
const Navigation=require('../web/navigation.js');

function fixture(){
  const entries=[];let cursor=-1,scroll=0;
  const view={page:'patterns',owner:'partner',month:'2026-08',patternEnd:'2026-08',patternMonths:3,
    search:'',account:'',flowTypes:null,incomeSource:'',incomeFrequency:'',allTime:false,tablePage:0};
  const history={
    replaceState(entry,_,url){entries[cursor=Math.max(0,cursor)]={entry:structuredClone(entry),url};},
    pushState(entry,_,url){entries.splice(++cursor);entries.push({entry:structuredClone(entry),url});},
    back(){return entries[--cursor].entry;},forward(){return entries[++cursor].entry;},
    get state(){return entries[cursor].entry;},get entries(){return entries;}
  };
  const nav=Navigation.create(history,()=>view,()=>scroll);
  return {view,history,nav,setScroll(value){scroll=value;}};
}

test('Back and Forward retain the source window, person, filters, pagination and scroll',()=>{
  const {view,nav,history,setScroll}=fixture();
  setScroll(780);nav.remember();assert.equal(nav.canGoBack(),false);
  Object.assign(view,{page:'transactions',allTime:true,dateFrom:'2026-06-01',dateTo:'2026-08-31',flowTypes:['in:income'],incomeSource:'job_pay',reimbursementFilter:'hide-any'});
  nav.push();setScroll(240);view.search='Payroll';view.tablePage=2;nav.remember();
  Object.assign(view,{page:'settings',search:'',incomeSource:'',tablePage:0});nav.push();
  const transactions=nav.accept(history.back());Object.assign(view,transactions.view);
  assert.equal(transactions.scroll,240);assert.equal(view.search,'Payroll');assert.equal(view.tablePage,2);
  assert.deepEqual(view.flowTypes,['in:income']);assert.equal(view.dateFrom,'2026-06-01');assert.equal(view.incomeSource,'job_pay');
  assert.equal(view.reimbursementFilter,'hide-any');
  const patterns=nav.accept(history.back());Object.assign(view,patterns.view);
  assert.equal(patterns.scroll,780);assert.equal(view.page,'patterns');assert.equal(view.owner,'partner');
  assert.equal(view.patternMonths,3);assert.equal(view.patternEnd,'2026-08');assert.equal(nav.canGoBack(),false);
  assert.equal(nav.accept(history.forward()).view.page,'transactions');assert.equal(nav.canGoBack(),true);
});

test('Filter edits replace their entry; navigating after Back discards the forward branch',()=>{
  const {view,nav,history}=fixture();nav.remember();
  view.page='transactions';nav.push();
  for(const search of ['a','am','amex']){view.search=search;nav.remember();}
  assert.equal(history.entries.length,2);
  Object.assign(view,nav.accept(history.back()).view);view.page='groups';nav.push();
  assert.equal(history.entries.length,2);assert.equal(history.state.view.page,'groups');assert.equal(history.state.index,1);
});

test('Reload accepts its saved entry; URLs and history omit ledger and editing data',()=>{
  const {view,nav,history,setScroll}=fixture();nav.remember();
  Object.assign(view,{page:'transactions',search:'private payee',account:'bank-account',data:{transactions:[{amount:50000}]},
    matcher:{receiptId:'private'},draft:{raw:'private CSV'},files:['secret.csv'],selected:new Set(['tx'])});
  nav.push();setScroll(120);nav.remember();
  const reloaded=Navigation.create(history,()=>view,()=>0),saved=reloaded.accept(history.state);
  assert.equal(saved.scroll,120);assert.equal(saved.view.search,'private payee');assert.equal(reloaded.canGoBack(),true);
  assert.equal(history.entries[1].url,'#transactions');
  for(const key of ['data','matcher','draft','files','selected'])assert.equal(key in saved.view,false);
});

test('Snapshots detach filter arrays, preserve an empty selection, and reject unrelated history',()=>{
  const view={page:'transactions',flowTypes:[]},saved=Navigation.snapshot(view);
  view.flowTypes.push('out:expense');assert.deepEqual(saved.flowTypes,[]);
  assert.equal(Navigation.snapshot({page:'unknown'}).page,'overview');
  const {nav}=fixture();assert.equal(nav.accept({}),null);assert.equal(nav.accept({balanceNavigation:1,index:-1,view}),null);
});

test('breakdown pages preserve their selected analysis, month and owner in history',()=>{
  const saved=Navigation.snapshot({page:'breakdown',breakdownKind:'surplus',month:'2026-09',owner:'partner'});
  assert.equal(saved.page,'breakdown');assert.equal(saved.breakdownKind,'surplus');assert.equal(saved.month,'2026-09');assert.equal(saved.owner,'partner');
});
test('table sort and grouping preferences survive navigation without storing expanded payees',()=>{
 const saved=Navigation.snapshot({page:'transactions',sortMode:'amount-asc',groupMode:'merchant',expandedTableGroups:new Set(['private payee'])});
 assert.equal(saved.sortMode,'amount-asc');assert.equal(saved.groupMode,'merchant');assert.equal('expandedTableGroups' in saved,false);
});
test('multiselect income sources survive history and detach from mutable arrays',()=>{
 const view={page:'transactions',incomeSource:['job_pay','interest']},saved=Navigation.snapshot(view);
 view.incomeSource.push('gift');assert.deepEqual(saved.incomeSource,['job_pay','interest']);
 assert.deepEqual(Navigation.snapshot({page:'transactions',incomeSource:[]}).incomeSource,[]);
 assert.equal(Navigation.snapshot({page:'transactions',incomeSource:null}).incomeSource,null);
 assert.equal(Navigation.snapshot({page:'transactions',incomeSource:'interest'}).incomeSource,'interest');
});
test('savings destination drilldowns retain their destination and selected period',()=>{
 const saved=Navigation.snapshot({page:'transactions',savingsDestination:'external:me:m1',dateFrom:'2026-05-01',dateTo:'2026-10-31'});
 assert.equal(saved.savingsDestination,'external:me:m1');assert.equal(saved.dateFrom,'2026-05-01');assert.equal(saved.dateTo,'2026-10-31');
});
test('patterns savings chart toggle survives navigation in either state',()=>{
 for(const patternIncludeSavings of [true,false])
  assert.equal(Navigation.snapshot({page:'patterns',patternIncludeSavings}).patternIncludeSavings,patternIncludeSavings);
});
