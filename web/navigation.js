'use strict';

const BalanceNavigation = (() => {
  const pages=['overview','breakdown','patterns','transactions','imports','groups','review','rules','settings'];
  const strings=['page','owner','month','patternEnd','dateFrom','dateTo','search','cardholder','account',
    'sortMode','groupMode','breakdownKind','incomeSource','incomeFrequency','reimbursementFilter','savingsDestination','bucket','category','tag','group','reviewTab','reviewYear'];
  const booleans=['demo','allTime','showExcluded','reviewAllTime','patternIncludeSavings'];
  const numbers=['patternMonths','tablePage'];
  // Only view preferences belong in browser history, never ledger records or edit/import drafts.
  function snapshot(view){
    const result={};
    for(const key of strings)if(typeof view[key]==='string')result[key]=view[key];
    for(const key of booleans)if(typeof view[key]==='boolean')result[key]=view[key];
    for(const key of numbers)if(Number.isSafeInteger(view[key])&&view[key]>=0)result[key]=view[key];
    if(view.incomeSource===null)result.incomeSource=null;
    else if(Array.isArray(view.incomeSource))result.incomeSource=view.incomeSource.filter(value=>typeof value==='string');
    if(view.flowTypes===null)result.flowTypes=null;
    else if(Array.isArray(view.flowTypes))result.flowTypes=view.flowTypes.filter(value=>typeof value==='string');
    if(!pages.includes(result.page))result.page='overview';
    return result;
  }
  function create(history,readView,readScroll){
    let index=0;
    function decode(entry){
      if(entry?.balanceNavigation!==1||!Number.isSafeInteger(entry.index)||entry.index<0||!entry.view)return null;
      return {view:snapshot(entry.view),scroll:Math.max(0,Number(entry.scroll)||0)};
    }
    function accept(entry){const saved=decode(entry);index=saved?entry.index:0;return saved;}
    function write(push=false,scroll=readScroll()){
      if(push)index++;
      const view=snapshot(readView()),entry={balanceNavigation:1,index,view,scroll};
      // URLs identify the page only; private searches and account filters stay in history.state.
      history[push?'pushState':'replaceState'](entry,'','#'+view.page);
    }
    return {accept,remember:()=>write(),push:()=>write(true,0),canGoBack:()=>index>0,pages};
  }
  return {create,snapshot,pages};
})();
if(typeof module!=='undefined')module.exports=BalanceNavigation;
