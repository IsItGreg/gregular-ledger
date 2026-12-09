const assert=require('node:assert/strict');
const {test}=require('node:test');
const matcher=require('../web/reimbursement-matcher.js');
test('decimal allocations use exact cents and reject unsupported amounts',()=>{
  assert.equal(matcher.cents('0.29'),29);
  assert.equal(matcher.cents('50.5'),5050);
  for(const value of ['-1','0.001','NaN','1e3','', 'Infinity'])assert.equal(matcher.cents(value),null);
});
test('combined expenses and previous allocations reconcile to the payment',()=>{
  const receipt={used:2000,available:10000};
  const candidates=[{id:'a',remaining:5000},{id:'b',remaining:5000}];
  assert.deepEqual(matcher.totals(receipt,{a:'50',b:'50'},candidates),{selected:10000,allocated:12000,remaining:0,invalid:false,canSave:true});
  assert.equal(matcher.totals(receipt,{a:'20'},candidates).remaining,8000);
});
test('invalid, empty, stale, or excessive allocations cannot save',()=>{
  const receipt={used:0,available:5000},candidates=[{id:'a',remaining:7000}];
  for(const selection of [{},{a:'60'},{a:'71'},{a:'0'},{missing:'10'},{a:'abc'}])assert.equal(matcher.totals(receipt,selection,candidates).canSave,false);
});

test('a partial reimbursement requires explicit approval and keeps the remainder',()=>{
  const receipt={used:0,available:1965},candidates=[{id:'amazon',remaining:1950}];
  const summary=matcher.totals(receipt,{amazon:'19.50'},candidates);
  assert.equal(summary.remaining,15);
  assert.equal(matcher.canConfirm(summary),false);
  assert.equal(matcher.canConfirm(summary,true),true);
  assert.equal(matcher.canConfirm(summary,'true'),false);
  const exact=matcher.totals({used:0,available:1950},{amazon:'19.50'},candidates);
  assert.equal(matcher.canConfirm(exact),true);
  for(const selection of [{},{amazon:'19.65'},{missing:'19.50'},{amazon:'20'}]){
    assert.equal(matcher.canConfirm(matcher.totals(receipt,selection,candidates),true),false);
  }
});

test('remainder suggestions add expenses while preserving fixed IDs and exact entered amounts',()=>{
  const fixed={a:'12.5',b:'30.00'};
  const combined=matcher.withSuggestion(fixed,{allocations:[{transaction_id:'c',amount:1596},{transaction_id:'d',amount:44}]});
  assert.deepEqual(combined,{a:'12.5',b:'30.00',c:'15.96',d:'0.44'});
  assert.deepEqual(fixed,{a:'12.5',b:'30.00'});
  assert.throws(()=>matcher.withSuggestion(fixed,{allocations:[{transaction_id:'a',amount:500}]}),/overlaps/);
  assert.throws(()=>matcher.withSuggestion(fixed,{allocations:[{transaction_id:'x',amount:500},{transaction_id:'x',amount:600}]}),/overlaps/);
});
test('remainder request keys change with selection or amounts, but ignore order and decimal formatting',()=>{
  const first=matcher.selectionKey({a:'12.5',b:'30.00'});
  assert.equal(first,matcher.selectionKey({b:'30',a:'12.50'}));
  assert.notEqual(first,matcher.selectionKey({a:'12.51',b:'30'}));
  assert.notEqual(first,matcher.selectionKey({a:'12.5'}));
  assert.notEqual(first,matcher.selectionKey({a:'invalid',b:'30'}));
});

test('finishing saved progress works without new selections and requires approval for a difference',()=>{
  const receipt={used:1950,available:15},summary=matcher.totals(receipt,{},[]);
  assert.equal(summary.canSave,false);
  assert.equal(matcher.canFinish(summary,receipt),false);
  assert.equal(matcher.canFinish(summary,receipt,true),true);
  const full={used:1965,available:0};
  assert.equal(matcher.canFinish(matcher.totals(full,{},[]),full),true);
  const fresh={used:0,available:1965};
  assert.equal(matcher.canFinish(matcher.totals(fresh,{},[]),fresh,true),false);
  assert.equal(matcher.canFinish(matcher.totals(receipt,{missing:'1'},[]),receipt,true),false);
});
