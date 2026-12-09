const assert=require('node:assert/strict');
const {test}=require('node:test');
const {toggle}=require('../web/table-selection.js');
const rows=['a','b','c','d','e'];
test('ordinary clicks toggle just one row',()=>{
  assert.deepEqual([...toggle(rows,new Set(['a']),'c','a',false)],['a','c']);
  assert.deepEqual([...toggle(rows,new Set(['a','c']),'c','a',false)],['a']);
});
test('shift clicks select the inclusive range in either direction',()=>{
  assert.deepEqual([...toggle(rows,new Set(['a']),'d','a',true)],['a','b','c','d']);
  assert.deepEqual([...toggle(rows,new Set(['e']),'b','e',true)].sort(),['b','c','d','e']);
});
test('shift clicking a selected endpoint deselects the range, preserving others',()=>{
  assert.deepEqual([...toggle(rows,new Set(rows),'d','b',true)],['a','e']);
});
test('missing anchors start a new selection and hidden rows stay untouched',()=>{
  assert.deepEqual([...toggle(rows,new Set(['outside']),'c','outside',true)],['outside','c']);
  assert.deepEqual([...toggle(['a','c','e'],new Set(['hidden']),'e','a',true)],['hidden','a','c','e']);
});
test('range changes preserve the original selection set',()=>{
  const original=new Set(['a']);toggle(rows,original,'e','a',true);
  assert.deepEqual([...original],['a']);
});
const table=require('../web/table-selection.js');
const tx=(id,date,amount,extra={})=>({id,date,amount,type:'income',merchant:'Monthly Interest Paid',income_source:'interest',...extra});
test('date and signed amount sorting apply before pagination with deterministic ties',()=>{
 const rows=[tx('b','2026-02-01',500),tx('a','2026-01-01',-1000),tx('c','2026-03-01',100)];
 assert.deepEqual(table.sort(rows,'date-desc').map(t=>t.id),['c','b','a']);
 assert.deepEqual(table.sort(rows,'date-asc').map(t=>t.id),['a','b','c']);
 assert.deepEqual(table.sort(rows,'amount-desc').map(t=>t.id),['b','c','a']);
 assert.deepEqual(table.sort(rows,'amount-asc').map(t=>t.id),['a','c','b']);
 assert.deepEqual(table.sort(rows,'magnitude-desc').map(t=>t.id),['a','b','c']);
 assert.deepEqual(rows.map(t=>t.id),['b','a','c']);
});
test('a recurring payee stays whole across transaction pagination boundaries',()=>{
 const rows=Array.from({length:70},(_,i)=>tx('interest-'+i,'2026-01-01',100+i));
 const result=table.page(rows,{groupMode:'merchant'});
 assert.equal(result.total,1);assert.equal(result.groups[0].rows.length,70);assert.equal(result.rows.length,70);
 assert.equal(result.groups[0].amount,rows.reduce((sum,t)=>sum+t.amount,0));
});
test('category grouping distinguishes income sources and counts split purchases once',()=>{
 const rows=[tx('i','2026-01-01',100),tx('r','2026-01-01',-200,{type:'expense',category_id:'housing',category_name:'Housing'}),
 tx('s','2026-01-02',-300,{type:'expense',allocations:[{category_id:'groceries',name:'Groceries'},{category_id:'shopping',name:'Shopping'}]})];
 const groups=table.group(rows,'category','date-desc',{interest:'Bank interest'});
 assert.equal(groups.find(g=>g.id==='income:interest').name,'Bank interest');
 assert.equal(groups.find(g=>g.id==='split').amount,-300);
 assert.equal(groups.reduce((sum,g)=>sum+g.amount,0),-400);
 assert.equal(groups.flatMap(g=>g.rows).length,3);
});
test('grouped pages hold complete groups, ordered by total or most recent date',()=>{
 const rows=Array.from({length:25},(_,i)=>tx('tx-'+i,'2026-01-'+String(i+1).padStart(2,'0'),i,{merchant:'Payee '+i}));
 const first=table.page(rows,{groupMode:'merchant',sortMode:'amount-desc'}),second=table.page(rows,{groupMode:'merchant',sortMode:'amount-desc',page:1});
 assert.equal(first.groups.length,20);assert.equal(second.groups.length,5);assert.equal(first.groups[0].amount,24);assert.equal(second.groups[0].amount,4);
 assert.equal(table.page(rows,{groupMode:'merchant',sortMode:'date-asc'}).groups[0].firstDate,'2026-01-01');
 assert.equal(table.page(rows,{groupMode:'merchant',page:999}).page,1);
});
test('merchant grouping combines formatting variants and honors currently filtered input',()=>{
 const rows=[tx('a','2026-01-01',100,{merchant:'MONTHLY INTEREST PAID'}),tx('b','2026-02-01',200,{merchant:'Monthly  Interest Paid'})];
 assert.equal(table.group(rows,'merchant')[0].amount,300);
 assert.equal(table.group(rows.slice(1),'merchant')[0].rows.length,1);
});
