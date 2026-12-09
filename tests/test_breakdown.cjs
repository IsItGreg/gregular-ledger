const assert=require('node:assert/strict');
const {test}=require('node:test');
const {build}=require('../web/breakdown.js');
const summary={month:'2026-10',savings_activity:[{transaction_id:'deposit',amount:5000}]};
const tx=(id,parts,extra={})=>({id,merchant:id,account_id:'card',account_name:'Card',date:'2026-10-01',type:'expense',amount:-10000,spending_parts:parts,...extra});
const part=(bucket,amount,id=bucket)=>({bucket,amount,category_id:id,name:id});
test('breakdowns count only the requested net split, exclude duplicates and other months',()=>{
 const rows=[tx('split',[part('needs',4200),part('wants',2801)]),tx('refund',[part('needs',-1000)],{type:'refund'}),
   tx('pending',[part('needs',99999)],{duplicate_state:'pending'}),tx('old',[part('needs',99999)],{date:'2026-09-30'})];
 const needs=build(rows,summary,'needs'),wants=build(rows,summary,'wants');
 assert.equal(needs.total,3200);assert.equal(needs.count,2);assert.equal(wants.total,2801);
 assert.equal(needs.accounts[0].amount,3200);assert.equal(needs.purchases.find(p=>p.id==='split').amount,4200);
 assert.equal(build(rows,summary,'spending').total,6001);
});
test('merchant counts do not double count split parts',()=>{
 const data=build([tx('one',[part('needs',3000,'groceries'),part('needs',2000,'housing')])],summary,'needs');
 assert.equal(data.merchants[0].count,1);assert.equal(data.total,5000);assert.equal(data.categories.length,2);
});
test('income excludes reimbursements; savings uses the exact accounting entries',()=>{
 const rows=[tx('deposit',[],{type:'income',amount:5000,income_source:'job_pay'}),tx('repayment',[],{type:'reimbursement',amount:10000})];
 assert.equal(build(rows,summary,'income').total,5000);assert.equal(build(rows,summary,'savings').total,5000);
 assert.equal(build(rows,summary,'savings').count,1);
});
test('the same merchant across exports groups despite case and spacing differences',()=>{
 const data=build([tx('one',[part('wants',3000)],{merchant:'GETYOURGUIDE TICKETS'}),tx('two',[part('wants',2000)],{merchant:'Getyourguide  Tickets'})],summary,'wants');
 assert.equal(data.merchants.length,1);assert.equal(data.merchants[0].amount,5000);assert.equal(data.merchants[0].count,2);
});
test('pie uses actual period category totals and separates net credits',()=>{
 const {pieSlices}=require('../web/breakdown.js');
 const chart=pieSlices([{id:'rent',total:600},{id:'food',total:400},{id:'credit',total:-50},{id:'zero',total:0}]);
 assert.equal(chart.total,1000);assert.equal(chart.credits,-50);assert.equal(chart.slices.length,2);
 assert.equal(chart.slices[0].share,.6);assert.equal(chart.slices[0].start,0);assert.equal(chart.slices[1].end,1);
 assert.equal(chart.total+chart.credits,950);
 assert.deepEqual(pieSlices([]),{total:0,credits:0,slices:[]});
 assert.equal(pieSlices([{id:'only',total:123}]).slices[0].share,1);
});

test('spending mix puts Needs and Wants in contiguous ranges without losing category credits',()=>{
 const {spendingMix}=require('../web/breakdown.js');
 const categories=[{id:'trip',name:'Travel',bucket:'wants',total:200},
  {id:'rent',name:'Rent',bucket:'needs',total:600},{id:'other',name:'Uncategorized',total:100},
  {id:'credit',name:'Credit',bucket:'needs',total:-50},{id:'fun',name:'Fun',bucket:'wants',total:100}];
 const chart=spendingMix(categories);
 assert.deepEqual(chart.slices.map(s=>s.id),['rent','trip','fun','other']);
 assert.deepEqual(chart.groups.map(g=>[g.id,g.total]),[['needs',550],['wants',300],['uncategorized',100]]);
 assert.equal(chart.total,1000);assert.equal(chart.credits,-50);assert.equal(chart.netTotal,950);
 for(const group of chart.groups){
  const slices=chart.slices.filter(s=>group.categories.some(c=>c.id===s.id));
  assert.ok(Math.abs(slices[0].start-group.start)<1e-12);
  assert.ok(Math.abs(slices.at(-1).end-group.end)<1e-12);
 }
 assert.equal(categories[0].id,'trip');
});

test('spending mix supports one bucket, no activity and net-credit-only categories',()=>{
 const {spendingMix}=require('../web/breakdown.js');
 const one=spendingMix([{id:'food',name:'Food',bucket:'needs',total:100}]);
 assert.equal(one.groups[0].share,1);assert.equal(one.groups[0].end,1);
 assert.equal(spendingMix([]).netTotal,0);
 const credit=spendingMix([{id:'food',name:'Food',bucket:'needs',total:-500}]);
 assert.equal(credit.total,0);assert.equal(credit.netTotal,-500);assert.equal(credit.slices.length,0);
 assert.equal(credit.groups[0].total,-500);
});

test('savings destinations keep both legs when existing savings move to a brokerage',()=>{
 const data=build([tx('move',[],{type:'savings_contribution'})],{...summary,savings_activity:[
  {transaction_id:'move',amount:-5000,destination_id:'account:saving',destination_name:'Savings'},
  {transaction_id:'move',amount:5000,destination_id:'external:me:m1',destination_name:'M1'}]},'savings');
 assert.equal(data.total,0);
 assert.deepEqual(data.accounts.map(a=>[a.name,a.amount]),[['M1',5000],['Savings',-5000]]);
});

test('optional savings slice uses net savings once, rather than gross destination inflows',()=>{
 const {spendingMix}=require('../web/breakdown.js');
 const categories=[{id:'rent',bucket:'needs',total:600},{id:'fun',bucket:'wants',total:200},{id:'credit',bucket:'needs',total:-20}];
 const savings={net:300,added:1200,destinations:[]};
 const chart=spendingMix(categories,savings);
 assert.deepEqual(chart.groups.map(g=>[g.id,g.total]),[['needs',580],['wants',200],['savings',300],['uncategorized',0]]);
 assert.equal(chart.total,1100);assert.equal(chart.netTotal,1080);assert.equal(chart.credits,-20);
 assert.equal(chart.slices.find(s=>s.id==='net-savings').total,300);
 assert.equal(spendingMix(categories).total,800);assert.equal(spendingMix(categories).netTotal,780);
});

test('savings destination mix fills only the net parent and preserves actual destination changes',()=>{
 const {spendingMix}=require('../web/breakdown.js');
 const chart=spendingMix([{id:'rent',bucket:'needs',total:600}],{net:300,destinations:[
  {destination_id:'m1',destination_name:'M1',destination_owner:'me',net:600},
  {destination_id:'shared',destination_name:'Shared',destination_owner:'shared',net:400},
  {destination_id:'old',destination_name:'Old savings',net:-700},{destination_id:'zero',net:0}]});
 const savings=chart.groups.find(row=>row.id==='savings'),destinations=chart.slices.filter(row=>row.destination_id);
 assert.equal(chart.total,900);assert.equal(chart.netTotal,900);assert.equal(savings.total,300);
 assert.deepEqual(destinations.map(row=>[row.destination_id,row.total,row.destinationShare]),[['m1',600,.6],['shared',400,.4]]);
 assert.equal(destinations[0].destination_owner,'me');
 assert.equal(destinations[0].start,savings.start);assert.equal(destinations.at(-1).end,savings.end);
 assert.equal(destinations[0].end,destinations[1].start);
 assert.ok(Math.abs(destinations.reduce((sum,row)=>sum+row.share,0)-savings.share)<1e-12);
 for(const net of [0,-100])assert.equal(spendingMix([],{net,destinations:[{destination_id:'m1',net:600}]}).slices.length,0);
});

test('zero savings relocations and net withdrawals create no pie wedge',()=>{
 const {spendingMix}=require('../web/breakdown.js');
 const categories=[{id:'rent',bucket:'needs',total:600}];
 for(const net of [0,-300]){
  const chart=spendingMix(categories,{net,added:1000});
  assert.equal(chart.total,600);assert.equal(chart.netTotal,600);
  assert.equal(chart.groups.find(g=>g.id==='savings').total,net);
  assert.equal(chart.groups.find(g=>g.id==='savings').share,0);
  assert.equal(chart.slices.some(s=>s.id==='net-savings'),false);
 }
});

test('entering and exiting savings arcs collapse at the adjoining boundary in either ring',()=>{
 const {collapsedArc,ringPath}=require('../web/breakdown.js');
 for(const inner of [65,109]){
  const withSavings=[{key:'needs',start:0,end:.3,inner},{key:'savings',start:.3,end:.7,inner},{key:'other',start:.7,end:1,inner}];
  const without=[{key:'needs',start:0,end:.8,inner},{key:'other',start:.8,end:1,inner}];
  assert.deepEqual(collapsedArc('savings',withSavings,without),{start:.8,end:.8});
  assert.deepEqual(collapsedArc('savings',withSavings.slice(0,2),without.slice(0,1)),{start:1,end:1});
  for(const [start,end] of [[0,0],[0,1],[.4,.6]]){
   const path=ringPath(start,end,inner,148);
   assert.ok(path.endsWith(' Z'));assert.ok(!/NaN|Infinity/.test(path));
   assert.equal((path.match(/ A/g)||[]).length,4);
  }
 }
});
