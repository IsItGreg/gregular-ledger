'use strict';

const TransactionFlows = (() => {
  const labels = {expense:'Purchases & expenses',income:'Income',transfer:'Transfers & card payments',
    savings_contribution:'Savings contributions',savings_withdrawal:'Savings withdrawals',refund:'Refunds',reimbursement:'Reimbursements'};
  const defaults = {in:['income','refund','reimbursement','transfer','savings_withdrawal'],
    out:['expense','transfer','savings_contribution']};
  const key = tx => tx.amount===0?'zero':`${tx.amount>0?'in':'out'}:${tx.type}`;
  function groups(transactions) {
    const observed=new Set(transactions.map(key));
    const result=Object.entries(defaults).map(([direction,types])=>({id:direction,label:direction==='in'?'Inflows':'Outflows',
      options:[...types.map(type=>`${direction}:${type}`),...Array.from(observed).filter(id=>id.startsWith(direction+':')&&!types.includes(id.split(':')[1])).sort()]
        .map(id=>({id,label:(labels[id.split(':')[1]]||'Other transactions')+(id.endsWith(':transfer')?(direction==='in'?' in':' out'):'')}))}));
    if(observed.has('zero'))result.push({id:'zero',label:'No movement',options:[{id:'zero',label:'Zero-amount entries'}]});
    return result;
  }
  const keys = groups => groups.flatMap(group=>group.options.map(option=>option.id));
  const matches = (tx,selection) => selection===null||selection.includes(key(tx));
  function checkState(selection,ids) {
    const count=selection===null?ids.length:ids.filter(id=>selection.includes(id)).length;
    return count===ids.length?'all':count?'mixed':'none';
  }
  function toggle(selection,ids,checked,allIds) {
    const next=new Set(selection===null?allIds:selection);
    ids.forEach(id=>checked?next.add(id):next.delete(id));
    return allIds.every(id=>next.has(id))?null:[...next].filter(id=>allIds.includes(id));
  }
  function fromType(type,groups) {
    if(!type)return null;
    const types=type==='spending'?['expense','refund']:[type];
    return keys(groups).filter(id=>types.includes(id.split(':')[1]));
  }
  function summary(selection,groups) {
    if(checkState(selection,keys(groups))==='all')return 'All flows';
    if(!selection.length)return 'No flows selected';
    const full=groups.filter(group=>checkState(selection,group.options.map(option=>option.id))==='all');
    if(full.length===1&&full[0].options.length===selection.length)return full[0].label;
    if(selection.length===1)return groups.flatMap(group=>group.options).find(option=>option.id===selection[0])?.label||'1 type selected';
    return `${selection.length} types selected`;
  }
  function transfer(tx,transactions) {
    if(!['transfer','savings_contribution','savings_withdrawal'].includes(tx.type))return null;
    const direction=tx.amount>0?'in':tx.amount<0?'out':null;
    const label=direction?'Transfer '+direction:'Transfer';
    const link=(tx.links||[]).find(link=>link.kind==='transfer');
    const other=link&&transactions.find(row=>row.id===(link.from_id===tx.id?link.to_id:link.from_id));
    if(!other){
      const destination=(tx.savings_parts||[]).find(part=>part.external);
      return {direction,label:tx.type==='savings_contribution'?'Savings contribution':tx.type==='savings_withdrawal'?'Savings withdrawal':label,
        matched:false,from:direction==='out'?tx:null,to:direction==='in'?tx:null,
        externalName:destination?.destination_name,
        savingsChange:tx.savings_parts?.length?tx.savings_parts.reduce((sum,part)=>sum+part.amount,0):null};
    }
    const from=link.from_id===tx.id?tx:other,to=link.to_id===tx.id?tx:other;
    const saving=row=>['savings','investment'].includes(row.account_kind);
    const savingsChange=saving(from)===saving(to)?0:saving(to)?Math.abs(tx.amount):-Math.abs(tx.amount);
    return {direction,label,matched:true,from,to,savingsChange};
  }
  function accountLabel(tx) {
    const suffix=tx.account_name?.match(/ · (\d{4})$/);
    if(suffix&&['checking','savings'].includes(tx.account_kind))return `${tx.account_kind==='checking'?'Checking':'Savings'} · ${suffix[1]}`;
    return tx.account_name;
  }
  // Accept older single-source history entries as well as checkbox selections.
  const incomeSelection=value=>Array.isArray(value)?[...new Set(value.filter(id=>typeof id==='string'))]:typeof value==='string'&&value?[value]:null;
  function matchesIncomeSource(tx,value){
    const selection=incomeSelection(value);
    return selection===null||(tx.type==='income'&&selection.includes(tx.income_source));
  }
  function reimbursementStatus(tx){
    if(tx.type!=='expense'||tx.amount>=0)return 'none';
    const receipts=(tx.links||[]).filter(link=>link.to_id===tx.id);
    const amount=kind=>receipts.filter(link=>link.kind===kind).reduce((sum,link)=>sum+link.amount,0);
    const reimbursed=amount('reimbursement');
    if(reimbursed<=0)return 'none';
    // A refund can cover the rest of a reimbursed purchase, leaving no cost.
    return reimbursed+amount('refund')>=Math.abs(tx.amount)?'full':'partial';
  }
  function matchesReimbursement(tx,filter){
    const status=reimbursementStatus(tx);
    if(filter==='hide-full')return status!=='full';
    if(filter==='hide-any')return status==='none';
    if(filter==='only')return status!=='none';
    return true;
  }
  return {key,groups,keys,matches,checkState,toggle,fromType,summary,transfer,accountLabel,incomeSelection,matchesIncomeSource,reimbursementStatus,matchesReimbursement};
})();

if(typeof module!=='undefined')module.exports=TransactionFlows;
