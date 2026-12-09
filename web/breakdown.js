'use strict';
const FinancialBreakdown=(()=>{
  function group(entries,key,label){
    const groups=new Map();
    for(const entry of entries){
      const id=key(entry),row=groups.get(id)||{id,name:label(entry),amount:0,ids:new Set()};
      row.amount+=entry.amount;row.ids.add(entry.tx.id);groups.set(id,row);
    }
    return [...groups.values()].map(({ids,...row})=>({...row,count:ids.size})).filter(row=>row.amount!==0)
      .sort((a,b)=>b.amount-a.amount||a.name.localeCompare(b.name));
  }
  function build(transactions,summary,kind){
    const rows=transactions.filter(tx=>tx.date.startsWith(summary.month)&&!['pending','excluded'].includes(tx.duplicate_state));
    const savings=new Map();
    for(const part of summary.savings_activity||[])savings.set(part.transaction_id,[...(savings.get(part.transaction_id)||[]),part]);
    const entries=rows.flatMap(tx=>{
      if(kind==='income')return tx.type==='income'?[{tx,amount:tx.amount,id:tx.income_source,name:tx.income_source}]:[];
      if(kind==='savings')return (savings.get(tx.id)||[]).map(part=>({tx,amount:part.amount,id:part.destination_id||tx.account_id,name:part.destination_name||tx.account_name}));
      return (tx.spending_parts||[]).filter(part=>kind==='spending'||part.bucket===kind)
        .map(part=>({tx,amount:part.amount,id:part.category_id||'uncategorized',name:part.name}));
    });
    const purchases=group(entries,e=>e.tx.id,e=>e.tx.merchant).map(row=>({...row,tx:rows.find(tx=>tx.id===row.id)}));
    return {total:entries.reduce((sum,e)=>sum+e.amount,0),count:new Set(entries.map(e=>e.tx.id)).size,
      categories:group(entries,e=>e.id,e=>e.name),
      merchants:group(entries,e=>e.tx.merchant.toLowerCase().replace(/\s+/g,' ').trim(),e=>e.tx.merchant),
      accounts:group(entries,e=>kind==='savings'?e.id:e.tx.account_id,e=>kind==='savings'?e.name:e.tx.account_name),purchases};
  }
  function pieSlices(categories){
    const positive=categories.filter(row=>row.total>0),total=positive.reduce((sum,row)=>sum+row.total,0);
    let position=0;
    return {total,credits:categories.reduce((sum,row)=>sum+Math.min(0,row.total),0),
      slices:positive.map(row=>{const start=position;position+=row.total/total;return {...row,start,end:position,share:row.total/total};})};
  }
  function spendingMix(categories,savings=null){
    const groups=['needs','wants','uncategorized'].map(id=>{
      const rows=categories.filter(row=>(['needs','wants'].includes(row.bucket)?row.bucket:'uncategorized')===id)
        .slice().sort((a,b)=>b.total-a.total||a.name.localeCompare(b.name));
      return {id,name:id==='needs'?'Needs':id==='wants'?'Wants':'Uncategorized',categories:rows,
        total:rows.reduce((sum,row)=>sum+row.total,0),positive:rows.reduce((sum,row)=>sum+Math.max(0,row.total),0)};
    });
    if(savings)groups.splice(2,0,{id:'savings',name:'Savings',total:savings.net,positive:Math.max(0,savings.net),
      categories:savings.net>0?[{id:'net-savings',name:'Net saved',bucket:'savings',total:savings.net}]:[]});
    const chart=pieSlices(groups.flatMap(group=>group.categories));
    let position=0;
    for(const group of groups){
      group.start=position;group.share=chart.total?group.positive/chart.total:0;
      position+=group.share;group.end=position;
    }
    const destinations=(savings?.destinations||[]).filter(row=>row.net>0);
    const destinationTotal=destinations.reduce((sum,row)=>sum+row.net,0);
    // The outer savings segment shows the destination MIX, scaled within the
    // net-savings parent. Retain actual destination changes separately: positive
    // destinations can also be funded by withdrawals from existing savings.
    if(destinationTotal){
      chart.slices=chart.slices.flatMap(slice=>{
        if(slice.id!=='net-savings')return [slice];
        let start=slice.start;
        return destinations.map((row,index)=>{
          const destinationShare=row.net/destinationTotal;
          const end=index===destinations.length-1?slice.end:start+slice.share*destinationShare;
          const result={id:'savings:'+row.destination_id,name:row.destination_name,bucket:'savings',
            destination_id:row.destination_id,destination_owner:row.destination_owner,
            total:row.net,destinationShare,start,end,share:end-start};
          start=end;return result;
        });
      });
    }
    // Net withdrawals stay in the savings details; they cannot form a pie slice.
    // A savings slice represents net added, never gross transfers or the sum of
    // positive account balances, which would double-count relocated savings.
    return {...chart,netTotal:chart.total+chart.credits,groups};
  }
  function ringPath(start,end,inner,outer){
    const point=(fraction,radius)=>{const angle=fraction*Math.PI*2-Math.PI/2;return [160+radius*Math.cos(angle),160+radius*Math.sin(angle)];};
    const mid=(start+end)/2,a=point(start,outer),b=point(mid,outer),c=point(end,outer),d=point(end,inner),e=point(mid,inner),f=point(start,inner);
    return `M${a} A${outer} ${outer} 0 0 1 ${b} A${outer} ${outer} 0 0 1 ${c} L${d} A${inner} ${inner} 0 0 0 ${e} A${inner} ${inner} 0 0 0 ${f} Z`;
  }
  // Collapse an entering/exiting slice at the adjoining boundary in the other
  // chart, so all wedges stay joined throughout the transition.
  function collapsedArc(key,ordered,other){
    const index=ordered.findIndex(arc=>arc.key===key),ring=ordered[index].inner;
    for(const next of ordered.slice(index+1)){
      const match=other.find(arc=>arc.key===next.key&&arc.inner===ring);
      if(match)return {start:match.start,end:match.start};
    }
    return {start:1,end:1};
  }
  return {build,pieSlices,spendingMix,ringPath,collapsedArc};
})();
if(typeof module!=='undefined')module.exports=FinancialBreakdown;
