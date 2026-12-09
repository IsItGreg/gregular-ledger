'use strict';
const ReimbursementMatcher=(()=>{
  function cents(value){
    const text=String(value).trim();
    if(!/^\d+(?:\.\d{0,2})?$/.test(text))return null;
    const [whole,part='']=text.split('.'),amount=Number(whole)*100+Number(part.padEnd(2,'0'));
    return Number.isSafeInteger(amount)&&amount<=1e13?amount:null;
  }
  function totals(receipt,allocations,candidates){
    let selected=0,invalid=false;
    const byId=new Map(candidates.map(row=>[row.id,row]));
    for(const [id,value] of Object.entries(allocations)){
      const amount=cents(value),row=byId.get(id);
      if(!row||amount===null||amount<=0||amount>row.remaining){invalid=true;continue;}
      selected+=amount;
    }
    const remaining=receipt.available-selected;
    return {selected,allocated:receipt.used+selected,remaining,invalid,canSave:Object.keys(allocations).length>0&&Object.keys(allocations).length<=100&&!invalid&&remaining>=0};
  }
  function canConfirm(summary,approveRemainder=false){
    return Boolean(summary?.canSave&&(summary.remaining===0||approveRemainder===true));
  }
  function canFinish(summary,receipt,approveRemainder=false){
    return Boolean(summary&&receipt&&!summary.invalid&&summary.remaining>=0&&
      (summary.canSave||(summary.selected===0&&receipt.used>0))&&
      (summary.remaining===0||approveRemainder===true));
  }
  function selectionKey(allocations){
    return JSON.stringify(Object.entries(allocations).sort(([a],[b])=>a.localeCompare(b)).map(([id,value])=>[id,cents(value)]));
  }
  function withSuggestion(allocations,suggestion){
    const combined={...allocations};
    for(const row of suggestion.allocations){
      if(Object.hasOwn(combined,row.transaction_id))throw new Error('This suggestion overlaps your selected expenses. Find the rest again.');
      if(!Number.isSafeInteger(row.amount)||row.amount<=0)throw new Error('Invalid suggested amount.');
      combined[row.transaction_id]=(row.amount/100).toFixed(2);
    }
    return combined;
  }
  return {cents,totals,canConfirm,canFinish,selectionKey,withSuggestion};
})();
if(typeof module!=='undefined')module.exports=ReimbursementMatcher;
