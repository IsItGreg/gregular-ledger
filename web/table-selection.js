(function(root){
  'use strict';
  // Use the displayed order, so ranges never include hidden or off-page rows.
  function toggle(rows,selected,id,anchor,shift){
    const next=new Set(selected),end=rows.indexOf(id),start=rows.indexOf(anchor);
    if(end<0)return next;
    const checked=!next.has(id);
    const range=shift&&start>=0?rows.slice(Math.min(start,end),Math.max(start,end)+1):[id];
    range.forEach(key=>checked?next.add(key):next.delete(key));
    return next;
  }
  const sortModes=['date-desc','date-asc','amount-desc','amount-asc','magnitude-desc'];
  const groupModes=['none','category','merchant'];
  function sort(rows,mode='date-desc'){
    const compare=(a,b)=>{
      const value=mode==='amount-desc'?b.amount-a.amount:mode==='amount-asc'?a.amount-b.amount:
        mode==='magnitude-desc'?Math.abs(b.amount)-Math.abs(a.amount):mode==='date-asc'?a.date.localeCompare(b.date):b.date.localeCompare(a.date);
      return value||b.date.localeCompare(a.date)||a.id.localeCompare(b.id);
    };
    return [...rows].sort(compare);
  }
  function group(rows,mode,sortMode='date-desc',incomeSources={}){
    const groups=new Map();
    for(const tx of sort(rows,sortMode)){
      let id,name;
      if(mode==='merchant'){
        name=tx.merchant.trim()||'Unknown payee';id='merchant:'+name.toLowerCase().replace(/\s+/g,' ');
      }else if(tx.type==='income'){
        id='income:'+tx.income_source;name=incomeSources[tx.income_source]||'Income';
      }else if(['expense','refund'].includes(tx.type)){
        const categories=[...new Set((tx.allocations||[]).map(a=>a.category_id))];
        if(categories.length>1){id='split';name='Split purchases';}
        else{id='category:'+(categories[0]||tx.category_id||'uncategorized');name=categories.length?(tx.allocations[0].name||tx.category_name):tx.category_name;name=name||'Uncategorized';}
      }else{
        id='type:'+tx.type;name=({transfer:'Transfers & card payments',reimbursement:'Reimbursements',savings_contribution:'Savings contributions',savings_withdrawal:'Savings withdrawals'})[tx.type]||'Other activity';
      }
      const item=groups.get(id)||{id,name,rows:[],amount:0,date:tx.date,firstDate:tx.date,lastDate:tx.date};
      item.rows.push(tx);item.amount+=tx.amount;item.firstDate=item.firstDate<tx.date?item.firstDate:tx.date;item.lastDate=item.lastDate>tx.date?item.lastDate:tx.date;
      item.date=sortMode==='date-asc'?item.firstDate:item.lastDate;groups.set(id,item);
    }
    return sort([...groups.values()],sortMode);
  }
  function page(rows,{sortMode='date-desc',groupMode='none',page=0,incomeSources={}}={}){
    const grouped=groupMode!=='none',units=grouped?group(rows,groupMode,sortMode,incomeSources):sort(rows,sortMode),size=grouped?20:50;
    const index=Math.min(Math.max(0,page),Math.max(0,Math.ceil(units.length/size)-1)),items=units.slice(index*size,index*size+size);
    return {page:index,size,total:units.length,groups:grouped?items:null,rows:grouped?items.flatMap(item=>item.rows):items};
  }
  const api={toggle,sort,group,page,sortModes,groupModes};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.TableSelection=api;
})(typeof globalThis!=='undefined'?globalThis:this);
