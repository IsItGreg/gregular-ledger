'use strict';

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dollars = (n, decimals = true) => new Intl.NumberFormat('en-US', {style:'currency',currency:'USD',minimumFractionDigits:decimals?2:0,maximumFractionDigits:decimals?2:0}).format((n || 0)/100);
const number = n => new Intl.NumberFormat('en-US').format(n);
const dateLabel = (value, options = {month:'short',day:'numeric'}) => new Date(value+'T12:00:00').toLocaleDateString('en-US', options);
const thisMonth = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`; };
const lastCompletedMonth = () => {const d=new Date();d.setDate(1);d.setMonth(d.getMonth()-1);return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`;};
const monthLabel = value => dateLabel(value+'-01', {month:'long',year:'numeric'});
const COLORS = {needs:'var(--needs)',savings:'#8d83b1',wants:'#d3b17b',uncategorized:'#b3bbb1',available:'#e7eddf'};
const PROVIDERS = {apple:'Apple Card',capitalone:'Capital One credit card',capitalone_bank:'Capital One checking / savings',amex:'American Express',chase:'Chase credit card',generic:'Other / bank CSV'};
const TYPE_NAMES = {expense:'Expense / purchase',income:'Income',transfer:'Transfer / card payment',savings_contribution:'Savings contribution',savings_withdrawal:'Savings withdrawal',refund:'Refund',reimbursement:'Reimbursement'};
const PATHS = {
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  chart:'M4 3v17h17M8 15v-4m5 4V6m5 9v-7',
  arrows:'M4 7h16m-4-4 4 4-4 4M20 17H4m4-4-4 4 4 4',
  upload:'M12 16V3m-5 5 5-5 5 5M4 15v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5',
  folder:'M3 7V5a1 1 0 0 1 1-1h6l2 3h8a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z',
  check:'m5 12 4 4L19 6',
  review:'M9 3h6l1 3h4v15H4V6h4z M8 12l2 2 5-5M8 18h8',
  rules:'M4 6h5m4 0h7M4 12h10m4 0h2M4 18h3m4 0h9M9 3v6M14 9v6M7 15v6',
  settings:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M9 3l-1 3-3 1-2 3 2 2-1 3 2 3 3-1 2 3h3l1-3 3-1 2-3-2-2 1-3-2-3-3 1-2-3z',
  left:'m14 5-7 7 7 7',right:'m10 5 7 7-7 7',down:'m6 9 6 6 6-6',plus:'M12 4v16M4 12h16',
  search:'M10.5 3a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15m5.5 13 5 5',
  close:'m6 6 12 12M6 18 18 6',download:'M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4',
  leaf:'M20 3C8 1 1 8 5 15s14 5 15-12ZM4 21l12-12',
  income:'M12 3v14m-5-5 5 5 5-5M4 19v2h16v-2',
  expense:'M12 17V3m-5 5 5-5 5 5M4 17v4h16v-4',
  wallet:'M4 6h15v3H4a2 2 0 0 1 0-4l13-2v3M3 8v12h18V9H3m13 4h5v4h-5z',
  shield:'m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6z m-4 9 3 3 5-5',
  info:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20m0-12v7m0-11v1',
  pie:'M11 3a9 9 0 1 0 10 10H11zm3-1v8h8a9 9 0 0 0-8-8',
  calendar:'M4 5h16v16H4z M4 10h16M8 2v6m8-6v6',
  file:'M5 2h9l5 5v15H5z M14 2v6h5M8 12h8M8 16h8',
  bag:'M4 7h16l1 14H3z M8 8V6a4 4 0 0 1 8 0v2',
  home:'m2 11 10-9 10 9M5 10v11h14V10M9 21v-8h6v8',
  coffee:'M4 8h12v8a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zm12 1h2a3 3 0 0 1 0 6h-2M7 2v3m5-3v3',
  plane:'m3 13 7-2 4-8h3l-2 8 6 3v2l-7-1-4 6H8l2-7-7 1z',
  heart:'M20 5c-3-3-6-1-8 1-2-2-5-4-8-1-4 5 4 11 8 15 4-4 12-10 8-15z',
  spark:'m12 2 2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5z',
  menu:'M4 6h16M4 12h16M4 18h16',link:'m9 15 6-6M8 17l-2 2a4 4 0 0 1-6-6l5-5a4 4 0 0 1 6 0m2-1 2-2a4 4 0 0 1 6 6l-5 5a4 4 0 0 1-6 0',
};
const icon = (name, size = 18) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${PATHS[name] || PATHS.wallet}"/></svg>`;
const option = (value, label, selected) => `<option value="${esc(value)}" ${String(selected)===String(value)?'selected':''}>${esc(label)}</option>`;
const catOptions = (selected, empty = 'Choose a category') => option('', empty, selected) + ['needs','wants'].map(bucket=>`<optgroup label="${bucket==='needs'?'Needs':'Wants'}">${state.data.categories.filter(c=>c.bucket===bucket).map(c=>option(c.id,c.name,selected)).join('')}</optgroup>`).join('');
// Shared category picker retains native form values and validation underneath.
let activeCategoryPicker=null,categoryPickerSequence=0;
function categoryChoiceLabel(category,empty='Choose category…'){return category?`<span>${esc(category.name)}</span><span class="pill ${category.bucket}">${category.bucket==='needs'?'Needs':'Wants'}</span>`:`<span class="muted">${esc(empty)}</span>`;}
function reviewCategoryPicker(tx){
  const category=state.data.categories.find(c=>c.id===tx.category_id),id='review-category-'+tx.id;
  return `<div class="category-picker"><span class="category-picker-label" id="${id}-label">Spending category</span><input type="hidden" data-category-value id="${id}" value="${esc(tx.category_id||'')}"><button type="button" class="category-picker-trigger" data-action="choose-category" aria-label="Category for ${esc(tx.merchant)}" aria-haspopup="dialog" aria-expanded="false" aria-controls="${id}-panel"><span class="category-choice">${categoryChoiceLabel(category)}</span>${icon('down',14)}</button></div>`;
}
function syncCategoryPicker(control){
  const picker=control.closest('.category-picker');if(!picker)return;
  const category=state.data.categories.find(c=>c.id===control.value),empty=control.options?.[0]?.textContent||'Choose category…';
  $('.category-choice',picker).innerHTML=categoryChoiceLabel(category,empty);
  $('.category-picker-trigger',picker).removeAttribute('aria-invalid');
  $('.category-picker-error',picker)?.classList.add('hidden');
}
function bindCategoryPickers(root=document){
  for(const select of $$('select',root)){
    if(select.closest('.category-picker')||!$('optgroup[label="Needs"]',select)||!$('optgroup[label="Wants"]',select))continue;
    const id=select.id||(select.id='category-field-'+(++categoryPickerSequence));
    const label=select.getAttribute('aria-label')||[...select.labels].map(label=>label.textContent.trim()).join(' ')||'Spending category';
    const wrapper=document.createElement('div');wrapper.className='category-picker category-form-picker';
    select.replaceWith(wrapper);wrapper.append(select);
    select.dataset.categoryValue='';select.classList.add('category-native');select.tabIndex=-1;select.setAttribute('aria-hidden','true');
    wrapper.insertAdjacentHTML('beforeend',`<button type="button" id="${id}-trigger" class="category-picker-trigger" data-action="choose-category" aria-label="${esc(label)}" aria-haspopup="dialog" aria-expanded="false" aria-controls="${id}-panel" aria-describedby="${id}-error"><span class="category-choice"></span>${icon('down',14)}</button><span id="${id}-error" class="category-picker-error hidden" role="alert">Choose a category.</span>`);
    for(const label of [...select.labels])label.htmlFor=id+'-trigger';
    select.addEventListener('invalid',event=>{
      event.preventDefault();const trigger=$('.category-picker-trigger',wrapper);
      trigger.setAttribute('aria-invalid','true');$('.category-picker-error',wrapper).classList.remove('hidden');trigger.focus();
    });
    select.addEventListener('change',()=>syncCategoryPicker(select));
    syncCategoryPicker(select);
  }
}
function closeCategoryPicker(focus=false){
  if(!activeCategoryPicker)return;
  const trigger=$('.category-picker-trigger',activeCategoryPicker);
  const panel=$('.category-panel',activeCategoryPicker);if(panel?.matches(':popover-open'))panel.hidePopover();
  panel?.remove();trigger?.setAttribute('aria-expanded','false');
  activeCategoryPicker=null;if(focus)trigger?.focus({preventScroll:true});
}
function categoryResults(query=''){
  const picker=activeCategoryPicker;if(!picker)return;
  const control=$('[data-category-value]',picker),selected=control.value,term=query.trim().toLowerCase();
  const empty=control.tagName==='SELECT'&&!control.required?[...control.options].find(option=>option.value===''):null;
  const clear=empty&&(!term||empty.textContent.toLowerCase().includes(term))?`<div class="category-clear"><button type="button" class="category-option ${selected===''?'selected':''}" data-action="pick-category" data-category="" aria-pressed="${selected===''}"><span>${esc(empty.textContent)}</span>${selected===''?icon('check',14):''}</button></div>`:'';
  const matches=state.data.categories.filter(c=>`${c.name} ${c.bucket}`.toLowerCase().includes(term));
  $('.category-results',picker).innerHTML=clear+(matches.length?['needs','wants'].map(bucket=>{
    const categories=matches.filter(c=>c.bucket===bucket);if(!categories.length)return '';
    return `<section class="category-section ${bucket}"><h3>${bucket==='needs'?'Needs':'Wants'}</h3><p>${bucket==='needs'?'Essential expenses':'Flexible spending'}</p>${categories.map(c=>`<button type="button" class="category-option ${selected===c.id?'selected':''}" data-action="pick-category" data-category="${esc(c.id)}" aria-pressed="${selected===c.id}"><span>${esc(c.name)}</span>${selected===c.id?icon('check',14):''}</button>`).join('')}</section>`;
  }).join(''):clear?'':'<p class="category-no-results" role="status">No categories found. Try another name.</p>');
}
function openCategoryPicker(trigger){
  const picker=trigger.closest('.category-picker'),wasOpen=activeCategoryPicker===picker;closeCategoryPicker();if(wasOpen)return;
  activeCategoryPicker=picker;
  const id=$('[data-category-value]',picker).id;
  picker.insertAdjacentHTML('beforeend',`<div class="category-panel" popover="manual" id="${id}-panel" role="dialog" aria-label="Choose spending category"><div class="category-panel-search">${icon('search',15)}<input type="search" aria-label="Search categories" placeholder="Search categories…" autocomplete="off"><button type="button" class="icon-btn" data-action="close-category-picker" aria-label="Close category picker">${icon('close',14)}</button></div><div class="category-results"></div></div>`);
  categoryResults();trigger.setAttribute('aria-expanded','true');
  const panel=$('.category-panel',picker),rect=trigger.getBoundingClientRect();
  panel.showPopover();
  const below=window.innerHeight-rect.bottom-24,above=rect.top-24,openBelow=below>=260||below>=above;
  panel.style.maxHeight=Math.max(120,Math.min(440,openBelow?below:above))+'px';
  const width=panel.getBoundingClientRect().width,height=panel.getBoundingClientRect().height;
  panel.style.left=Math.max(16,Math.min(rect.left,window.innerWidth-width-16))+'px';
  panel.style.top=Math.max(16,Math.min(openBelow?rect.bottom+8:rect.top-height-8,window.innerHeight-height-16))+'px';
  $('input[type=search]',panel).focus({preventScroll:true});
}
window.addEventListener('resize',()=>closeCategoryPicker());
document.addEventListener('scroll',event=>{if(activeCategoryPicker&&!event.target.closest?.('.category-panel'))closeCategoryPicker();},true);
const groupName = id => state.data.groups.find(g=>g.id===id)?.name || '';
const TABLE_SORT_LABELS={'date-desc':'Date · newest first','date-asc':'Date · oldest first','amount-desc':'Amount · highest to lowest','amount-asc':'Amount · lowest to highest','magnitude-desc':'Largest amounts · either direction'};
const REIMBURSEMENT_FILTER_LABELS={all:'All reimbursement statuses','hide-full':'Hide fully reimbursed','hide-any':'Hide any reimbursed','only':'Reimbursed purchases only'};
function viewSettings(){
  const ledger=state.page==='transactions',active=state.showGroups||state.sortMode!=='date-desc'||(ledger&&(state.groupMode!=='none'||state.allTime||state.showExcluded));
  const checkbox=(key,label,checked)=>`<label class="view-settings-option"><input type="checkbox" data-change="${key}" ${checked?'checked':''}><span>${label}</span></label>`;
  return `<div class="view-settings"><button type="button" class="icon-btn view-settings-trigger ${active?'customized':''}" data-action="toggle-view-settings" aria-label="View settings" title="View settings" aria-expanded="${state.viewMenuOpen}" aria-controls="view-settings-panel">${icon('settings',17)}</button>${state.viewMenuOpen?`<div id="view-settings-panel" class="view-settings-panel" role="group" aria-label="Table view settings"><h3>View settings</h3><div class="view-settings-section"><span class="view-settings-heading">Display</span>${checkbox('show-groups','Show trip / project column',state.showGroups)}</div><div class="view-settings-section"><label class="view-settings-heading" for="table-sort-mode">Sort transactions</label><select id="table-sort-mode" class="filter-select" data-change="table-sort" aria-label="Sort transactions">${Object.entries(TABLE_SORT_LABELS).map(([key,label])=>option(key,label,state.sortMode)).join('')}</select>${ledger?`<label class="view-settings-heading" for="table-group-mode">Group transactions</label><select id="table-group-mode" class="filter-select" data-change="table-group" aria-label="Group transactions">${option('none','No grouping',state.groupMode)}${option('category','Category / income source',state.groupMode)}${option('merchant','Merchant / payee',state.groupMode)}</select><p class="view-settings-help">Groups include all matching entries. Expand a parent row to see them.</p>${state.groupMode!=='none'?'<div class="row"><button class="text-btn" data-action="expand-table-groups">Expand all on page</button><button class="text-btn" data-action="collapse-table-groups">Collapse all</button></div>':''}`:''}</div>${ledger?`<div class="view-settings-section"><span class="view-settings-heading">Transactions</span>${checkbox('all-time',state.dateFrom?'Selected date range':'All months',state.allTime)}${checkbox('show-excluded','Show excluded',state.showExcluded)}</div>`:''}<div class="view-settings-footer"><button type="button" class="btn small" data-action="close-view-settings">Done</button></div></div>`:''}</div>`;
}
function closeViewSettings(focus=false){
  state.viewMenuOpen=false;$('#view-settings-panel')?.remove();
  const trigger=$('[data-action="toggle-view-settings"]');trigger?.setAttribute('aria-expanded','false');
  if(focus)trigger?.focus();
}
function focusViewSetting(key){if(state.viewMenuOpen)$(`#view-settings-panel [data-change="${key}"]`)?.focus({preventScroll:true});}
const state = {page:'overview',breakdownKind:'needs',patterns:null,patternMonths:6,patternIncludeSavings:localStorage.getItem('balance-pattern-savings')==='1',patternEnd:lastCompletedMonth(),dateFrom:'',dateTo:'', owner:sessionStorage.getItem('balance-owner') || 'all', month:sessionStorage.getItem('balance-month') || thisMonth(), demo:localStorage.getItem('balance-demo')==='1', data:null, search:'',cardholder:'',account:'',flowTypes:null,flowMenuOpen:false,incomeSourceMenuOpen:false,viewMenuOpen:false,incomeSource:'',incomeFrequency:'',reimbursementFilter:'all',savingsDestination:'',bucket:'',category:'',tag:'',group:'',allTime:false,showExcluded:false,sortMode:TableSelection.sortModes.includes(localStorage.getItem('balance-table-sort'))?localStorage.getItem('balance-table-sort'):'date-desc',groupMode:TableSelection.groupModes.includes(localStorage.getItem('balance-table-grouping'))?localStorage.getItem('balance-table-grouping'):'none',expandedTableGroups:new Set(),showGroups:localStorage.getItem('balance-show-groups')==='1',tablePage:0,selected:new Set(),reviewAllTime:false,reviewYear:'',reviewTab:'attention',files:[],importAccount:'',importProvider:'auto',draft:null,importResult:null,previewPage:0,importBusy:false};
let toastTimer, refreshVersion=0,selectionAnchor=null;
const navigation=BalanceNavigation.create(window.history,()=>state,()=>window.scrollY);
const defaultNavigationView=BalanceNavigation.snapshot(state);
let navigationVersion=0,restoringNavigation=false,scrollHistoryTimer;
function rememberNavigation(){if(!restoringNavigation)navigation.remember();}
// Keep pagination outside the scrolling rows, including on short windows.
function sizeTablePanels(){
  const height=window.visualViewport?.height||window.innerHeight;
  $$('.table-panel').forEach(panel=>{
    const columns=$$('thead th',panel).filter(cell=>getComputedStyle(cell).display!=='none').length;
    $$('.table-group-main',panel).forEach(cell=>cell.colSpan=Math.max(1,columns-3));
    panel.style.maxHeight=Math.max(120,height-48)+'px';
  });
}
window.addEventListener('resize',sizeTablePanels);
window.visualViewport?.addEventListener('resize',sizeTablePanels);
function tableScrollScope(){
  return JSON.stringify([state.page,state.owner,state.month,state.tablePage,state.previewPage,state.search,state.account,state.cardholder,state.flowTypes,state.incomeSource,state.incomeFrequency,state.bucket,state.category,state.group,state.tag,state.allTime,state.dateFrom,state.dateTo,state.showExcluded,state.sortMode,state.groupMode,state.draft?.draft_id]);
}
function bindTablePanels(previous){
  $$('#app .table-wrap').forEach((wrap,index)=>{
    const panel=document.createElement('div');panel.className='table-panel';
    wrap.before(panel);
    const top=panel.previousElementSibling;
    const actions=wrap.nextElementSibling?.classList.contains('bulk-bar')?wrap.nextElementSibling:null;
    const bottom=actions?actions.nextElementSibling:wrap.nextElementSibling;
    if(top?.classList.contains('table-pagination-top'))panel.append(top);
    panel.append(wrap);
    if(actions){panel.append(actions);panel.classList.add('has-selection-actions');}
    if(bottom?.classList.contains('table-pagination-bottom'))panel.append(bottom);
    wrap.tabIndex=0;wrap.setAttribute('role','region');
    const heading=panel.closest('section')?.querySelector('h2')?.textContent;
    wrap.setAttribute('aria-label',(heading||pageNames[state.page])+' table, scrollable rows');
    wrap.dataset.scrollScope=tableScrollScope();
  });
  sizeTablePanels();
  $$('#app .table-wrap').forEach((wrap,index)=>{
    if(previous[index]?.scope===wrap.dataset.scrollScope){wrap.scrollTop=previous[index].top;wrap.scrollLeft=previous[index].left;}
  });
}

function applyNavigationView(saved){
  const previousDemo=state.demo;
  Object.assign(state,defaultNavigationView,saved.view);
  if(!TableSelection.sortModes.includes(state.sortMode))state.sortMode='date-desc';
  if(!TableSelection.groupModes.includes(state.groupMode))state.groupMode='none';
  state.flowMenuOpen=false;state.incomeSourceMenuOpen=false;state.viewMenuOpen=false;state.selected.clear();state.patterns=null;
  if(previousDemo!==state.demo){state.files=[];state.draft=null;state.importResult=null;state.importAccount='';}
  sessionStorage.setItem('balance-month',state.month);
  sessionStorage.setItem('balance-owner',state.owner);
  localStorage.setItem('balance-demo',state.demo?'1':'0');
}
async function restoreNavigation(saved){
  const version=++navigationVersion;clearTimeout(scrollHistoryTimer);restoringNavigation=true;
  closeModal();applyNavigationView(saved);
  try{
    await refresh();
    if(version!==navigationVersion)return;
    window.scrollTo(0,saved.scroll);
  }finally{
    if(version===navigationVersion){restoringNavigation=false;rememberNavigation();}
  }
}
window.history.scrollRestoration='manual';
window.addEventListener('popstate',event=>{
  const saved=navigation.accept(event.state)||{view:{page:BalanceNavigation.pages.includes(location.hash.slice(1))?location.hash.slice(1):'overview'},scroll:0};
  restoreNavigation(saved).catch(error=>toast(error.message,true));
});
window.addEventListener('scroll',()=>{
  clearTimeout(scrollHistoryTimer);
  if(!restoringNavigation)scrollHistoryTimer=setTimeout(rememberNavigation,200);
},{passive:true});
window.addEventListener('pagehide',rememberNavigation);

async function api(path, body, method = 'POST') {
  const url = path + (path.includes('?')?'&':'?') + (state.demo?'demo=1':'demo=0');
  const response = await fetch(url, {method:body===undefined?'GET':method,headers:body===undefined?{}:{'Content-Type':'application/json','X-CSRF-Token':state.data?.csrf || ''},body:body===undefined?undefined:JSON.stringify(body)});
  const result = await response.json();
  if(!response.ok) throw new Error(result.error || 'Could not complete the request.');
  return result;
}

function placeToast(){
  const notice=$('#toast'),dialog=$('#modal'),host=dialog?.open?dialog:document.body;
  if(notice&&notice.parentNode!==host)host.append(notice);
}
function toast(message, error = false) {
  placeToast();
  const el = $('#toast'); el.textContent=message; el.className='toast show'+(error?' error':'');
  clearTimeout(toastTimer); toastTimer=setTimeout(()=>el.className='toast',error?7000:4500);
}

async function refresh(render = true) {
  const version=++refreshVersion,owner=state.owner;
  const [data,patterns]=await Promise.all([
    api('/api/bootstrap?month='+encodeURIComponent(state.month)+'&owner='+encodeURIComponent(owner)),
    state.page==='patterns'?api('/api/patterns?months='+state.patternMonths+'&end='+encodeURIComponent(state.patternEnd)+'&owner='+encodeURIComponent(owner)):Promise.resolve(null)
  ]);
  if(version!==refreshVersion)return;
  state.data=data;if(patterns)state.patterns=patterns;
  if(render)renderApp();
}

function resetFilters(){state.dateFrom='';state.dateTo='';state.search='';state.cardholder='';state.account='';state.flowTypes=null;state.flowMenuOpen=false;state.incomeSourceMenuOpen=false;state.viewMenuOpen=false;state.incomeSource='';state.incomeFrequency='';state.reimbursementFilter='all';state.savingsDestination='';state.bucket='';state.category='';state.tag='';state.group='';state.allTime=false;state.showExcluded=false;state.tablePage=0;state.selected.clear();}
function navigate(page,prepare){
  if(!BalanceNavigation.pages.includes(page))return;
  if(page===state.page&&!prepare)return;
  rememberNavigation();clearTimeout(scrollHistoryTimer);++navigationVersion;restoringNavigation=false;
  if(prepare)prepare();
  state.flowMenuOpen=false;state.incomeSourceMenuOpen=false;state.viewMenuOpen=false;state.page=page;state.selected.clear();state.tablePage=0;
  sessionStorage.setItem('balance-month',state.month);sessionStorage.setItem('balance-owner',state.owner);
  closeModal();navigation.push();window.scrollTo(0,0);return refresh();
}
function showTransactions(filters={}){return navigate('transactions',()=>{
  resetFilters();const {type,...rest}=filters;Object.assign(state,rest);
  state.flowTypes=Object.hasOwn(rest,'flowTypes')?rest.flowTypes:TransactionFlows.fromType(type,TransactionFlows.groups(state.data.transactions));
});}
function download(path){const a=document.createElement('a');a.href=path+'?owner='+encodeURIComponent(state.owner)+(state.demo?'&demo=1':'');a.download='';a.click();}

function monthPicker(){return `<div class="month-picker"><button class="icon-btn" data-action="month-prev" aria-label="Previous month">${icon('left',13)}</button><input type="month" id="month" aria-label="Selected month" value="${esc(state.month)}" data-change="month"><button class="icon-btn" data-action="month-next" aria-label="Next month">${icon('right',13)}</button></div>`;}
const titles = {breakdown:['Breakdown','Follow the totals into categories, merchants, and accounts.'],patterns:['Spending patterns','Look back at recorded spending, averages, and changes.'],overview:['Monthly overview','Income, spending, and savings across your accounts.'],transactions:['Transactions','Search, group, and correct your ledger.'],imports:['Data & accounts','Original files, import results, and account setup.'],groups:['Groups','Trips and projects, across every month.'],review:['Review','Resolve the items that affect your financial picture.'],rules:['Transaction rules','Recognize payees, set categories and types, and add tags.'],settings:['Settings','People, account ownership, categories, and backups.']};
const ownerLabel = value => value==='all'?'Household':(state.data?.people?.[value] || ({me:'You',partner:'Partner',shared:'Shared'}[value]));
const matchesOwner = tx => state.owner==='all'||tx.owner===state.owner;
function ownerOptions(selected, inherit=false){return (inherit?option('','Use account owner',selected):'')+['me','partner','shared'].map(k=>option(k,ownerLabel(k),selected)).join('');}
function scopePicker(){return `<div class="scope-bar"><div class="scope-picker" role="tablist" aria-label="Whose finances">${['all','me','partner','shared'].map(k=>`<button role="tab" aria-selected="${state.owner===k}" class="${state.owner===k?'active':''}" data-action="owner-scope" data-owner="${k}">${esc(ownerLabel(k))}${k!=='all'?`<span>${state.data.owner_counts[k]||0}</span>`:''}</button>`).join('')}</div><span class="scope-note">${state.owner==='all'?'Everyone included once. Shared accounts stay identifiable.':state.owner==='shared'?'Shared accounts and explicitly shared transactions.':'Personal activity only. Shared accounts are shown separately.'}</span></div>`;}

const pageNames={breakdown:'Breakdown',patterns:'Spending patterns',overview:'Overview',transactions:'Transactions',imports:'Data & accounts',groups:'Groups',review:'Review',rules:'Rules',settings:'Settings'};

function renderApp(){
  const tableScroll=$$('#app .table-wrap').map(wrap=>({scope:wrap.dataset.scrollScope,top:wrap.scrollTop,left:wrap.scrollLeft}));
  closeCategoryPicker();
  const d=state.data, s=d.summary;
  const navItems=[['overview','grid','Overview'],['patterns','chart','Patterns'],['transactions','arrows','Transactions'],['imports','upload','Data & accounts'],['groups','folder','Groups'],['review','review','Review']];
  $('#app').innerHTML=`<div class="app-shell">
    <aside class="sidebar" aria-label="Main navigation"><a href="#" class="brand" data-action="nav" data-page="overview"><img src="/favicon.svg" alt="">Gregular Ledger</a>
      <div class="workspace-label">YOUR WORKSPACE</div><nav class="nav">${navItems.map(([page,i,label])=>`<button class="${state.page===page||(state.page==='breakdown'&&page==='overview')?'active':''}" data-action="nav" data-page="${page}" ${state.page===page?'aria-current="page"':''}>${icon(i,17)}${label}${page==='review'&&d.attention_count?`<span class="nav-count">${d.attention_count}</span>`:''}</button>`).join('')}
      <div class="nav-divider"></div>${[['rules','rules','Rules'],['settings','settings','Settings']].map(([page,i,label])=>`<button class="${state.page===page?'active':''}" data-action="nav" data-page="${page}">${icon(i,17)}${label}</button>`).join('')}</nav>
      <div class="sidebar-bottom"><div class="local-badge"><span class="dot"></span>ON THIS DEVICE</div><p class="local-note">Your financial workspace.<br>Stored on this device.</p><div class="sidebar-footer"><div class="avatar">${icon('leaf',16)}</div><div><strong>${d.demo?'Sample workspace':'Your finances'}</strong><p>${d.demo?'Fictional records':d.accounts.length+' imported accounts'}</p></div></div></div>
    </aside>
    <main class="main"><header class="topbar"><div class="breadcrumb"><button class="icon-btn mobile-toggle" data-action="menu" aria-label="Toggle navigation">${icon('menu',18)}</button><button class="icon-btn page-back" data-action="history-back" aria-label="Go back" title="Back to previous view" ${navigation.canGoBack()?'':'disabled'}>${icon('left',15)}</button>Finances ${icon('right',10)} <span>${pageNames[state.page]}</span></div><div class="top-actions"><span class="local-indicator"><span class="dot" style="color:#86a477;width:5px;height:5px"></span>Local & private</span><button class="btn" data-action="nav" data-page="imports">${icon('plus',14)} Import CSV</button></div></header>
    ${d.demo?`<div class="sample-banner"><div class="row">${icon('spark',16)}<span><strong>You’re exploring sample data.</strong> Fictional transactions in a separate workspace. Your own data stays untouched.</span></div><button class="text-btn nowrap" data-action="demo">Use my data ${icon('right',12)}</button></div>`:''}
    <section class="page-header"><div><h1>${state.page==='overview'?esc(monthLabel(state.month)):state.page==='breakdown'?breakdownTitle():titles[state.page][0]}</h1><p>${state.page==='overview'?esc(ownerLabel(state.owner))+' overview · '+(s.month_to_date?'month to date':'full calendar month'):state.page==='breakdown'?esc(monthLabel(state.month))+' · '+esc(ownerLabel(state.owner))+(s.month_to_date?' · month to date':''):titles[state.page][1]}</p></div><div class="header-actions">${['overview','breakdown','transactions','review'].includes(state.page)&&!(state.page==='transactions'&&state.dateFrom)?monthPicker():''}${state.page==='overview'?'<button class="btn" data-action="monthly">'+icon('rules',14)+' Adjust totals</button>':''}${state.page==='groups'?'<button class="btn primary" data-action="new-group">'+icon('plus',14)+' New group</button>':''}${state.page==='rules'?'<button class="btn primary" data-action="new-rule">'+icon('plus',14)+' New rule</button>':''}</div></section>
    ${scopePicker()}<div id="page-content">${({breakdown:renderBreakdown,patterns:renderPatterns,overview:renderOverview,transactions:renderTransactions,imports:renderImports,groups:renderGroups,review:renderReview,rules:renderRules,settings:renderSettings}[state.page])()}</div>
    <footer class="page-footnote"><span>${icon('shield',11)} Original files preserved · transfers excluded from spending · USD</span><span class="footer-wordmark">Gregular Ledger · personal finances</span></footer></main></div>`;
  bindCategoryPickers($('#app'));
  bindDropzone();
  bindTablePanels(tableScroll);
  const selectPage=$('[data-change=select-page]');
  if(selectPage){const rows=currentTransactionPage().rows;selectPage.indeterminate=rows.some(tx=>state.selected.has(tx.id))&&!rows.every(tx=>state.selected.has(tx.id));}
  $$('[data-table-mixed]').forEach(input=>input.indeterminate=true);
  $$('[data-flow-state="mixed"]').forEach(input=>input.indeterminate=true);
  $$('#flow-filter-panel,#income-source-filter-panel').forEach(panel=>{
    const overflow=panel.getBoundingClientRect().right-window.innerWidth+18;if(overflow>0)panel.style.left=-overflow+'px';
    if(panel.id==='income-source-filter-panel'){
      const available=window.innerHeight-panel.getBoundingClientRect().top-18;
      const footer=$('.flow-filter-footer',panel).getBoundingClientRect().height;
      $('.flow-filter-options',panel).style.maxHeight=Math.max(100,Math.min(window.innerHeight*.55,available-footer))+'px';
    }
  });
  const viewPanel=$('#view-settings-panel');
  if(viewPanel){
    const left=viewPanel.getBoundingClientRect().left;if(left<18)viewPanel.style.right=(left-18)+'px';
    const trigger=$('.view-settings-trigger').getBoundingClientRect(),below=window.innerHeight-trigger.bottom-24;
    if(below<300&&trigger.top>below){viewPanel.style.top='auto';viewPanel.style.bottom='calc(100% + 8px)';viewPanel.style.maxHeight=Math.max(120,trigger.top-24)+'px';}
    else viewPanel.style.maxHeight=Math.max(120,below)+'px';
  }
  document.title=(state.page==='breakdown'?breakdownTitle():pageNames[state.page])+' · Gregular Ledger';
  rememberNavigation();
}

function incomeBreakdown(data,patterns=false){
  const sources=data.income_sources||{},timing=data.income_frequencies||{};
  const list=(values,labels,kind)=>Object.entries(labels).filter(([key])=>values[key]).map(([key,label])=>`<button class="income-breakdown-row" data-action="income-breakdown" data-kind="${kind}" data-value="${key}"><span>${esc(label)}</span><strong class="money">${dollars(values[key])}</strong>${icon('right',11)}</button>`).join('')||'<p class="help">No imported income in this period.</p>';
  return `<section class="card income-breakdown"><div class="card-heading"><h2>Income mix</h2><button class="text-btn" data-action="income-breakdown">All income ${icon('right',12)}</button></div><p class="card-subtitle">${patterns?'Imported income across this lookback window.':'Imported income for this month.'} Source and timing are separate; a job payment can be a one-off bonus.</p><div class="income-breakdown-grid"><div><h3>Where it came from</h3>${list(sources,state.data.income_sources,'source')}</div><div><h3>How often it comes</h3>${list(timing,state.data.income_frequencies,'frequency')}</div></div>${data.manual_income?'<p class="help">The overview uses a manual income total. This breakdown describes imported transactions only.</p>':''}</section>`;
}

function incomeEditor(t){
  const enabled=t.type==='income';
  return `<section id="income-editor" class="income-editor ${enabled?'':'hidden'}"><h3>Income details</h3><div class="form-row"><div class="field"><label for="income-source">Income source</label><select id="income-source" name="income_source" data-change="income-detail" ${enabled?'':'disabled'}>${option('auto',t.income_source==='unclassified'?'No source suggestion':'Suggested: '+state.data.income_sources[t.income_source],t.income_source_override??'auto')}${Object.entries(state.data.income_sources).map(([key,label])=>option(key,label,t.income_source_override??'auto')).join('')}</select></div><div class="field"><label for="income-frequency">Income timing</label><select id="income-frequency" name="income_frequency" ${enabled?'':'disabled'}>${option('auto',t.income_frequency==='unclassified'?'No timing suggestion':'Suggested: '+state.data.income_frequencies[t.income_frequency],t.income_frequency_override??'auto')}${Object.entries(state.data.income_frequencies).map(([key,label])=>option(key,label,t.income_frequency_override??'auto')).join('')}</select></div></div><p class="help">${esc(t.income_reason)}</p><p class="help income-equity-note ${t.income_source==='equity'?'':'hidden'}">This labels cash received from equity separately from job pay; it does not calculate investment gains. Use Transfer for money moved from another account you track.</p></section>`;
}

function cashFlowChart(s){
  const rows=[
    {name:'Income',start:0,end:s.income,value:s.income,color:'#4d8067',action:'breakdown',kind:'income'},
    {name:'Needs',start:s.income,end:s.income-s.amounts.needs,value:-s.amounts.needs,color:COLORS.needs,action:'breakdown',bucket:'needs'},
    {name:'Wants',start:s.income-s.amounts.needs,end:s.income-s.amounts.needs-s.amounts.wants,value:-s.amounts.wants,color:COLORS.wants,action:'breakdown',bucket:'wants'},
    {name:'Uncategorized',start:s.income-s.amounts.needs-s.amounts.wants,end:s.surplus,value:-s.amounts.uncategorized,color:COLORS.uncategorized,action:'breakdown',kind:'uncategorized'},
    {name:s.surplus<0?'Shortfall':'Left for savings',start:0,end:s.surplus,value:s.surplus,color:s.surplus<0?'#a45f48':COLORS.savings,action:'breakdown',kind:'surplus'}
  ];
  const points=rows.flatMap(r=>[r.start,r.end]),min=Math.min(0,...points),max=Math.max(100,...points),range=max-min;
  const y=n=>56+(max-n)/range*165,x=i=>65+i*139;
  const signed=n=>(n>0?'+':'')+dollars(n);
  const label=rows.map(r=>r.name+': '+signed(r.value)).join('; ');
  return `<figure class="cashflow-chart"><svg viewBox="0 0 690 260" role="img" aria-label="${esc(label)}"><line x1="20" x2="670" y1="${y(0)}" y2="${y(0)}" stroke="#cbd5c5" stroke-width="1"/>${rows.map((r,i)=>`<g><title>${esc(r.name)}: ${signed(r.value)}${i>0&&i<4?'; remaining '+dollars(r.end):''}</title><text x="${x(i)}" y="25" text-anchor="middle" class="flow-value" fill="${r.value<0&&i===4?'#a45f48':'#344d3c'}">${signed(r.value)}</text><rect x="${x(i)-31}" y="${Math.min(y(r.start),y(r.end))}" width="62" height="${Math.max(1,Math.abs(y(r.start)-y(r.end)))}" rx="4" fill="${r.color}"/>${i<4?`<line x1="${x(i)+31}" x2="${x(i+1)-31}" y1="${y(r.end)}" y2="${y(r.end)}" stroke="#9cac95" stroke-dasharray="4 4"/>`:''}</g>`).join('')}</svg><figcaption class="flow-labels">${rows.map(r=>r.action?`<button class="text-btn" data-action="${r.action}" data-breakdown="${r.kind||r.bucket}" ${r.bucket?`data-bucket="${r.bucket}"`:''}>${r.name} ${icon('right',10)}</button>`:`<strong>${r.name}</strong>`).join('')}</figcaption></figure>`;
}

function cashFlowHistory(history){
  const rows=history.filter(h=>h.transaction_count||h.manual_income||h.manual_savings||h.month===state.month);
  return `<div class="table-wrap cashflow-history"><table class="table"><caption class="sr-only">Income, spending, and the amount left for savings by posted month</caption><thead><tr><th>Month</th><th>Income</th><th>Spending</th><th>Left for savings</th></tr></thead><tbody>${rows.map(h=>`<tr class="${h.month===state.month?'current-month':''}"><td><button class="text-btn" data-action="overview-month" data-month="${h.month}">${esc(dateLabel(h.month+'-01',{month:'short',year:'numeric'}))}${h.month===thisMonth()?' <span class="month-partial">so far</span>':''}</button></td><td class="money">${dollars(h.income,false)}</td><td class="money">${dollars(h.spent,false)}</td><td class="money ${h.surplus<0?'negative':'positive'}">${dollars(h.surplus,false)}</td></tr>`).join('')}</tbody></table></div>`;
}

const BREAKDOWN_LABELS={needs:'Needs',wants:'Wants',income:'Income',surplus:'Left for savings',uncategorized:'Uncategorized',savings:'Savings activity'};
function breakdownTitle(){return (BREAKDOWN_LABELS[state.breakdownKind]||'Needs')+' breakdown';}
function breakdownRows(rows,{kind=state.breakdownKind,mode='category',total=0,limit=Infinity}={}){
  const maximum=Math.max(1,...rows.map(row=>Math.abs(row.amount)));
  return `<div class="breakdown-rows">${rows.slice(0,limit).map(row=>{
    const action=mode==='category'?(kind==='income'?'income-breakdown':'category'):'breakdown-ledger';
    const attrs=mode==='category'?(kind==='income'?`data-kind="source" data-value="${esc(row.id)}"`:`data-category="${esc(row.id)}"`):mode==='account'?`data-account="${esc(row.id)}"`:`data-merchant="${esc(row.name)}"`;
    const name=kind==='income'&&mode==='category'?state.data.income_sources[row.id]||row.name:row.name;
    return `<button class="breakdown-row" data-action="${action}" data-ledger-kind="${kind}" ${attrs}><span class="breakdown-row-main"><span>${esc(name)}</span><strong class="money">${dollars(row.amount)}</strong>${icon('right',12)}</span><span class="breakdown-row-meta">${row.count} transaction${row.count===1?'':'s'}${total>0&&row.amount>0?' · '+Math.round(row.amount/total*100)+'% of this total':''}${row.amount<0?(kind==='savings'?' · net withdrawal':kind==='income'?' · income reversal':' · net credit'):''}</span><span class="breakdown-bar"><i style="width:${Math.abs(row.amount)/maximum*100}%;background:${row.amount<0?'#8a9c85':COLORS[kind]||'#4d8067'}"></i></span></button>`;
  }).join('')||'<p class="help breakdown-empty">No recorded activity in this view.</p>'}</div>`;
}
function breakdownTrend(s,kind){
  const amount=h=>kind==='surplus'?h.surplus:kind==='income'?h.income:kind==='savings'?h.savings:h.amounts[kind]||0;
  const max=Math.max(1,...s.history.map(h=>Math.abs(amount(h))));
  return `<section class="card breakdown-trend"><div class="card-heading"><h2>Month by month</h2><span class="muted small">${BREAKDOWN_LABELS[kind]}</span></div><p class="card-subtitle">Actual monthly totals · click a month to inspect it.</p><div class="breakdown-months">${s.history.map(h=>`<button data-action="breakdown-month" data-month="${h.month}" class="${h.month===state.month?'current':''}" aria-label="View ${esc(monthLabel(h.month))}"><strong class="money ${amount(h)<0?'negative':''}">${dollars(amount(h),false)}</strong><span class="breakdown-month-track"><i style="height:${Math.max(1,Math.abs(amount(h))/max*100)}%;background:${amount(h)<0?'#a45f48':COLORS[kind]||'#4d8067'}"></i></span><span>${esc(dateLabel(h.month+'-01',{month:'short'}))}${h.month===thisMonth()?' · so far':''}</span></button>`).join('')}</div></section>`;
}
function renderBreakdown(){
  const kind=BREAKDOWN_LABELS[state.breakdownKind]?state.breakdownKind:'needs',s=state.data.summary;
  const label=BREAKDOWN_LABELS[kind],scoped=state.data.transactions.filter(matchesOwner);
  const model=FinancialBreakdown.build(scoped,s,kind==='surplus'?'spending':kind);
  const total=kind==='surplus'?s.surplus:kind==='income'?s.income:kind==='savings'?s.savings:model.total;
  const manual=kind==='income'?s.manual_income:kind==='savings'?s.manual_savings:false;
  const intro=kind==='surplus'?(s.surplus<0?'Spending exceeded recorded income this month. This is the gap after every net expense.':'Income minus all net spending. This is what the month left available to keep.'):kind==='savings'?'Recorded money added to savings and investments, minus withdrawals.':kind==='income'?'Where your incoming income came from, separated by source.':`Where your ${label.toLowerCase()} spending went, after refunds and linked reimbursements.`;
  const biggest=model.categories[0];
  const tabs=['needs','wants','income','surplus',...(s.amounts.uncategorized?['uncategorized']:[]),'savings'];
  const hero=`<section class="breakdown-hero ${kind}" aria-label="${label} total"><div><span class="eyebrow">${kind==='surplus'?(total<0?'MONTHLY SHORTFALL':'MONEY LEFT AFTER SPENDING'):kind==='income'?'INCOME RECEIVED':kind==='savings'?'NET SAVINGS ACTIVITY':'NET '+label.toUpperCase()+' SPENDING'}</span><strong class="money ${total<0?'negative':''}">${dollars(total)}</strong><p>${intro}</p></div><div class="breakdown-hero-detail">${kind==='surplus'?`<span>Income <b class="money">${dollars(s.income)}</b></span><span>Net spending <b class="money">${dollars(s.spent)}</b></span><span>${total<0?'Uses earlier balances or income not yet imported':'No target or ceiling'}</span>`:`<span><b>${number(model.count)}</b> contributing transaction${model.count===1?'':'s'}</span><span><b>${model.categories.length}</b> ${kind==='income'?(model.categories.length===1?'income source':'income sources'):kind==='savings'?(model.categories.length===1?'account':'accounts'):(model.categories.length===1?'category':'categories')}</span>${biggest&&kind!=='savings'?`<span>Largest: ${esc(kind==='income'?state.data.income_sources[biggest.id]||biggest.name:biggest.name)}</span>`:''}`}</div></section>`;
  const manualNotice=manual?`<div class="notice breakdown-notice">A manual amount sets this total. Recorded activity below adds up to ${dollars(model.total)}; the adjustment is ${dollars(total-model.total)}.</div>`:'';
  const provisional=['needs','wants'].includes(kind)&&s.amounts.uncategorized?`<div class="notice breakdown-notice">${dollars(s.amounts.uncategorized)} of this month’s spending is still uncategorized. This breakdown reflects the categories assigned so far. <button class="text-btn" data-action="breakdown" data-breakdown="uncategorized">Inspect uncategorized ${icon('right',12)}</button></div>`:'';
  const top=`<div class="breakdown-navigation"><button class="text-btn" data-action="nav" data-page="overview">${icon('left',13)} Monthly overview</button><button class="btn" data-action="breakdown-ledger">View underlying transactions ${icon('right',12)}</button></div><nav class="breakdown-tabs" aria-label="Breakdown sections">${tabs.map(key=>`<button data-action="breakdown" data-breakdown="${key}" class="${key===kind?'active':''}" aria-current="${key===kind?'page':'false'}">${BREAKDOWN_LABELS[key]}</button>`).join('')}</nav>${hero}${manualNotice}${provisional}`;
  if(kind==='surplus'){
    const income=FinancialBreakdown.build(scoped,s,'income'),savings=FinancialBreakdown.build(scoped,s,'savings');
    const components=[['income','Income',s.income],['needs','Needs',-s.amounts.needs],['wants','Wants',-s.amounts.wants],['uncategorized','Uncategorized',-s.amounts.uncategorized]];
    return `${top}<div class="breakdown-grid"><section class="card"><div class="card-heading"><h2>How this month adds up</h2></div><p class="card-subtitle">Every spending category is included, even while it awaits review.</p><div class="breakdown-equation">${components.map(([key,name,value])=>`<button data-action="breakdown" data-breakdown="${key}"><span>${name}</span><strong class="money">${value>0?'+':''}${dollars(value)}</strong>${icon('right',12)}</button>`).join('')}<div class="breakdown-equation-total"><span>${s.surplus<0?'Shortfall':'Left for savings'}</span><strong class="money ${s.surplus<0?'negative':''}">${dollars(s.surplus)}</strong></div></div>${s.manual_income?`<p class="help">Income includes a manual adjustment of ${dollars(s.income-s.imported_income)} to recorded income.</p>`:''}</section><section class="card"><div class="card-heading"><h2>Where spending went</h2><span class="money small">${dollars(s.spent)}</span></div><p class="card-subtitle">Net cost across Needs, Wants, and Uncategorized.</p>${breakdownRows(model.categories,{kind:'spending',total:s.spent})}</section><section class="card"><div class="card-heading"><h2>Where income came from</h2><span class="money small">${dollars(s.imported_income)}</span></div><p class="card-subtitle">Recorded income by source. Reimbursements are excluded.</p>${breakdownRows(income.categories,{kind:'income',total:s.imported_income})}</section><section class="card"><div class="card-heading"><h2>Recorded savings activity</h2><button class="text-btn" data-action="breakdown" data-breakdown="savings">Explore ${icon('right',12)}</button></div><div class="breakdown-savings-value money ${s.savings<0?'negative':''}">${dollars(s.savings)}</div><p class="card-subtitle">Net savings activity${s.manual_savings?' (manual total)':''}. Grouped by the account where each movement was recorded; checking contributions may go to accounts you have not imported.</p>${breakdownRows(savings.accounts,{kind:'savings',mode:'account'})}<p class="help">Balances, investment gains, and how much of checking you intend to save cannot be inferred from these flows.</p></section></div>${breakdownTrend(s,kind)}`;
  }
  const primaryTitle=kind==='income'?'Income by source':kind==='savings'?'Activity by savings destination':'Spending by category';
  const primary=kind==='savings'?model.accounts:model.categories;
  const drivers=kind==='income'?'Largest income sources':kind==='savings'?'Largest recorded movements':'Largest merchants';
  const purchases=model.purchases.slice(0,6);
  return `${top}<div class="breakdown-grid"><section class="card"><div class="card-heading"><h2>${primaryTitle}</h2><span class="small muted">${primary.length} ${kind==='savings'?'accounts':'groups'}</span></div><p class="card-subtitle">${kind==='savings'?'Recorded savings accounts and investment destinations, including identifiable outgoing contributions.':'Every category in this view. Click one to inspect its transactions.'}</p>${breakdownRows(primary,{kind,mode:kind==='savings'?'account':'category',total:model.total})}</section><section class="card"><div class="card-heading"><h2>${drivers}</h2><span class="small muted">${Math.min(8,model.merchants.length)} of ${model.merchants.length}</span></div><p class="card-subtitle">${kind==='income'?'Payees behind the recorded income.':'The biggest contributors to this total.'}</p>${breakdownRows(model.merchants,{kind,mode:'merchant',total:model.total,limit:8})}</section>${kind!=='savings'?`<section class="card"><div class="card-heading"><h2>${kind==='income'?'Accounts receiving income':'Accounts used'}</h2></div><p class="card-subtitle">${kind==='income'?'Where the income was deposited.':'Net cost on each account, across its matching purchases.'}</p>${breakdownRows(model.accounts,{kind,mode:'account',total:model.total})}</section>`:''}<section class="card"><div class="card-heading"><h2>${kind==='income'?'Largest deposits':kind==='savings'?'Largest savings entries':'Largest purchases'}</h2></div><p class="card-subtitle">${kind==='income'?'Recorded income amounts.':kind==='savings'?'Signed amounts that count toward savings activity.':`Only the ${label.toLowerCase()} portion of each purchase, after linked refunds and reimbursements.`}</p><div class="breakdown-purchases">${purchases.map(row=>`<button data-action="edit-tx" data-id="${esc(row.id)}"><span><strong>${esc(row.name)}</strong><small>${dateLabel(row.tx.date)} · ${esc(row.tx.account_name)}${row.tx.allocations.length?' · split purchase':''}</small></span><b class="money">${dollars(row.amount)}</b>${icon('right',12)}</button>`).join('')||'<p class="help breakdown-empty">No contributing transactions this month.</p>'}</div></section></div>${breakdownTrend(s,kind)}<p class="data-integrity">${kind==='income'?'Transfers and reimbursements are excluded from income.':kind==='savings'?'Savings activity includes flows into imported savings and investment accounts, plus contributions to accounts not represented here. Paired checking entries do not count again.':'Amounts are net costs in the purchase’s posted month. Split purchases contribute only their matching portion. Transfers and card payments are excluded.'} The transaction ledger shows original statement amounts.</p>`;
}

function renderOverview(){
  const s=state.data.summary, records=state.data.transactions.filter(matchesOwner);
  if(!records.length&&!s.income&&!s.savings)return `<section class="card empty"><div class="empty-icon">${icon('wallet',25)}</div><h2>${state.owner==='all'?'No financial data yet.':'No transactions for '+esc(ownerLabel(state.owner))+' yet.'}</h2><p>${state.owner==='all'?'Import a bank or card CSV from Data & accounts to see your transactions here.':'Assign an account or individual purchases to this person in Settings or Transactions. The household view includes all imported accounts.'}</p><div class="row" style="flex-wrap:wrap"><button class="btn primary" data-action="${state.owner==='all'?'nav':'owner-scope'}" data-page="imports" data-owner="all">${state.owner==='all'?'Open data & accounts':'View household'}</button>${state.owner==='all'&&!state.demo&&!state.data.accounts.length?'<button class="text-btn" data-action="demo">Try sample data</button>':''}</div></section>`;
  const metric=(label,value,detail,cls='',kind='')=>`<button class="metric metric-link ${cls}" data-action="breakdown" data-breakdown="${kind}"><span class="metric-label">${label} ${icon('right',12)}</span><span class="metric-value money">${dollars(value)}</span><span class="metric-foot">${detail}</span></button>`;
  const scoped=records.filter(t=>t.date.startsWith(state.month)&&!['excluded','pending'].includes(t.duplicate_state));
  const reviewItems=[
    [s.uncategorized_count, 'Uncategorized transactions', dollars(s.amounts.uncategorized)+' included in spending; Needs / Wants still provisional','uncategorized'],
    [s.incoming_review_count, 'Deposits & transfers to confirm','Verify income, investment contributions, and repayments','incoming'],
    [s.pending_count, 'Possible duplicates','Excluded from totals until resolved','duplicates']
  ].filter(([count])=>count);
  const latest=s.coverage.map(a=>a.last_date).filter(Boolean).sort().pop();
  const groups=state.data.groups.filter(g=>g.count).sort((a,b)=>((b.dates[b.dates.length-1]||'').localeCompare(a.dates[a.dates.length-1]||''))).slice(0,3);
  const surplusNote=s.surplus<0?'Spending exceeds recorded income':'Income minus every purchase, net of refunds';
  return `<div class="metric-grid">${metric('Income received',s.income,s.manual_income?'Manual amount for this view':'Deposits classified as income','','income')}${metric('Needs',s.amounts.needs,s.uncategorized_count?'Known needs · some spending still uncategorized':'Necessary spending','','needs')}${metric('Wants',s.amounts.wants,s.uncategorized_count?'Known wants · some spending still uncategorized':'Discretionary spending','','wants')}${metric(s.surplus<0?'Shortfall':'Left for savings',s.surplus,surplusNote,s.surplus<0?'metric-shortfall':'metric-accent','surplus')}</div>
  <div class="overview-top"><section class="card cashflow-card"><div class="card-heading"><h2>What’s left after spending</h2></div><p class="card-subtitle">Income → needs → wants → what you can keep.</p>${cashFlowChart(s)}<div class="cashflow-note">${icon('info',14)}<span>${s.uncategorized_count?`${dollars(s.amounts.uncategorized)} is uncategorized. It is already deducted from what’s left; the Needs / Wants breakdown is provisional. `:''}${s.surplus<0?'This period uses more than its recorded income. That can draw on earlier savings or reflect income that has not been imported.':s.income===0?'No income is recorded for this period. Import income or adjust totals to get a useful savings figure.':'The remainder is your savings capacity, whether it stays in checking or moves to savings. There is no percentage target or upper limit.'}</span></div></section>
  <section class="card attention-card"><div class="card-heading"><h2>Needs attention</h2><span class="pill ${reviewItems.length?'warning':'needs'}">${reviewItems.reduce((n,[count])=>n+count,0)} this month</span></div>${reviewItems.length?`<div class="attention-list">${reviewItems.map(([count,title,detail,tab])=>`<button class="attention-item" data-action="attention" data-tab="${tab}"><span class="attention-count">${count}</span><span class="grow"><strong>${title}</strong><small>${detail}</small></span>${icon('right',14)}</button>`).join('')}</div>`:'<p class="attention-clear">No unresolved duplicates, uncategorized spending, or unconfirmed deposits this month.</p>'}<div class="data-status"><span class="eyebrow">DATA COVERAGE</span><p>${s.coverage.filter(a=>a.count).length} accounts with activity${latest?' · latest transaction '+dateLabel(latest):''}.</p><p>${s.suggestion_count?`${s.suggestion_count} category suggestions are included in totals and available to review.`:'Review starts with this month; All months includes older unresolved entries.'}</p><button class="text-btn" data-action="nav" data-page="review">Open review queue ${icon('right',12)}</button></div></section></div>
  <section class="card savings-activity-card"><div class="savings-activity-value"><span class="eyebrow">ACTUAL NET SAVINGS ACTIVITY</span><strong class="money ${s.savings<0?'negative':''}">${dollars(s.savings)}</strong><button class="text-btn" data-action="bucket" data-bucket="savings">View savings activity ${icon('right',12)}</button></div><div class="savings-activity-copy"><h2>What you keep, and where you keep it</h2><p>“Left for savings” is income minus spending. Net savings activity tracks money added to savings and investments, minus withdrawals. Moving money between your accounts doesn’t change what’s left.</p><p class="help">${s.manual_savings?'This view uses a manual savings amount. ':''}The two can differ because of payment timing and earlier balances. These are recorded flows, not a complete account-balance or investment-value change.</p></div></section>
  ${incomeBreakdown(s)}<div class="overview-bottom"><section class="card category-card"><div class="card-heading"><h2>Spending by category</h2><button class="text-btn" data-action="all-transactions">Transactions ${icon('right',12)}</button></div><div class="category-list">${s.category_details.filter(c=>c.amount!==0).slice(0,8).map(c=>`<div class="category-line"><span class="category-icon ${c.bucket}" style="color:${COLORS[c.bucket]}">${icon(categoryIcon(c.name),16)}</span><div class="category-info"><div><button class="text-btn" data-action="category" data-category="${esc(c.id)}">${esc(c.name)}</button><span class="money">${dollars(c.amount)}</span></div><div class="bar"><span style="width:${Math.min(100,Math.max(0,c.amount/Math.max(1,s.spent)*100))}%;background:${COLORS[c.bucket]}"></span></div></div></div>`).join('')||'<p class="muted small">No spending recorded for this month.</p>'}</div></section><section class="card cashflow-history-card"><div class="card-heading"><h2>Recent cash flow</h2><button class="text-btn" data-action="nav" data-page="patterns">Spending patterns ${icon('right',12)}</button></div>${cashFlowHistory(s.history)}<p class="trend-caption">Whole dollars, calculated from exact cents. Purchases count when posted, even if the card is paid later. “So far” marks an incomplete month. Click a month to inspect it.</p></section></div>
  <section class="card projects-overview"><div class="card-heading"><h2>Trips & projects</h2><button class="text-btn" data-action="nav" data-page="groups">All groups ${icon('right',12)}</button></div>${groups.length?`<div class="project-summaries">${groups.map(g=>`<button data-action="view-group" data-id="${g.id}"><span><strong>${esc(g.name)}</strong><small>${esc(dateLabel(g.dates[0],{month:'short',year:'numeric'}))} – ${esc(dateLabel(g.dates[g.dates.length-1],{month:'short',year:'numeric'}))} · ${g.count} purchases</small></span><strong class="money">${dollars(g.net)}</strong></button>`).join('')}</div>`:'<p class="card-subtitle">Group early bookings and purchases during a trip to see its full cost across months. Each payment keeps its original date.</p><button class="text-btn" data-action="new-group">Create an expense group '+icon('plus',12)+'</button>'}</section>
  <section class="card coverage-card"><div class="card-heading"><h2>Accounts & freshness</h2><button class="text-btn" data-action="nav" data-page="settings">Manage ownership ${icon('right',12)}</button></div><div class="coverage-grid">${s.coverage.map(a=>`<button class="coverage-item" data-action="account-transactions" data-id="${a.id}"><span class="grow"><strong>${esc(a.name)}</strong><small>${esc(ownerLabel(a.owner))} · ${a.last_date?'through '+dateLabel(a.last_date):'no imported activity'}</small></span><span class="money">${a.balance!==null?dollars(a.balance):a.count+' entries'}</span></button>`).join('')}</div><p class="help">Bank balances are as of the latest CSV entry, not live balances. Card balances are not inferred from incomplete history.</p></section>
  <section class="recent-section"><div class="card-heading recent-heading"><h2>Recent spending</h2><div class="row">${viewSettings()}<button class="text-btn" data-action="all-transactions">All transactions ${icon('right',12)}</button></div></div>${transactionTable(scoped.filter(t=>['expense','refund'].includes(t.type)).slice(0,5),false)}</section><p class="data-integrity">Needs and Wants describe spending; savings is what remains. Linked refunds and reimbursements reduce the purchase month. Shared activity is not split 50/50.</p>`;
}

const PATTERN_PIE_COLORS={needs:['#46769e','#78a0c0','#3e6588','#94b4cd','#5c89ad','#64839b','#aec7d9','#54748e'],wants:['#bb8e3e','#e2c38a','#a67c36','#d0a75e','#c59d67','#d7b981','#ead2a9','#ba9460']};
function patternSavingsColor(id){
  const colors=['#a598c3','#79639d','#c6b9db','#907eb0','#b2a1ce','#69558e'];
  const ids=(state.patterns?.savings?.destinations||[]).filter(row=>row.net>0).map(row=>row.destination_id).sort();
  const used=new Set(),assigned=new Map();
  for(const key of ids){
    let index=[...key].reduce((n,c)=>(n*31+c.charCodeAt(0))>>>0,0)%colors.length;
    for(let step=0;used.has(index)&&step<colors.length;step++)index=(index+1)%colors.length;
    used.add(index);assigned.set(key,colors[index]);
  }
  return assigned.get(id)||colors[0];
}
function patternCategoryColor(id){
  if(id==='net-savings')return '#b0a4c9';
  const bucket=state.data.categories.find(c=>c.id===id)?.bucket,palette=PATTERN_PIE_COLORS[bucket];
  if(!palette)return COLORS.uncategorized;
  const ids=state.data.categories.filter(c=>c.bucket===bucket).map(c=>c.id).sort();
  return palette[Math.max(0,ids.indexOf(id))%palette.length];
}
function patternSpendingPie(categories,averages,recordedMonths,savings){
  const includeSavings=state.patternIncludeSavings&&Boolean(savings);
  const chart=FinancialBreakdown.spendingMix(categories,includeSavings?savings:null);
  const monthly={...averages,savings:savings?.average};
  const shareLabel=includeSavings?'of chart':'of positive spending';
  const point=(fraction,radius)=>{const angle=fraction*Math.PI*2-Math.PI/2;return [160+radius*Math.cos(angle),160+radius*Math.sin(angle)];};
  const ring=FinancialBreakdown.ringPath;
  const percent=share=>share<.01?'<1%':Math.round(share*100)+'%';
  const slices=chart.slices.map(slice=>{
    const label=slice.destination_id
      ? slice.name+' · '+ownerLabel(slice.destination_owner)+' · '+dollars(slice.total)+' net increase · '+percent(slice.destinationShare)+' of positive destination changes'
      : slice.name+' · '+dollars(slice.total)+' · '+percent(slice.share)+' '+shareLabel;
    return `<g class="pattern-pie-slice" data-arc-key="category:${esc(slice.id)}" data-start="${slice.start}" data-end="${slice.end}" data-inner="109" data-outer="148" role="button" tabindex="0" data-action="${slice.bucket==='savings'?'pattern-savings':'pattern-category'}" data-destination="${esc(slice.destination_id||'')}" data-category="${esc(slice.id)}" aria-label="${esc(label)}"><title>${esc(label)}</title><path d="${ring(slice.start,slice.end,109,148)}" fill="${slice.destination_id?patternSavingsColor(slice.destination_id):patternCategoryColor(slice.id)}"/></g>`;
  }).join('');
  const buckets=chart.groups.filter(g=>g.positive).map(group=>{
    const label=group.name+' · '+dollars(group.total)+' net · '+percent(group.share)+' '+shareLabel;
    const [x,y]=point((group.start+group.end)/2,85);
    return `<g class="pattern-pie-slice pattern-pie-bucket" data-arc-key="bucket:${group.id}" data-start="${group.start}" data-end="${group.end}" data-inner="65" data-outer="105" role="button" tabindex="0" data-action="${group.id==='savings'?'pattern-savings':'pattern-bucket'}" data-bucket="${group.id}" aria-label="${esc(label)}"><title>${esc(label)}</title><path d="${ring(group.start,group.end,65,105)}" fill="${group.id==='needs'?'#426f95':COLORS[group.id]}"/>${group.share>=.1?`<text x="${x}" y="${y}" text-anchor="middle" dominant-baseline="middle">${group.name}</text>`:''}</g>`;
  }).join('');
  return `<figure class="pattern-pie" aria-label="${includeSavings?'Needs, Wants and net savings chart':'Needs and Wants spending chart'}, with spending categories${includeSavings?' and savings destination mix':''} in the outer ring"><div class="pattern-pie-visual"><svg viewBox="0 0 320 320" role="group" aria-label="Needs, Wants${includeSavings?', Savings':''}, and ${includeSavings?'destination and ':''}category slices">${slices?`${slices}${buckets}`:'<circle cx="160" cy="160" r="106" fill="none" stroke="#edf0e8" stroke-width="82"/>'}<text x="160" y="148" text-anchor="middle" class="pattern-pie-center-label">${includeSavings?'Spending + saved':'Net spending'}</text><text x="160" y="174" text-anchor="middle" class="pattern-pie-center-total" data-total="${chart.netTotal}">${dollars(chart.netTotal)}</text></svg><p class="pattern-pie-hint">Inner ring: Needs / Wants${includeSavings?' / Savings':''}<br>Outer ring: categories${includeSavings?' + savings destination mix':''}</p></div><figcaption><span class="eyebrow">AVERAGE PER MONTH</span><div class="pattern-bucket-averages">${chart.groups.filter(g=>g.id!=='uncategorized'||g.categories.length).map(group=>`<button class="pattern-bucket-average ${group.id}" data-action="${group.id==='savings'?'pattern-savings':'pattern-bucket'}" data-bucket="${group.id}" aria-label="${group.name}: ${dollars(monthly[group.id])} average per month; ${dollars(group.total)} total"><span class="pattern-bucket-name"><i class="dot" style="color:${COLORS[group.id]}"></i>${group.name}<span class="pattern-bucket-share">${group.positive?percent(group.share):'0%'}</span>${icon('right',12)}</span><strong class="money">${dollars(monthly[group.id])}<small>/mo</small></strong><span class="pattern-bucket-period money">${dollars(group.total)} total</span></button>`).join('')}</div><p class="pattern-pie-hint">Across ${recordedMonths} recorded month${recordedMonths===1?'':'s'}. Select a ring or category to inspect its transactions.</p></figcaption></figure>${chart.credits?`<p class="pattern-pie-credit-note">${dollars(-chart.credits)} in net category credits is included in the averages and totals. Rings show positive category spending${includeSavings?' and positive net savings':''}.</p>`:''}${includeSavings?`<p class="pattern-pie-hint pattern-savings-chart-note">${savings.net<0?'Net savings is negative, so there is no savings slice.':'Savings uses the net amount added after withdrawals.'} </p>${patternSavingsLegend(chart,savings)}`:''}`;
}

function patternSavingsLegend(chart,savings){
  const rows=chart.slices.filter(row=>row.destination_id);if(!rows.length)return '';
  const increases=rows.reduce((sum,row)=>sum+row.total,0);
  const withdrawals=(savings.destinations||[]).reduce((sum,row)=>sum+Math.max(0,-row.net),0);
  return `<div class="pattern-savings-legend" aria-label="Savings destination mix"><div class="pattern-savings-legend-heading"><strong>Savings destinations</strong><span>Net increase</span></div>${rows.map(row=>`<button class="pattern-savings-legend-row" data-action="pattern-savings" data-destination="${esc(row.destination_id)}"><i class="dot" style="color:${patternSavingsColor(row.destination_id)}"></i><span><strong>${esc(row.name)}</strong><small>${esc(ownerLabel(row.destination_owner))} · ${row.destinationShare<.01?'<1':Math.round(row.destinationShare*100)}% of destination increases</small></span><span class="money">${dollars(row.total)}</span>${icon('right',12)}</button>`).join('')}<p class="pattern-pie-hint">The outer savings ring shows the relative mix of destinations with net increases (${dollars(increases)}).${withdrawals?` Net withdrawals of ${dollars(withdrawals)} from other savings accounts offset these increases.`:''} The inner savings slice remains ${dollars(savings.net)} net. Full movements are listed below.</p></div>`;
}

function capturePatternPie(){
  const svg=$('.pattern-pie svg');if(!svg)return null;
  const total=svg.querySelector('.pattern-pie-center-total');
  return {rect:svg.getBoundingClientRect(),total:Number(total?.dataset.total||0),arcs:[...svg.querySelectorAll('[data-arc-key]')].map(node=>({
    key:node.dataset.arcKey,start:Number(node.dataset.start),end:Number(node.dataset.end),
    inner:Number(node.dataset.inner),outer:Number(node.dataset.outer),opacity:Number(node.style.opacity||1),node
  }))};
}
function animatePatternPie(previous){
  if(!previous||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const current=capturePatternPie(),svg=$('.pattern-pie svg');if(!current||!svg)return;
  const moves=current.arcs.map(arc=>({node:arc.node,from:previous.arcs.find(old=>old.key===arc.key)||{
    ...arc,...FinancialBreakdown.collapsedArc(arc.key,current.arcs,previous.arcs),opacity:0
  },to:{...arc,opacity:1}}));
  for(const old of previous.arcs.filter(old=>!current.arcs.some(arc=>arc.key===old.key))){
    const node=old.node.cloneNode(true);
    node.removeAttribute('data-action');node.removeAttribute('tabindex');node.removeAttribute('role');
    node.setAttribute('aria-hidden','true');node.style.pointerEvents='none';svg.prepend(node);
    moves.push({node,from:old,to:{...old,...FinancialBreakdown.collapsedArc(old.key,previous.arcs,current.arcs),opacity:0},remove:true});
  }
  const total=svg.querySelector('.pattern-pie-center-total'),start=performance.now(),duration=520;
  const dx=previous.rect.x-current.rect.x,dy=previous.rect.y-current.rect.y;
  const frame=now=>{
    if(!svg.isConnected)return;
    const progress=Math.min(1,(now-start)/duration),eased=1-Math.pow(1-progress,3);
    svg.style.transform=`translate(${dx*(1-eased)}px,${dy*(1-eased)}px)`;
    for(const move of moves){
      const mix=key=>move.from[key]+(move.to[key]-move.from[key])*eased;
      const a=mix('start'),b=mix('end'),opacity=mix('opacity');
      move.node.dataset.start=a;move.node.dataset.end=b;move.node.style.opacity=opacity;
      move.node.querySelector('path').setAttribute('d',FinancialBreakdown.ringPath(a,b,move.to.inner,move.to.outer));
      const label=move.node.querySelector('text');
      if(label){const angle=(a+b)/2*Math.PI*2-Math.PI/2;label.setAttribute('x',160+85*Math.cos(angle));label.setAttribute('y',160+85*Math.sin(angle));}
    }
    const value=Math.round(previous.total+(current.total-previous.total)*eased);
    total.dataset.total=value;total.textContent=dollars(value);
    if(progress<1)requestAnimationFrame(frame);
    else {svg.style.transform='';for(const move of moves)if(move.remove)move.node.remove();}
  };
  frame(start); // Paint the previous geometry before the browser draws the new DOM.
}

function patternSavings(p){
  const savings=p.savings;if(!savings)return '';
  const signed=n=>(n>0?'+':'')+dollars(n);
  return `<section class="card pattern-savings"><div class="card-heading"><h2>Where savings went</h2><button class="text-btn" data-action="pattern-savings">All movements ${icon('right',12)}</button></div><p class="card-subtitle">Recorded cash movements across savings and investments. Savings contributions are excluded from spending.</p><div class="pattern-savings-summary"><div><span>Moved in</span><strong class="money">${dollars(savings.added)}</strong></div><div><span>Moved out</span><strong class="money">${dollars(savings.withdrawn)}</strong></div><div><span>Net saved</span><strong class="money ${savings.net<0?'negative':''}">${signed(savings.net)}</strong></div></div>${savings.destinations.length?`<div class="table-wrap"><table class="table savings-destinations"><thead><tr><th>Destination</th><th>Moved in</th><th>Moved out</th><th>Net</th><th>Net / month</th></tr></thead><tbody>${savings.destinations.map(row=>`<tr><td><button class="text-btn savings-destination-name" data-action="pattern-savings" data-destination="${esc(row.destination_id)}"><strong>${esc(row.destination_name)} ${icon('right',12)}</strong><small>${esc(ownerLabel(row.destination_owner))} · ${row.external?'Recorded transfers':row.destination_kind==='investment'?'Investment account':'Savings account'}</small></button></td><td class="money">${dollars(row.added)}</td><td class="money">${dollars(row.withdrawn)}</td><td class="money ${row.net<0?'negative':'savings-net-positive'}">${signed(row.net)}</td><td class="money">${signed(row.average)}</td></tr>`).join('')}</tbody></table></div>`:'<p class="help">No savings or investment movements recorded in this period.</p>'}<p class="help">Averages use the same ${p.recorded_months} recorded months. Transfers between destinations appear as money moved out of one and into another; their net effect on total savings is zero. These are cash movements, not account balances or investment returns.</p>${savings.manual_adjustment?`<p class="notice">Manual savings adjustments total ${signed(savings.manual_adjustment)} in this period. They have no assigned account and are separate from the recorded movements above.</p>`:''}</section>`;
}

function renderPatterns(){
  const p=state.patterns;
  const controls=`<div class="patterns-controls"><div class="row"><span class="small muted">Look back</span>${[3,6,12].map(n=>`<button aria-pressed="${state.patternMonths===n}" class="btn ${state.patternMonths===n?'primary':''}" data-action="pattern-window" data-months="${n}">${n} months</button>`).join('')}</div><div class="row"><label for="pattern-end" class="small muted">Through</label><div class="pattern-period-picker" role="group" aria-label="Move the lookback window by one month"><button class="icon-btn" data-action="pattern-prev" aria-label="Previous window month" title="Move the window back one month" ${state.patternEnd<='1901-01'?'disabled':''}>${icon('left',13)}</button><input type="month" id="pattern-end" aria-label="Last completed month" value="${esc(state.patternEnd)}" max="${lastCompletedMonth()}" min="1901-01" data-change="pattern-end"><button class="icon-btn" data-action="pattern-next" aria-label="Next window month" title="Move the window forward one month" ${state.patternEnd>=lastCompletedMonth()?'disabled':''}>${icon('right',13)}</button></div><button class="text-btn" data-action="pattern-latest" ${state.patternEnd===lastCompletedMonth()?'disabled':''}>Latest</button></div></div>`;
  if(!p)return controls+'<section class="card empty"><h2>Loading recorded spending…</h2></section>';
  const span=monthLabel(p.start_month)+' – '+monthLabel(p.end_month),n=p.recorded_months;
  if(!n)return controls+`<section class="card empty"><h2>No recorded activity in this period.</h2><p>${esc(span)} · ${esc(ownerLabel(state.owner))}. Choose another period or import account history.</p></section>`;
  const averageLabel=n+' recorded month'+(n===1?'':'s');
  const metric=(label,value,detail,cls='')=>`<div class="metric ${cls}"><div class="metric-label">${label}</div><div class="metric-value money">${dollars(value)}</div><div class="metric-foot">${detail}</div></div>`;
  const categoryRows=p.categories.filter(c=>c.total!==0);
  const categoryGroups=FinancialBreakdown.spendingMix(categoryRows).groups.filter(g=>g.categories.length);
  const income=p.averages.income,spent=p.averages.spent,left=p.averages.surplus;
  const missing=p.missing_months.length;
  return `${controls}<div class="patterns-period"><strong>${esc(span)}</strong><span>${averageLabel}${missing?' · '+missing+' without records excluded':''} · current month excluded</span></div><div class="metric-grid">${metric('Average income / month',income,'Recorded income across '+averageLabel)}${metric('Average spending / month',spent,'Needs, wants, and uncategorized spending')}${metric('Average left / month',left,'Income minus spending · no cap',left<0?'metric-shortfall':'metric-accent')}${metric('Net saved / month',p.savings?.average,'Recorded savings and investment movements')}</div>
  <p class="patterns-context">Observed averages, rounded to cents, describe the imported history.${p.uncategorized_total?' '+dollars(p.uncategorized_total)+' remains uncategorized but is already included in spending.':''}${missing?' Months without records are omitted from the average, rather than treated as zero.':''}</p>
  <div class="patterns-grid"><section class="card pattern-spending-card"><div class="card-heading pattern-chart-heading"><h2>${state.patternIncludeSavings?'Spending & savings':'Where spending went'}</h2><div class="pattern-chart-actions"><label class="pattern-savings-toggle"><input id="pattern-include-savings" type="checkbox" data-change="pattern-include-savings" ${state.patternIncludeSavings?'checked':''}>Include savings</label><button class="text-btn" data-action="pattern-transactions">Transactions ${icon('right',12)}</button></div></div>${patternSpendingPie(categoryRows,p.averages,n,p.savings)}<div class="pattern-table-head"><span>Category</span><span>Total</span><span>Per month</span></div><div class="pattern-categories">${categoryGroups.map(group=>`<section class="pattern-category-group ${group.id}" aria-label="${group.name} categories"><button class="pattern-bucket-total" data-action="pattern-bucket" data-bucket="${group.id}"><span><i class="dot" style="color:${COLORS[group.id]}"></i>${group.name} ${icon('right',12)}</span><span class="money">${dollars(group.total)}</span><strong class="money">${dollars(p.averages[group.id])}</strong></button>${group.categories.map(c=>`<button class="pattern-category" data-action="pattern-category" data-category="${esc(c.id)}"><span><i class="dot" style="color:${patternCategoryColor(c.id)}"></i>${esc(c.name)}</span><span class="money">${dollars(c.total)}</span><strong class="money">${dollars(c.average)}</strong></button>`).join('')}</section>`).join('')||'<p class="help">No spending recorded.</p>'}</div><p class="help">Per-month amounts use the same ${averageLabel}. Refunds and linked reimbursements reduce net cost.</p></section>
  <section class="card"><div class="card-heading"><h2>What changed in ${esc(dateLabel(p.end_month+'-01',{month:'long'}))}</h2></div><p class="card-subtitle">Compared with the average of ${p.comparison_months} earlier recorded month${p.comparison_months===1?'':'s'} in this window.</p>${p.changes.length?`<div class="pattern-changes">${p.changes.map(c=>`<button data-action="pattern-change" data-category="${esc(c.id)}"><span class="grow"><strong>${esc(c.name)}</strong><small>${dollars(c.latest)} in ${esc(dateLabel(p.end_month+'-01',{month:'short'}))} · previously ${dollars(c.prior_average)}/month</small></span><span class="change-amount money ${c.change>0?'negative':'positive'}">${c.change>0?'+':'−'}${dollars(Math.abs(c.change))}<small>${c.change>0?'more':'less'}</small></span>${icon('right',12)}</button>`).join('')}</div>`:`<p class="attention-clear">${p.comparison_months?'No category changes to compare, or no records in the final month.':'Import another month to compare changes.'}</p>`}<p class="help">These changes describe spending, including net refunds. Categories marked as suggestions may still need correction.</p></section></div>
  ${patternSavings(p)}${incomeBreakdown(p.totals,true)}<section class="card patterns-months"><div class="card-heading"><h2>The months behind the average</h2><span class="muted small">Actual posted months</span></div><div class="table-wrap cashflow-history"><table class="table"><thead><tr><th>Month</th><th>Income</th><th>Spending</th><th>Left for savings</th><th>Net to savings</th></tr></thead><tbody>${p.monthly.map(m=>`<tr><td><button class="text-btn" data-action="pattern-month" data-month="${m.month}">${esc(dateLabel(m.month+'-01',{month:'short',year:'numeric'}))}</button></td>${p.missing_months.includes(m.month)?'<td colspan="4" class="muted">No records · excluded from average</td>':`<td class="money">${dollars(m.income)}</td><td class="money">${dollars(m.spent)}</td><td class="money ${m.surplus<0?'negative':'positive'}">${dollars(m.surplus)}</td><td class="money ${m.imported_savings<0?'negative':'positive'}">${dollars(m.imported_savings)}</td>`}</tr>`).join('')}</tbody></table></div><p class="help">Net to savings uses recorded account movements. Moving money between savings and investments changes its destination; it is excluded from spending.</p></section>
  <section class="card patterns-projects"><div class="card-heading"><h2>Trips & projects across months</h2><button class="text-btn" data-action="nav" data-page="groups">All groups ${icon('right',12)}</button></div>${p.groups.length?`<div class="project-summaries">${p.groups.map(g=>`<button data-action="view-group" data-id="${g.id}"><span><strong>${esc(g.name)}</strong><small>${esc(dateLabel(g.first_date,{month:'short',year:'numeric'}))} – ${esc(dateLabel(g.last_date,{month:'short',year:'numeric'}))} · ${g.count} purchases<br>${dollars(g.period_net)} falls in this selected period</small></span><span><strong class="money">${dollars(g.net)}</strong><small>whole group</small></span></button>`).join('')}</div><p class="help">These are additional views of the same expenses, already included above. Groups can overlap; their totals are not added to spending again.</p>`:`<p class="card-subtitle">Group a trip’s flights, hotels, meals, and other purchases to see what it actually cost, even when you paid across several months.</p><button class="text-btn" data-action="nav" data-page="groups">Organize past expenses ${icon('right',12)}</button>`}</section>
  <details class="card patterns-coverage"><summary>Data behind these averages</summary><p class="help">Activity dates do not establish complete statement coverage. Accounts may start at different dates, so the average describes the records imported so far.</p><div class="coverage-grid">${p.coverage.map(a=>`<div class="coverage-item"><span><strong>${esc(a.name)}</strong><small>${a.first_date?dateLabel(a.first_date,{month:'short',day:'numeric',year:'numeric'})+' – '+dateLabel(a.last_date,{month:'short',day:'numeric',year:'numeric'}):'No imported activity'}</small></span></div>`).join('')}</div></details>`;
}

function categoryIcon(name){const n=name.toLowerCase();if(n.includes('housing'))return 'home';if(n.includes('dining')||n.includes('coffee'))return 'coffee';if(n.includes('travel')||n.includes('transport'))return 'plane';if(n.includes('health')||n.includes('personal'))return 'heart';if(n.includes('grocer')||n.includes('shopping'))return 'bag';return 'wallet';}
function transferRouteHTML(flow){
  const endpoint=(label,account)=>`<span class="transfer-endpoint"><span class="transfer-endpoint-label">${label}</span><span title="${esc(account.account_name)}">${esc(TransactionFlows.accountLabel(account))}<small>${esc(ownerLabel(account.account_owner||account.owner))}</small></span></span>`;
  return `<span class="transfer-route">${endpoint('From',flow.from)}${endpoint('To',flow.to)}</span>`;
}

function transferExplanation(t){
  const flow=TransactionFlows.transfer(t,state.data.transactions);if(!flow)return '';
  return `<section class="transfer-explanation"><div class="transfer-explanation-heading"><strong>${flow.label}</strong><span>${flow.direction==='in'?'Into':flow.direction==='out'?'Out of':'In'} ${esc(t.account_name)}</span></div>${flow.matched?`${transferRouteHTML(flow)}<p>These are two records of one move. Income, spending, and left for savings are unchanged.</p><p>${flow.savingsChange?`Actual net savings activity: <strong>${flow.savingsChange>0?'+':'−'}${dollars(Math.abs(flow.savingsChange))}</strong>, counted once.`:'Actual net savings activity is unchanged.'}</p>`:flow.externalName?`<p>${flow.direction==='out'?'To':'From'} <strong>${esc(flow.externalName)}</strong>. This savings movement is excluded from spending. The destination is identified from the bank description; its account statement has not been imported.</p>`:'<p>The other account has not been matched. The bank’s original description is available below.</p>'}</section>`;
}

function transactionTable(transactions, selectable=true, groups=null){
  if(!selectable)transactions=TableSelection.sort(transactions,state.sortMode);
  if(!transactions.length)return `<div class="card empty"><div class="empty-icon">${icon('arrows',25)}</div><h2>No transactions here yet.</h2><p>${state.data.transactions.length?'Try a different month or clear your filters.':'Import a CSV to start bringing your money into focus.'}</p><button class="btn" data-action="${state.data.transactions.length?'clear-filters':'nav'}" data-page="imports">${state.data.transactions.length?'Clear filters':'Import a CSV'}</button></div>`;
  const sortHeader=(label,key,cls='')=>{
    const active=state.sortMode.startsWith(key+'-'),ascending=state.sortMode===key+'-asc';
    return `<th class="${cls}" aria-sort="${active?(ascending?'ascending':'descending'):'none'}"><button class="table-sort-button ${active?'active':''}" data-action="sort-table" data-sort="${key}" aria-label="Sort by ${label.toLowerCase()}${active?', '+(ascending?'ascending':'descending'):''}" title="Click to sort by ${label.toLowerCase()}">${label}<span class="table-sort-arrow ${ascending?'ascending':''}">${icon(active?'down':'arrows',12)}</span></button></th>`;
  };
  const header=`<thead><tr>${selectable?'<th class="check-cell"><label class="transaction-select-target" title="Select transactions on this page"><input type="checkbox" data-change="select-page" aria-label="Select transactions on this page" '+(transactions.every(t=>state.selected.has(t.id))?'checked':'')+'></label></th>':''}<th>Transaction</th>${sortHeader('Date','date','hide-mobile')}<th>Category / flow</th>${state.showGroups?'<th class="group-column">Group</th>':''}<th class="hide-mobile account-column">Account</th>${sortHeader('Amount','amount','amount-sort-header')}<th></th></tr></thead>`;
  const renderRow=t=>{

    const flow=TransactionFlows.transfer(t,state.data.transactions);
    const cls=flow?'transfer':t.type==='income'?'income':t.bucket||'';
    const annotation=t.tags.join(' · ');
    const subtitle=t.duplicate_state==='pending'?'Possible duplicate · not counted':t.duplicate_state==='excluded'?'Excluded duplicate':
      flow?[flow.matched?'Matched transfer':flow.externalName?`${flow.label} · ${flow.direction==='out'?'To':'From'} ${flow.externalName}`:`${flow.label} · other account not matched`,annotation].filter(Boolean).join(' · '):annotation||TYPE_NAMES[t.type]||t.type;
    const badge=flow?flow.label:t.allocations.length?'Split purchase':t.type==='income'?(t.income_source==='unclassified'?'Income':state.data.income_sources[t.income_source]):t.type==='reimbursement'?'Reimbursement':t.category_name||'Uncategorized';
    const badgeClass=flow||t.allocations.length?'grey':t.category_name?t.bucket:'warning';
    return `<tr class="${t.duplicate_state==='pending'?'pending':t.duplicate_state==='excluded'?'excluded':''}">
      ${selectable?`<td class="check-cell"><label class="transaction-select-target" title="Select transaction · Shift-click to select a range"><input type="checkbox" data-change="select-tx" data-id="${t.id}" aria-label="Select ${esc(t.merchant)}" ${state.selected.has(t.id)?'checked':''}></label></td>`:''}
      <td><button class="text-btn transaction-merchant" data-action="edit-tx" data-id="${t.id}"><span class="merchant-cell"><span class="merchant-avatar ${cls}">${flow?icon('arrows',14):t.type==='income'?icon('income',14):esc(t.merchant.charAt(0).toUpperCase())}</span><span>${flow?.matched?transferRouteHTML(flow):`<span class="merchant-title" style="display:block">${esc(t.merchant)}</span>`}<span class="merchant-subtitle" style="display:block">${esc(t.type==='income'?[subtitle,state.data.income_sources[t.income_source],state.data.income_frequencies[t.income_frequency]].join(' · '):subtitle)}${t.expected_reimbursement?' · '+(t.reimbursed>=Math.abs(t.amount)?'Reimbursed':t.reimbursed?'Partly reimbursed':'Reimbursement expected'):''}</span></span></span></button></td>
      <td class="date-cell hide-mobile">${dateLabel(t.date)}</td>
      <td><button class="category-btn" data-action="edit-tx" data-id="${t.id}"><span class="pill ${badgeClass}">${esc(badge)}${t.review_reason&&t.duplicate_state!=='pending'?`<span class="dot" style="width:4px;height:4px" title="${esc(t.review_reason)}"></span>`:''}</span></button></td>
      ${state.showGroups?`<td class="group-column">${t.group_ids.length?`<div class="transaction-groups">${t.group_ids.map(id=>`<span class="transaction-group">${esc(groupName(id)||'Unknown group')}</span>`).join('')}</div>`:'<span class="muted" aria-label="No group">—</span>'}</td>`:''}
      <td class="hide-mobile muted account-column">${esc(t.account_name)}<div class="owner-badge">${esc(ownerLabel(t.owner))}</div></td>
      <td class="amount-cell money ${flow?'muted':t.amount>0?'positive':''}" ${flow?`title="${flow.direction==='in'?'Into':flow.direction==='out'?'Out of':'In'} ${esc(t.account_name)}"`:''}>${t.amount>0?'+':''}${dollars(t.amount)}<span class="row-account-context">${esc(TransactionFlows.accountLabel(t))}<small>${esc(ownerLabel(t.owner))}</small></span></td>
      <td class="row-action"><button class="icon-btn" data-action="edit-tx" data-id="${t.id}" aria-label="Edit ${esc(t.merchant)}">${icon('right',13)}</button></td></tr>`;
  };
  const body=groups?groups.map((group,index)=>{
    const open=state.expandedTableGroups.has(group.id),selected=group.rows.filter(tx=>state.selected.has(tx.id)).length;
    const dateRange=dateLabel(group.firstDate,{month:'short',day:'numeric',year:'numeric'})+(group.firstDate!==group.lastDate?' – '+dateLabel(group.lastDate,{month:'short',day:'numeric',year:'numeric'}):'');
    return `<tbody class="table-group-parent"><tr><td class="check-cell"><label class="transaction-select-target" title="Select every transaction in this group"><input type="checkbox" data-change="select-table-group" data-group-key="${esc(group.id)}" aria-label="Select all ${group.rows.length} transactions in ${esc(group.name)}" ${selected===group.rows.length?'checked':selected?'data-table-mixed="true"':''}></label></td><td class="table-group-main" colspan="${4+(state.showGroups?1:0)}"><button class="table-group-toggle" data-action="toggle-table-group" data-group-key="${esc(group.id)}" aria-expanded="${open}" aria-controls="table-group-children-${index}"><span class="table-group-chevron ${open?'expanded':''}">${icon('right',14)}</span><span class="table-group-title"><strong><span class="table-group-count">${group.rows.length}×</span> ${esc(group.name)}</strong><small>${esc(dateRange)} · ${selected?selected+' selected · ':''}${open?'Collapse':'Expand'} transactions</small></span></button></td><td class="amount-cell money ${group.amount>0?'positive':''}" title="Sum of original statement amounts">${group.amount>0?'+':''}${dollars(group.amount)}</td><td></td></tr></tbody><tbody id="table-group-children-${index}" class="table-group-children" ${open?'':'hidden'}>${open?group.rows.map(renderRow).join(''):''}</tbody>`;
  }).join(''):`<tbody>${transactions.map(renderRow).join('')}</tbody>`;
  return `<div class="table-wrap"><table class="table">${header}${body}</table></div>`;

}

function renderFlowFilter(){
  const groups=TransactionFlows.groups(state.data.transactions),allIds=TransactionFlows.keys(groups);
  const checkbox=(id,label,ids,cls='')=>{
    const status=TransactionFlows.checkState(state.flowTypes,ids);
    return `<label class="flow-option ${cls}"><input type="checkbox" id="flow-${esc(id)}" data-change="flow-filter" data-flow="${esc(id)}" data-flow-state="${status}" aria-checked="${status==='mixed'?'mixed':status==='all'}" ${status==='all'?'checked':''}><span>${esc(label)}</span></label>`;
  };
  const label=TransactionFlows.summary(state.flowTypes,groups);
  return `<div class="flow-filter"><button class="flow-filter-trigger" id="flow-filter-trigger" data-action="toggle-flow-filter" aria-expanded="${state.flowMenuOpen}" aria-controls="flow-filter-panel" aria-label="Filter inflows and outflows: ${esc(label)}"><span>${esc(label)}</span>${icon('down',15)}</button>${state.flowMenuOpen?`<div class="flow-filter-panel" id="flow-filter-panel" role="group" aria-label="Transaction flows"><div class="flow-filter-options">${checkbox('all','All',allIds,'flow-all')}${groups.map(group=>`<fieldset class="flow-group"><legend class="sr-only">${esc(group.label)}</legend>${group.id==='zero'?'':checkbox(group.id,group.label,group.options.map(option=>option.id),'flow-group-heading')}<div class="flow-children">${group.options.map(option=>checkbox(option.id,option.label,[option.id])).join('')}</div></fieldset>`).join('')}</div><div class="flow-filter-footer"><button class="text-btn" data-action="clear-flow-filter">Clear selection</button><button class="btn small" data-action="close-flow-filter">Done</button></div></div>`:''}</div>`;
}

function closeFlowFilter(focus=false){
  state.flowMenuOpen=false;
  $('#flow-filter-panel')?.remove();
  const trigger=$('#flow-filter-trigger');
  trigger?.setAttribute('aria-expanded','false');
  if(focus)trigger?.focus();
}

function renderIncomeSourceFilter(){
  const choices=Object.entries(state.data.income_sources),ids=choices.map(([id])=>id),selection=TransactionFlows.incomeSelection(state.incomeSource);
  const all=TransactionFlows.checkState(selection,ids),label=all==='all'?'All income sources':selection.length===0?'No sources selected':selection.length===1?state.data.income_sources[selection[0]]||'1 source selected':selection.length+' sources selected';
  const checkbox=(id,text,keys)=>{
    const status=TransactionFlows.checkState(selection,keys);
    return `<label class="flow-option ${id==='all'?'flow-all':''}"><input type="checkbox" id="income-filter-${id}" data-change="income-source-filter" data-source="${esc(id)}" data-flow-state="${status}" aria-checked="${status==='mixed'?'mixed':status==='all'}" ${status==='all'?'checked':''}><span>${esc(text)}</span></label>`;
  };
  return `<div class="flow-filter income-source-filter"><button class="flow-filter-trigger" id="income-source-filter-trigger" data-action="toggle-income-source-filter" aria-expanded="${state.incomeSourceMenuOpen}" aria-controls="income-source-filter-panel" aria-label="Filter income sources: ${esc(label)}"><span>${esc(label)}</span>${icon('down',15)}</button>${state.incomeSourceMenuOpen?`<div class="flow-filter-panel" id="income-source-filter-panel" role="group" aria-label="Income sources"><div class="flow-filter-options">${checkbox('all','All income sources',ids)}${choices.map(([id,text])=>checkbox(id,text,[id])).join('')}</div><div class="flow-filter-footer"><button class="text-btn" data-action="clear-income-source-filter">Clear selection</button><button class="btn small" data-action="close-income-source-filter">Done</button></div></div>`:''}</div>`;
}
function closeIncomeSourceFilter(focus=false){
  state.incomeSourceMenuOpen=false;$('#income-source-filter-panel')?.remove();
  const trigger=$('#income-source-filter-trigger');trigger?.setAttribute('aria-expanded','false');if(focus)trigger?.focus({preventScroll:true});
}

function filteredTransactions(){
  const q=state.search.toLowerCase().replace(/\s+/g,' ').trim();
  return state.data.transactions.filter(t=>
    matchesOwner(t)&&(state.allTime||t.date.startsWith(state.month))&&(!state.dateFrom||t.date>=state.dateFrom)&&(!state.dateTo||t.date<=state.dateTo)&&
    (state.showExcluded||t.duplicate_state!=='excluded')&&TransactionFlows.matchesReimbursement(t,state.reimbursementFilter)&&
    (!state.savingsDestination||(t.savings_parts||[]).some(part=>state.savingsDestination==='all'||part.destination_id===state.savingsDestination))&&
    (!q||[t.merchant,t.description,t.note,t.cardholder||'',t.tags.join(' '),...t.group_ids.map(groupName)].some(v=>v.toLowerCase().replace(/\s+/g,' ').includes(q)))&&
    (!state.cardholder||t.cardholder===state.cardholder)&&(!state.account||t.account_id===state.account)&&TransactionFlows.matches(t,state.flowTypes)&&TransactionFlows.matchesIncomeSource(t,state.incomeSource)&&(!state.incomeFrequency||(t.type==='income'&&t.income_frequency===state.incomeFrequency))&&
    (!state.bucket||(state.bucket==='savings'?(['savings','investment'].includes(t.account_kind)||t.type.startsWith('savings')):(['expense','refund'].includes(t.type)&&(t.bucket===state.bucket||t.allocations.some(a=>a.bucket===state.bucket)))))&&
    (!state.category||(['expense','refund'].includes(t.type)&&(state.category==='uncategorized'?!t.category_id&&!t.allocations.length:t.category_id===state.category||t.allocations.some(a=>a.category_id===state.category))))&&
    (!state.group||t.group_ids.includes(state.group))&&(!state.tag||t.tags.includes(state.tag)));
}

function savingsDestinationLabel(id){
  if(id==='all')return 'Savings & investment movements';
  const part=state.data.transactions.flatMap(t=>t.savings_parts||[]).find(p=>p.destination_id===id);
  return part?part.destination_name+' · '+ownerLabel(part.destination_owner):'Savings destination';
}

function currentTransactionPage(){return TableSelection.page(filteredTransactions(),{sortMode:state.sortMode,groupMode:state.groupMode,page:state.tablePage,incomeSources:state.data.income_sources});}
function setTableSort(mode){
  if(!TableSelection.sortModes.includes(mode))return;
  state.sortMode=mode;state.tablePage=0;selectionAnchor=null;localStorage.setItem('balance-table-sort',mode);renderApp();
}
function tablePagination({total,page,size,label,action='table',unit='transactions',suffix='',extra='',position='bottom'}){
  if(position==='top'&&total<=size)return '';
  const start=page*size,pages=Math.ceil(total/size);
  return `<nav class="table-footer table-pagination-${position}" aria-label="${esc(label)} pagination ${position}"><span>${total?`${start+1}–${Math.min(start+size,total)} of ${number(total)}`:'0'} ${esc(unit)}${esc(suffix)}</span><div class="row">${extra}${pages>1?`<div class="pagination"><button type="button" class="icon-btn" data-action="${action}-prev" aria-label="Previous page" ${page===0?'disabled':''}>${icon('left',13)}</button><span>${page+1} / ${pages}</span><button type="button" class="icon-btn" data-action="${action}-next" aria-label="Next page" ${page+1>=pages?'disabled':''}>${icon('right',13)}</button></div>`:''}</div></nav>`;
}

function transactionAmountSummary(rows){
  const totals=rows.reduce((sum,tx)=>{if(tx.amount>0)sum.inflows+=tx.amount;else sum.outflows+=tx.amount;return sum;},{inflows:0,outflows:0});
  const signed=amount=>(amount>0?'+':'')+dollars(amount);
  return `<section class="transaction-amount-summary" aria-label="Transaction amount totals"><div class="transaction-total-scope"><strong>${number(rows.length)} matching transaction${rows.length===1?'':'s'}</strong><span>All matching pages · original amounts</span></div><dl><div><dt>Inflows</dt><dd class="money">${signed(totals.inflows)}</dd></div><div><dt>Outflows</dt><dd class="money">${dollars(totals.outflows)}</dd></div><div class="transaction-net-total"><dt>Net total</dt><dd class="money">${signed(totals.inflows+totals.outflows)}</dd></div></dl></section>`;
}
function renderTransactions(){
  const all=filteredTransactions();
  const selectedAmount=state.data.transactions.filter(tx=>state.selected.has(tx.id)).reduce((sum,tx)=>sum+tx.amount,0);
  const tablePage=currentTransactionPage();state.tablePage=tablePage.page;
  const page=tablePage.rows,tags=[...new Set(state.data.transactions.flatMap(t=>t.tags))].sort();
  const pagination={total:tablePage.total,page:state.tablePage,size:tablePage.size,label:'Transactions',unit:tablePage.groups?'groups':'transactions',suffix:(tablePage.groups?' · '+number(all.length)+' matching transactions':'')+(state.dateFrom?' · selected date range':state.allTime?' · all months':'')};
  const group=state.data.groups.find(g=>g.id===state.group);
  const cardholders=[...new Set(state.data.transactions.filter(matchesOwner).map(t=>t.cardholder).filter(Boolean))].sort();
  return `${group?`<section class="group-hero"><div><div class="eyebrow" style="color:#a293b4;margin-bottom:8px">THE WHOLE PICTURE · ALL MONTHS</div><h2>${esc(group.name)}</h2><p>${esc(group.note)}</p></div><div class="group-metrics"><div><small>Gross expenses</small><strong class="money">${dollars(group.gross)}</strong></div><div><small>Returned / reimbursed</small><strong class="money">${dollars(group.reimbursed)}</strong></div><div><small>Your net cost</small><strong class="money">${dollars(group.net)}</strong></div></div></section>`:''}
  <div class="toolbar"><div class="search-box">${icon('search',15)}<input id="transaction-search" placeholder="Search merchants, notes, tags…" aria-label="Search transactions" value="${esc(state.search)}" data-input="search"></div>
  <select class="filter-select" aria-label="Filter account" data-change="filter" data-key="account">${option('','All accounts',state.account)}${state.data.accounts.map(a=>option(a.id,a.name,state.account)).join('')}</select>
  ${cardholders.length>1?`<select class="filter-select" aria-label="Filter original cardholder" data-change="filter" data-key="cardholder">${option('','All cardholders',state.cardholder)}${cardholders.map(name=>option(name,name,state.cardholder)).join('')}</select>`:''}${renderFlowFilter()}
  <select class="filter-select" aria-label="Filter reimbursement status" data-change="filter" data-key="reimbursementFilter" title="Uses linked reimbursements received. Expected payments and refunds alone do not count as reimbursements.">${Object.entries(REIMBURSEMENT_FILTER_LABELS).map(([key,label])=>option(key,label,state.reimbursementFilter)).join('')}</select>
  <select class="filter-select" aria-label="Filter group" data-change="filter" data-key="group">${option('','All groups',state.group)}${state.data.groups.map(g=>option(g.id,g.name,state.group)).join('')}</select>
  ${tags.length?`<select class="filter-select tag-filter" aria-label="Filter tag" data-change="filter" data-key="tag">${option('','All tags',state.tag)}${tags.map(t=>option(t,t,state.tag)).join('')}</select>`:''}
  ${(state.incomeSourceMenuOpen||state.incomeSource||state.incomeFrequency||(state.flowTypes?.length&&state.flowTypes.every(id=>id==='in:income')))?`${renderIncomeSourceFilter()}<select class="filter-select" aria-label="Filter income timing" data-change="filter" data-key="incomeFrequency">${option('','All income timings',state.incomeFrequency)}${Object.entries(state.data.income_frequencies).map(([key,label])=>option(key,label,state.incomeFrequency)).join('')}</select>`:''}
  ${viewSettings()}
  </div>
  ${state.dateFrom?`<div style="margin-bottom:15px"><button class="filter-chip" data-action="clear-date-range">${esc(state.dateFrom)} – ${esc(state.dateTo)} ${icon('close',11)}</button></div>`:''}
  ${state.savingsDestination?`<div style="margin-bottom:15px"><button class="filter-chip" data-action="clear-savings-destination">${esc(savingsDestinationLabel(state.savingsDestination))} ${icon('close',11)}</button></div>`:''}
  ${state.bucket||state.category?`<div style="margin-bottom:15px"><button class="filter-chip" data-action="clear-bucket">${esc(state.category==='uncategorized'?'Uncategorized':state.data.categories.find(c=>c.id===state.category)?.name||state.bucket)} ${icon('close',11)}</button></div>`:''}
  ${transactionAmountSummary(all)}
  ${tablePage.groups?`<p class="table-group-note">Grouped by ${state.groupMode==='category'?'category / income source':'merchant / payee'} · parent totals sum original statement amounts across all matching entries. ${state.groupMode==='category'?'Purchases split across categories stay together under Split purchases.':''}</p>`:''}
  ${tablePagination({...pagination,position:'top'})}${transactionTable(page,true,tablePage.groups)}
  <div class="bulk-bar ${state.selected.size?'has-selection':''}" role="group" aria-label="Selected transaction actions"><strong aria-live="polite">${state.selected.size} selected</strong><span class="selection-amount-total">Net <b class="money">${selectedAmount>0?'+':''}${dollars(selectedAmount)}</b></span><button class="btn small" data-action="bulk-category" ${state.selected.size?'':'disabled'}>Set category</button><button class="btn small" data-action="bulk-group" ${state.selected.size?'':'disabled'}>Add to group</button><button class="btn small" data-action="bulk-tag" ${state.selected.size?'':'disabled'}>Add a tag</button><button class="btn small" data-action="bulk-income" ${state.selected.size&&[...state.selected].every(id=>state.data.transactions.find(tx=>tx.id===id)?.type==='income')?'':'disabled'} title="Select only income transactions to set income details">Set income details</button><button class="btn small" data-action="bulk-reviewed" ${state.selected.size?'':'disabled'}>Mark reviewed</button><button class="text-btn" data-action="clear-selection" ${state.selected.size?'':'disabled'}>Clear</button></div>
  ${tablePagination({...pagination,extra:`<button class="text-btn" data-action="export">${icon('download',12)} Export all</button>`})}
  <p class="data-integrity">Category dots indicate suggestions to review. Possible duplicates don’t count in reports until kept. A transfer stays in the ledger but doesn’t count as spending.</p>`;
}

function simplefinCard(){
  const bridge=state.data.simplefin;
  if(!bridge)return '';
  const status=bridge.last_result;
  const accountFields=bridge.accounts.map((remote,index)=>{
    const link=bridge.links[remote.id];
    const local=link&&state.data.accounts.find(account=>account.id===link.account_id);
    const name=[remote.name,remote.institution].filter(Boolean).join(' · ');
    return `<div class="field"><label for="simplefin-account-${index}">${esc(name)}</label>${local
      ? `<p class="help">Linked to ${esc(local.name)}${link.after?' · starts after '+dateLabel(link.after):''}</p>`
      : remote.currency!=='USD'?`<p class="help">${esc(remote.currency||'Unknown currency')} account · only USD can sync</p>`
      : `<select id="simplefin-account-${index}" name="${esc(remote.id)}">${option('','Skip this account','')}${state.data.accounts.map(account=>option(account.id,account.name+' · '+ownerLabel(account.owner),'')).join('')}</select>`}</div>`;
  }).join('');
  return `<section class="card simplefin-card"><div class="card-heading"><h2>SimpleFIN Bridge${bridge.connected?'':' (optional)'}</h2>${bridge.connected?'<span class="pill needs">Connected</span>':''}</div>
    ${bridge.connected?`<p class="card-subtitle">Link each Bridge account to its matching local account. For accounts with history, the first sync starts after the latest transaction already in Gregular Ledger.</p>
    ${bridge.messages.map(message=>`<p class="notice warning">${esc(message)}</p>`).join('')}
    ${status?`<p class="help">Last sync ${esc(new Date(bridge.last_sync).toLocaleString())} · ${status.accounts} accounts · ${status.added} new · ${status.skipped} already seen${status.matched?` · ${status.matched} matched to CSV`:''} · ${status.pending} held for review.${status.errors?` ${status.errors} invalid rows skipped.`:''}${status.changed?` SimpleFIN changed ${status.changed} previously seen entries. Check these against your statement.`:''}</p>`:''}
    ${accountFields||Object.keys(bridge.links).length?`<form id="simplefin-sync-form" class="simplefin-form"><div class="simplefin-accounts">${accountFields}</div><div class="row"><button class="btn primary" type="submit">Sync transactions</button><button class="text-btn" data-action="new-account" type="button">${icon('plus',12)} Add a local account</button></div></form>`:''}
    <form id="simplefin-discover-form" class="simplefin-form"><button class="btn" type="submit">${bridge.accounts.length?'Refresh account list':'Find Bridge accounts'}</button></form>`:
    `<p class="card-subtitle">Connect SimpleFIN to sync posted transactions.</p><form id="simplefin-connect-form" class="simplefin-form"><div class="field"><label for="simplefin-token">Setup token</label><input id="simplefin-token" type="password" name="token" autocomplete="off" maxlength="4096" required></div><button class="btn" type="submit">Connect SimpleFIN</button></form>`}
  </section>`;
}

function renderImports(){
  if(state.draft)return renderImportPreview();
  const bridgeConnected=state.data.simplefin?.connected;
  return `${state.importResult?`<div class="import-results">${icon('check',25)}<div class="grow"><h2>Import complete</h2><p>${state.importResult.added} new transactions · ${state.importResult.skipped} skipped · ${state.importResult.pending} duplicate matches to review${state.importResult.errors?` · ${state.importResult.errors} invalid rows skipped`:''}.</p></div><button class="btn" data-action="all-transactions">View transactions ${icon('right',12)}</button></div>`:''}
  ${bridgeConnected?simplefinCard():''}<div class="import-layout"><div><section class="card"><div class="card-heading"><h2>Import CSVs</h2></div><p class="card-subtitle">Original CSVs are saved unchanged. Your edits live in the tracker.</p>
  ${state.demo?'<div class="notice warning" style="margin:20px 0">This is the sample workspace. Switch to your own data before importing financial files. <button class="text-btn" data-action="demo">Use my data →</button></div>':''}
  <div class="upload-fields"><div class="field"><label for="import-account">Which account are these from?</label><select id="import-account" data-change="import-account">${option('','Choose an account',state.importAccount)}${state.data.accounts.map(a=>option(a.id,a.name,state.importAccount)).join('')}</select><button class="text-btn" data-action="new-account" style="justify-self:start">${icon('plus',12)} Add an account</button></div><div class="field"><label for="import-provider">CSV format</label><select id="import-provider" data-change="import-provider">${option('auto','Detect from the file',state.importProvider)}${Object.entries(PROVIDERS).map(([k,v])=>option(k,v,state.importProvider)).join('')}</select><p class="help">You can adjust column mapping and amount signs before saving.</p></div></div>
  <div id="dropzone" class="dropzone"><div class="drop-icon">${icon('upload',24)}</div><h3>Drop your CSVs here</h3><p>Apple Card, Capital One, AmEx, Chase, or your bank.</p><button class="btn primary" data-action="browse-files" ${state.demo?'disabled':''}>${icon('plus',13)} Choose files</button><input type="file" id="csv-files" accept=".csv,text/csv" multiple hidden ${state.demo?'disabled':''}><p class="file-note">CSV files · up to 8 MB each · USD accounts</p></div>
  ${state.files.length?`<div class="file-queue">${state.files.map((f,i)=>`<div class="file-item">${icon('file',17)}<div class="grow"><strong>${esc(f.name)}</strong><small>${(f.size/1024).toFixed(1)} KB${i===0?' · next to preview':''}</small></div><button class="icon-btn" data-action="remove-file" data-index="${i}" aria-label="Remove ${esc(f.name)}">${icon('close',13)}</button></div>`).join('')}</div><div class="import-actions"><span class="muted small grow">${state.files.length} file${state.files.length===1?'':'s'} queued · review one at a time</span><button class="btn primary" data-action="preview-import" ${state.importBusy?'disabled':''}>${state.importBusy?'<span class="spinner"></span> Reading CSV…':'Preview import '+icon('right',13)}</button></div>`:''}
  </section>${importHistory()}</div><aside class="stack"><section class="card"><h3>Supported formats</h3><div class="format-list">${[['◉','Apple Card','Wallet and web CSV exports'],['C1','Capital One cards','Debit / credit columns'],['C1','Capital One bank accounts','Checking, savings, and shared savings'],['AMEX','American Express','Charges and credit amounts'],['CH','Chase','Post dates and signed amounts'],['↔','Checking & savings','Flexible column mapping']].map(([logo,name,sub])=>`<div class="format-item"><span class="format-logo">${logo}</span><div>${name}<small>${sub}</small></div></div>`).join('')}</div><div class="notice">${icon('shield',13)} CSV imports run entirely on this device.</div></section><section class="card"><h3>Duplicate handling</h3><p class="card-subtitle" style="margin-top:12px">Identical files are skipped. Overlapping rows are compared by account, dates, amount, and description. Without a bank transaction ID, matches are held for your decision.</p><p class="card-subtitle" style="margin-top:12px">Two real purchases can look identical. Review a match once, or explicitly skip exact matches together.</p></section>${bridgeConnected?'':simplefinCard()}</aside></div>`;
}

function importHistory(){return `<section class="card history-list"><div class="card-heading"><h2 style="font-size:16px">Import history</h2><button class="text-btn" data-action="reconcile">${icon('arrows',12)} Match transfers</button><span class="muted small">${state.data.imports.length} files</span></div>${state.data.imports.length?state.data.imports.map(i=>`<div class="history-card"><span class="merchant-avatar">${icon('file',15)}</span><div class="grow"><strong>${esc(i.filename)}</strong><p>${esc(i.account_name)} · ${new Date(i.imported_at).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})}<br>${i.added} new · ${i.skipped} skipped · ${i.pending} held for review${i.errors?` · ${i.errors} invalid rows`:''}</p></div><span class="pill grey">${esc(i.provider==='simplefin'?'SimpleFIN':PROVIDERS[i.provider]||i.provider)}</span></div>`).join(''):'<p class="card-subtitle" style="padding-top:18px">Your imported files and results will appear here.</p>'}</section>`;}

function renderImportPreview(){
  const d=state.draft, plan=d.plan||[],counts={add:0,skip:0,review:0};
  plan.forEach(r=>counts[r.decision]++);
  state.previewPage=Math.min(state.previewPage,Math.max(0,Math.ceil(plan.length/40)-1));
  const start=state.previewPage*40,page=plan.slice(start,start+40);
  const pagination={total:plan.length,page:state.previewPage,size:40,label:'Import preview',action:'preview',unit:'valid rows'};
  return `<button class="text-btn" data-action="cancel-preview" style="margin-bottom:17px">${icon('left',12)} Back to files</button><section class="card"><div class="card-heading"><h2>${d.needs_mapping?'Let’s line up the columns.':'Review import'}</h2><span class="pill grey">${esc(PROVIDERS[d.provider]||d.provider)}</span></div><p class="card-subtitle">${esc(d.filename||state.files[0]?.name||'')} · ${esc(state.data.accounts.find(a=>a.id===state.importAccount)?.name||'')}</p>
  <details ${d.needs_mapping?'open':''} style="margin-top:22px"><summary class="text-btn">${icon('rules',13)} Column mapping & amount signs</summary><form id="mapping-form" style="margin-top:18px"><div class="mapping-grid">${[['date','Posted date'],['transaction_date','Transaction date (optional)'],['description','Description / payee'],['merchant','Merchant (optional)'],['amount','Signed amount'],['debit','Debit / withdrawal'],['credit','Credit / deposit'],['type','Type (optional)'],['source_id','Transaction ID (optional)'],['category','Bank category (optional)']].map(([k,label])=>`<div class="field"><label for="map-${k}">${label}</label><select id="map-${k}" name="${k}">${option('','Not in file',d.mapping?.[k])}${d.headers.map(h=>option(h,h,d.mapping?.[k])).join('')}</select></div>`).join('')}<div class="field"><label for="amount-sign">For a single amount column, positive means…</label><select id="amount-sign" name="amount_sign">${option('incoming','Money coming in (typical bank CSV)',d.amount_sign||'incoming')}${option('outgoing','Charges / spending (typical AmEx CSV)',d.amount_sign)}</select><p class="help">Debit / credit columns take precedence. Check the signs below: purchases should be negative, incoming money positive.</p></div></div><button class="btn" type="submit">Rebuild preview ${icon('right',12)}</button></form></details>
  ${d.needs_mapping?'<div class="notice warning" style="margin-top:20px">Choose a posted date, description, and either an amount column or debit / credit columns. Then rebuild the preview.</div>':`<div class="preview-summary"><div class="preview-stat"><strong>${counts.add}</strong> new</div><div class="preview-stat"><strong>${counts.skip}</strong> skip</div><div class="preview-stat warn"><strong>${counts.review}</strong> held for review</div>${d.errors.length?`<div class="preview-stat warn"><strong>${d.errors.length}</strong> invalid rows</div>`:''}</div>
  ${plan.some(r=>r.status==='exact_match')?`<div class="notice warning" style="margin-bottom:16px">Rows without a bank ID can match genuine repeat purchases. They’ll stay out of reports until you decide.<div class="row" style="margin-top:10px;flex-wrap:wrap"><button class="btn small" data-action="skip-exact">Use existing for all exact matches</button><span class="small">Or choose a decision for each row below.</span></div></div>`:''}
  ${plan.length?`${tablePagination({...pagination,position:'top'})}<div class="table-wrap"><table class="table"><thead><tr><th>CSV row / date</th><th>Description</th><th style="text-align:right">Amount</th><th>Match</th><th>Decision</th></tr></thead><tbody>${page.map(r=>`<tr><td class="date-cell">${r.row} · ${dateLabel(r.date)}</td><td><span class="merchant-title">${esc(r.merchant)}</span><div class="merchant-subtitle">${esc(r.description)}</div>${r.candidate?`<div class="merchant-subtitle">Existing: ${esc(r.candidate.description)} · ${r.candidate.date}</div>`:''}</td><td class="amount-cell money ${r.amount>0?'positive':''}">${r.amount>0?'+':''}${dollars(r.amount)}</td><td><span class="pill ${['possible_duplicate','exact_match'].includes(r.status)?'warning':'grey'}">${({new:'New',exact_match:'Exact row match',source_match:'Bank ID match',already_imported:'File already imported',possible_duplicate:'Possible match'}[r.status])}</span></td><td>${['already_imported','source_match'].includes(r.status)?'<span class="muted">Skip</span>':`<select class="filter-select" style="max-width:160px" aria-label="Decision for row ${r.row}" data-change="import-decision" data-row="${r.row}">${option('add','Keep as new',r.decision)}${option('skip','Skip this row',r.decision)}${r.candidate_id?option('review','Review later',r.decision):''}</select>`}</td></tr>`).join('')}</tbody></table></div>${tablePagination(pagination)}`:'<div class="notice warning">No valid transactions were found. Check column mapping and row errors.</div>'}
  ${d.errors.length?`<details open style="margin-top:15px"><summary class="text-btn negative">${d.errors.length} rows could not be read</summary><ul class="error-list">${d.errors.map(e=>`<li>Row ${e.row}: ${esc(e.message)}</li>`).join('')}</ul></details><label class="check-row"><input type="checkbox" id="accept-errors">Import the valid rows and skip these invalid rows. I can correct and reimport the file later.</label>`:''}
  <div class="import-actions"><button class="btn" data-action="cancel-preview">Cancel</button><button class="btn primary" data-action="commit-import" ${!d.draft_id||state.importBusy?'disabled':''}>${state.importBusy?'<span class="spinner"></span> Importing…':`Confirm import · ${counts.add} new${counts.review?`, ${counts.review} to review`:''}`} ${icon('check',13)}</button></div>`}</section>`;
}

function renderGroups(){
  // The latest activity keeps advance bookings from putting a recent trip too early.
  const groups=[...state.data.groups].sort((a,b)=>(b.dates.at(-1)||'').localeCompare(a.dates.at(-1)||'')||a.name.localeCompare(b.name));
  return `${groups.length?`<p class="help" style="margin-bottom:16px">Most recent activity first</p><div class="groups-grid">${groups.map((g,i)=>`<button class="group-card" data-action="view-group" data-id="${g.id}"><span class="group-symbol">${icon(i%2?'home':'plane',21)}</span><h2>${esc(g.name)}</h2><p>${esc(g.note||'Expenses across any dates.')}</p><div class="group-total money">${dollars(g.net)}</div><div class="group-footer"><span>${g.count} expenses · ${g.reimbursed?dollars(g.reimbursed)+' returned':'your out-of-pocket cost'}</span>${icon('right',12)}</div>${g.dates.length?`<span class="small muted" style="font-size:9px;margin-top:10px">${dateLabel(g.dates[0],{month:'short',year:'numeric'})} – ${dateLabel(g.dates[g.dates.length-1],{month:'short',year:'numeric'})}</span>`:''}</button>`).join('')}</div><div class="notice" style="margin-top:24px">${icon('info',13)} Groups include expenses across every month: book a flight now, take the trip later. The monthly budget still uses each transaction’s posted date.</div>`:`<section class="card empty"><div class="empty-icon">${icon('plane',27)}</div><h2>No expense groups yet.</h2><p>Group flights, hotels, and purchases under a trip or project, across any dates. Refunds and reimbursements reduce the group total.</p><button class="btn primary" data-action="new-group">${icon('plus',14)} Create your first group</button></section>`}`;}

function reviewMonthOverview(transactions){
  const months=new Map(),years=new Map();
  for(const tx of transactions){
    if(tx.duplicate_state==='excluded')continue;
    const month=tx.date.slice(0,7),year=month.slice(0,4);
    if(!months.has(month))months.set(month,{attention:0,suggestions:0,activity:0});
    if(!years.has(year))years.set(year,0);
    const counts=months.get(month);counts.activity++;
    if(tx.review_reason){counts[tx.review_reason==='Confirm category'?'suggestions':'attention']++;years.set(year,years.get(year)+1);}
  }
  const selectedYear=state.month.slice(0,4);
  if(!years.has(selectedYear))years.set(selectedYear,0);
  if(!state.reviewYear||!years.has(state.reviewYear))state.reviewYear=selectedYear;
  const total=[...years.values()].reduce((sum,count)=>sum+count,0);
  const attention=[...months.values()].reduce((sum,month)=>sum+month.attention,0);
  return `<section class="card review-month-overview" aria-label="Review by month"><div class="review-month-heading"><div><h2>Review by month</h2><p>${number(attention)} need attention · ${number(total-attention)} category suggestions across all months</p></div><button class="btn small ${state.reviewAllTime?'primary':''}" data-action="review-all-months" aria-pressed="${state.reviewAllTime}">All months <span>${number(total)}</span></button></div>
  <div class="review-years" role="group" aria-label="Review year">${[...years].sort(([a],[b])=>b.localeCompare(a)).map(([year,count])=>`<button data-action="review-year" data-year="${year}" aria-label="${year}: ${number(count)} items remaining" aria-pressed="${state.reviewYear===year}" class="${state.reviewYear===year?'active':''}">${year}<span>${number(count)}</span></button>`).join('')}</div>
  <div class="review-month-grid" role="group" aria-label="Months in ${state.reviewYear}">${Array.from({length:12},(_,i)=>{
    const month=`${state.reviewYear}-${String(i+1).padStart(2,'0')}`,counts=months.get(month)||{attention:0,suggestions:0,activity:0},selected=!state.reviewAllTime&&state.month===month;
    const name=dateLabel(month+'-01',{month:'short'}),status=counts.attention?`${number(counts.attention)} need attention`:counts.suggestions?'No attention items':counts.activity?'All reviewed':'No transactions';
    return `<button class="review-month ${selected?'active':''} ${counts.attention?'has-attention':''}" data-action="review-month" data-month="${month}" aria-pressed="${selected}" aria-label="${esc(monthLabel(month))}: ${esc(status)}${counts.suggestions?`, ${number(counts.suggestions)} suggestions`:''}" ${!counts.activity&&!selected?'disabled':''}><strong>${name}</strong><span class="review-month-attention">${counts.attention?`<b>${number(counts.attention)}</b> need attention`:counts.suggestions?'No attention items':counts.activity?`${icon('check',12)} All reviewed`:'No transactions'}</span><span class="review-month-suggestions">${counts.suggestions?`${number(counts.suggestions)} suggestion${counts.suggestions===1?'':'s'}`:'&nbsp;'}</span></button>`;
  }).join('')}</div><p class="review-month-help">Choose a month to review it. Counts follow the selected person and include every review type.</p></section>`;
}

function reviewCategoryActions(tx) {
  const disabled = tx.category_id ? '' : 'disabled';
  return `<div class="review-actions review-category-actions">
    ${reviewCategoryPicker(tx)}
    <button type="button" class="btn primary" data-action="confirm-category" data-id="${tx.id}" title="Save the category for this transaction" ${disabled}>${icon('check',12)} Save category</button>
    <button type="button" class="btn" data-action="confirm-category" data-id="${tx.id}" data-remember-merchant title="Categorize matching purchases and refunds in Review and future imports" ${disabled}>Save for merchant</button>
    <button class="text-btn" data-action="edit-tx" data-id="${tx.id}">Edit details</button>
    ${tx.review_reason==='Confirm category'?'<span class="review-hint">Suggested · review before saving</span>':''}
  </div>`;
}

function renderReview(){
  const transactions=state.data.transactions.filter(matchesOwner);
  const pending=transactions.filter(t=>t.review_reason&&(state.reviewAllTime||t.date.startsWith(state.month))),duplicates=pending.filter(t=>t.duplicate_state==='pending'),categories=pending.filter(t=>t.duplicate_state!=='pending'&&t.type!=='reimbursement'),reimbursements=pending.filter(t=>t.type==='reimbursement'&&t.duplicate_state!=='pending');
  const incoming=pending.filter(t=>t.review_reason==='Confirm transaction type'),uncategorized=pending.filter(t=>t.review_reason==='Choose category'),suggestions=pending.filter(t=>t.review_reason==='Confirm category'),attention=pending.filter(t=>t.review_reason!=='Confirm category');
  let rows=({duplicates,categories,reimbursements,incoming,uncategorized,suggestions,attention,all:pending})[state.reviewTab]||attention;
  // Start with the selected month; older unresolved rows remain available in All months.
  state.tablePage=Math.min(state.tablePage,Math.max(0,Math.ceil(rows.length/30)-1));
  const visible=rows.slice(state.tablePage*30,state.tablePage*30+30);
  const pagination={total:rows.length,page:state.tablePage,size:30,label:'Review'};
  const ready=categories.filter(t=>t.review_reason==='Confirm category'&&t.category_id&&!t.reviewed);
  return `${reviewMonthOverview(transactions)}<div class="review-queue-heading"><h2>${state.reviewAllTime?'All months':esc(monthLabel(state.month))}</h2><span>${number(pending.length)} items remaining</span></div><div class="review-intro"><div class="notice grow">${icon('info',14)} ${state.reviewAllTime?'All months':esc(monthLabel(state.month))}. Resolve unknown categories and transaction types first. Suggested categories are already included in totals.</div>${ready.length&&state.reviewTab==='suggestions'?`<button class="btn" data-action="approve-suggestions">${icon('check',13)} Confirm ${ready.length} suggestions</button>`:''}</div><div class="review-tabs">${[['attention','Attention',attention.length],['uncategorized','Uncategorized',uncategorized.length],['incoming','Transaction types',incoming.length],['duplicates','Duplicates',duplicates.length],['suggestions','Suggestions',suggestions.length],['all','All',pending.length]].map(([key,title,count])=>`<button class="${state.reviewTab===key?'active':''}" data-action="review-tab" data-tab="${key}">${title} <span style="opacity:.7">${count}</span></button>`).join('')}</div>
  ${tablePagination({...pagination,position:'top'})}${!visible.length?`<section class="card empty"><div class="empty-icon">${icon('check',26)}</div><h2>Nothing to review in this view.</h2><p>${state.data.transactions.length?'Change the review tab, month, or person to inspect other items.':'Your review queue will appear after you import your first CSV.'}</p><button class="btn" data-action="nav" data-page="${state.data.transactions.length?'overview':'imports'}">${state.data.transactions.length?'Back to overview':'Import a CSV'} ${icon('right',12)}</button></section>`:visible.map(t=>{const original=state.data.transactions.find(x=>x.id===t.duplicate_of);return `<article class="review-card"><div class="row"><span class="merchant-avatar ${t.bucket||''}">${esc(t.merchant.charAt(0).toUpperCase())}</span><div class="grow"><div class="review-merchant">${esc(t.merchant)}</div><div class="review-meta">${dateLabel(t.date,{month:'short',day:'numeric',year:'numeric'})} · ${esc(t.account_name)} · ${esc(t.category_source||'Not categorized')}</div></div><span class="money nowrap" style="font-size:16px">${dollars(t.amount)}</span></div>
  ${t.duplicate_state==='pending'?`<div class="duplicate-compare"><strong>Possible match already in your tracker</strong><br>${original?`${esc(original.description)} · ${original.date} · ${dollars(original.amount)}`:'The original candidate is no longer present. You can keep this transaction.'}<br>Is this the same purchase, or a genuine additional transaction?</div><div class="review-actions"><button class="btn small" data-action="resolve-duplicate" data-id="${t.id}" data-state="excluded">Same transaction · exclude this copy</button><button class="btn small primary" data-action="resolve-duplicate" data-id="${t.id}" data-state="kept">Keep as a separate transaction</button><button class="text-btn" data-action="edit-tx" data-id="${t.id}">Details</button></div>`:t.review_reason==='Confirm transaction type'?`<div class="review-actions"><span class="help grow">${t.amount>0?'Confirm whether this is income, a reimbursement, or a transfer.':'Confirm whether this is an investment contribution, a transfer, or an expense.'}</span><button class="btn small primary" data-action="confirm-income" data-id="${t.id}">Confirm ${t.type==='income'?'income':t.type==='savings_contribution'?'savings':'transfer'}</button><button class="text-btn" data-action="edit-tx" data-id="${t.id}">Change type</button></div>`:t.type==='reimbursement'?`<div class="review-actions"><span class="help grow">${t.reimbursement_allocated?`${dollars(t.reimbursement_allocated)} linked · ${dollars(t.reimbursement_remaining)} ${t.reimbursement_in_progress?'left to match':'difference remaining'}`:'Link this incoming money to the expense it reimburses.'}</span><button class="btn small" data-action="edit-tx" data-id="${t.id}">${t.reimbursement_allocated?'Review matches':'Link to expense'} ${icon('link',12)}</button>${t.reimbursement_allocated?`<button class="btn small primary" data-action="finish-reimbursement" data-id="${t.id}">${icon('check',12)} Mark complete</button>`:''}</div>`:reviewCategoryActions(t)}</article>`;}).join('')}
  ${rows.length>30?tablePagination(pagination):''}`;
}

function renderRules(){return `<section class="rules-intro">${icon('rules',23)}<div><h3 style="font-size:14px;margin-bottom:6px">Recognize payees and repeat your decisions</h3><p>Rules can set a spending category, add tags, and change the transaction type. Rent paid to a landlord counts as an expense, even when the bank calls it a transfer.</p><p class="help">Exact matches take priority over contains matches; newer rules win within each action. Tags from matching rules are combined. Existing edits stay intact unless you choose to include them.</p></div></section>${state.data.rules.length?`<section class="card" style="padding:0">${state.data.rules.map(r=>`<div class="rule-card"><span class="merchant-avatar">${icon('rules',15)}</span><div class="grow"><div class="row rule-action-pills"><span class="rule-pattern">${esc(r.pattern)}</span>${icon('right',13)}${r.category_name?`<span class="pill ${state.data.categories.find(c=>c.id===r.category_id)?.bucket||'grey'}">${esc(r.category_name)}</span>`:''}${r.transaction_type?`<span class="pill grey">${esc(TYPE_NAMES[r.transaction_type])}</span>`:''}${JSON.parse(r.tags||'[]').map(t=>`<span class="pill">#${esc(t)}</span>`).join('')}</div><p>${esc(({merchant:'Payee',description:'Original description',merchant_description:'Payee or description'})[r.match_field])} ${r.match_type==='exact'?'is exactly':'contains'} this text · ${r.direction==='all'?'Either direction':r.direction==='outgoing'?'Outgoing only':'Incoming only'} · ${esc(r.account_name||'All accounts')}</p></div><button class="icon-btn" data-action="edit-rule" data-id="${r.id}" aria-label="Edit rule for ${esc(r.pattern)}">${icon('rules',15)}</button><button class="icon-btn" data-action="delete-rule" data-id="${r.id}" aria-label="Delete rule for ${esc(r.pattern)}">${icon('close',14)}</button></div>`).join('')}</section><p class="data-integrity">Removing or editing a rule does not undo earlier changes. Added tags, notes, groups, and original import records stay with each transaction.</p>`:`<section class="card empty"><div class="empty-icon">${icon('rules',25)}</div><h2>No transaction rules yet.</h2><p>Create a rent rule here, or use “Save & create rule” while editing a transaction to prefill the payee and actions.</p><button class="btn primary" data-action="new-rule">${icon('plus',14)} Create a rule</button></section>`}`;}


function renderAccountTable(){
  if(!state.data.accounts.length)return '<p class="card-subtitle" style="padding:18px 0">Add a separate account for each card or bank account. This keeps duplicate matching reliable.</p>';
  const rows=state.data.accounts.map(account=>{
    const logo=account.provider==='apple'?'◉':account.provider.startsWith('capitalone')?'C1':account.provider==='amex'?'AMEX':account.provider==='chase'?'CH':'↔';
    const updatedAt=account.last_updated_at;
    const updated=updatedAt?new Date(updatedAt):null;
    const latest=updated?`<time datetime="${esc(updatedAt)}">${updated.toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})}<small>${updated.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})}</small></time>`:'<span class="muted">Never</span>';
    return `<tr><th scope="row"><div class="account-table-name"><span class="format-logo" aria-hidden="true">${logo}</span><div><strong>${esc(account.name)}</strong><small>${esc(account.kind[0].toUpperCase()+account.kind.slice(1))} · ${account.transaction_count} transactions</small></div></div></th>
      <td>${latest}</td><td><select class="filter-select" aria-label="Owner of ${esc(account.name)}" data-change="account-owner" data-id="${account.id}">${ownerOptions(account.owner)}</select></td></tr>`;
  }).join('');
  return `<div class="account-table-wrap" tabindex="0" aria-label="Account details"><table class="accounts-table" aria-label="Your accounts">
    <thead><tr><th scope="col">Account</th><th scope="col" title="Most recent successful sync or file import">Last updated</th><th scope="col">Owner</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}


function renderSettings(){return `<div class="settings-layout"><div class="stack"><section class="card"><h2>People</h2><form id="people-form"><div class="form-row" style="margin-top:18px"><div class="field"><label for="person-me">Your name</label><input id="person-me" name="me" value="${esc(state.data.people.me)}" maxlength="60" required></div><div class="field"><label for="person-partner">Partner’s name</label><input id="person-partner" name="partner" value="${esc(state.data.people.partner)}" maxlength="60" required></div></div><button class="btn" type="submit">Save names</button></form><p class="help" style="margin-top:14px">Household includes everyone once. Personal views exclude shared accounts. Individual purchases can override their account’s owner.</p></section>
  <section class="card"><div class="card-heading"><h2 style="font-size:16px">Your accounts</h2><button class="text-btn" data-action="new-account">${icon('plus',12)} Add account</button></div>${renderAccountTable()}</section>
  <section class="card backup-card"><h2 style="font-size:16px">Backups & export</h2><p>Download a backup of the database, categorization rules, tags, groups, and original CSVs. For a spreadsheet-friendly copy, export all transactions.</p><div class="row" style="flex-wrap:wrap"><button class="btn" data-action="backup">${icon('download',13)} Download backup</button><button class="text-btn" data-action="export">Export transactions ${icon('right',12)}</button></div></section>
  <p class="muted small">Gregular Ledger ${esc(state.data.version)}</p></div>
  <section class="card"><div class="card-heading"><h2 style="font-size:16px">Spending categories</h2><button class="text-btn" data-action="new-category">${icon('plus',12)} Add category</button></div><p class="card-subtitle">Classify spending as Needs or Wants. Everything left after spending is available for savings; actual savings account activity is shown separately.</p><div class="category-settings">${state.data.categories.map(c=>`<div class="category-setting"><span>${esc(c.name)}</span><select aria-label="Bucket for ${esc(c.name)}" data-change="category-bucket" data-id="${c.id}">${option('needs','Needs',c.bucket)}${option('wants','Wants',c.bucket)}</select></div>`).join('')}</div><div class="notice" style="margin-top:18px">Category changes apply to past and future transactions. A split purchase can use categories in different buckets.</div></section></div>`;}

function modal(content, drawer=false,label='Edit details'){
  closeCategoryPicker();
  const el=$('#modal'),notice=$('#toast');
  if(notice&&el.contains(notice))document.body.append(notice);
  el.className=drawer?'drawer':'';el.setAttribute('aria-label',label);el.innerHTML=content;if(!el.open)el.showModal();
  placeToast();bindCategoryPickers(el);
  el.addEventListener('click',event=>{if(event.target===el&&event.clientX<el.getBoundingClientRect().left)closeModal();},{once:true});
}
function closeModal(){if(state.matcher?.saving)return;closeCategoryPicker();state.matcher=null;const el=$('#modal'),notice=$('#toast');if(notice&&el.contains(notice))document.body.append(notice);el.close();el.innerHTML='';}
$('#modal').addEventListener('cancel',event=>{if(activeCategoryPicker){event.preventDefault();closeCategoryPicker(true);return;}if(state.matcher?.saving)event.preventDefault();else state.matcher=null;});
$('#modal').addEventListener('close',placeToast);
function modalHeader(title,sub=''){return `<div class="modal-header"><div><h2>${esc(title)}</h2>${sub?`<p>${esc(sub)}</p>`:''}</div><button type="button" class="icon-btn" data-action="close-modal" aria-label="Close">${icon('close',17)}</button></div>`;}
function modalFooter(label='Save changes'){return `<div class="modal-footer"><button class="btn" type="button" data-action="close-modal">Cancel</button><button class="btn primary" type="submit">${label} ${icon('check',13)}</button></div>`;}
function formError(form,error){let el=$('.form-error',form);if(!el){el=document.createElement('div');el.className='form-error';el.setAttribute('role','alert');$('.modal-body',form)?.append(el)||form.prepend(el);}el.textContent=error.message;el.scrollIntoView({block:'nearest'});}

function newAccount(){modal(`<form id="account-form">${modalHeader('Add account','Use a separate account for each card or bank account.')}<div class="modal-body"><div class="field"><label for="account-name">Account name</label><input id="account-name" name="name" placeholder="e.g. Apple Card · personal" required maxlength="200" autofocus></div><div class="form-row"><div class="field"><label for="account-kind">Account type</label><select id="account-kind" name="kind" data-change="new-account-kind">${Object.entries({credit:'Credit card',checking:'Checking',savings:'Savings',investment:'Investment',cash:'Cash'}).map(([k,v])=>option(k,v,'credit')).join('')}</select></div><div class="field"><label for="account-provider">Default CSV format</label><select id="account-provider" name="provider" data-change="new-account-provider">${Object.entries(PROVIDERS).map(([k,v])=>option(k,v,'apple')).join('')}</select></div></div><div class="field"><label for="account-owner">Owner</label><select id="account-owner" name="owner">${ownerOptions(state.owner==='all'?'me':state.owner)}</select></div><p class="help">Account numbers and bank passwords aren’t needed. This version tracks USD transactions.</p></div>${modalFooter('Add account')}</form>`,false,'Add account');}
function newGroup(){modal(`<form id="group-form">${modalHeader('Create expense group','Track a trip or project across any dates.')}<div class="modal-body"><div class="field"><label for="group-name">Group name</label><input id="group-name" name="name" placeholder="e.g. Portugal · summer trip" required maxlength="200" autofocus></div><div class="field"><label for="group-note">Notes (optional)</label><textarea id="group-note" name="note" placeholder="Flights, hotels, and everything in between." maxlength="5000"></textarea></div><div class="notice">Groups span all months. Add expenses from the transaction list or while editing a purchase.</div></div>${modalFooter('Create group')}</form>`,false,'Create group');}
function newRule(seed=null, editing=false){
  const tags=seed?(Array.isArray(seed.tags)?seed.tags:JSON.parse(seed.tags||'[]')):[];
  const pattern=seed?(editing?seed.pattern:seed.description||seed.merchant).slice(0,500):'';
  const category=seed?.category_id||'',kind=seed?(editing?seed.transaction_type||'':seed.type):'';
  const account=editing?(seed?.account_id||''):'';
  state.rulePreviewSig=null;
  modal(`<form id="rule-form" ${editing?`data-rule-id="${seed.id}"`:''}>${modalHeader(editing?'Edit transaction rule':'Create transaction rule','Preview matching records before applying the rule.')}<div class="modal-body"><button type="button" class="btn small" data-action="rent-preset">Use rent actions · Housing + rent tag + expense</button><div class="field" style="margin-top:20px"><label for="rule-pattern">Payee text to recognize</label><input id="rule-pattern" name="pattern" value="${esc(pattern)}" placeholder="e.g. your landlord’s name" required maxlength="500" autofocus></div><div class="form-row"><div class="field"><label for="rule-match">Match</label><select id="rule-match" name="match_type">${option('contains','Contains text',editing?seed.match_type:'contains')}${option('exact','Exactly matches',editing?seed.match_type:'contains')}</select></div><div class="field"><label for="rule-field">Look in</label><select id="rule-field" name="match_field">${Object.entries({merchant_description:'Payee or original description',merchant:'Payee only',description:'Original description only'}).map(([v,n])=>option(v,n,editing?seed.match_field:'merchant_description')).join('')}</select></div></div><div class="form-row"><div class="field"><label for="rule-account">Account</label><select id="rule-account" name="account_id">${option('','All accounts',account)}${state.data.accounts.map(a=>option(a.id,a.name,account)).join('')}</select></div><div class="field"><label for="rule-direction">Direction</label><select id="rule-direction" name="direction">${Object.entries({all:'Either direction',outgoing:'Outgoing payments only',incoming:'Incoming money only'}).map(([v,n])=>option(v,n,editing?seed.direction:seed?(seed.amount<0?'outgoing':'incoming'):'all')).join('')}</select></div></div><div class="form-row"><div class="field"><label for="rule-category">Set category</label><select id="rule-category" name="category_id">${catOptions(category,'Keep category unchanged')}</select></div><div class="field"><label for="rule-type">Set transaction type</label><select id="rule-type" name="transaction_type">${option('','Keep type unchanged',kind)}${Object.entries(TYPE_NAMES).map(([v,n])=>option(v,v==='expense'?'Expense · counts as spending':n,kind)).join('')}</select></div></div><div class="field"><label for="rule-tags">Add tags</label><input id="rule-tags" name="tags" value="${esc(tags.join(', '))}" placeholder="e.g. rent, recurring"><p class="help">Separate tags with commas. Existing tags are kept. Choose any combination of category, type, and tags.</p></div><label class="check-row"><input type="checkbox" name="apply_existing" checked>Also apply to existing matching transactions</label><label class="check-row"><input type="checkbox" name="include_reviewed">Include reviewed or manually edited matches too</label><p class="help">Type changes skip linked entries. Category/type changes skip split purchases. Original rows, notes, groups, and receipt links are preserved.</p><button type="button" class="btn" data-action="preview-rule" style="margin-top:18px">Preview matches</button><div id="rule-preview" class="rule-preview" aria-live="polite"><p class="help">Preview to see the matching payees and changes.</p></div></div>${modalFooter('Save rule')}</form>`,false,'Transaction rule');
  $('#rule-form button[type=submit]').disabled=true;
}

function ruleFormBody(form=$('#rule-form')){
  const fd=new FormData(form),body=Object.fromEntries(fd.entries());
  body.tags=(body.tags||'').split(',').map(t=>t.trim()).filter(Boolean);
  body.apply_existing=fd.has('apply_existing');body.include_reviewed=fd.has('include_reviewed');
  if(form.dataset.ruleId)body.id=form.dataset.ruleId;
  return body;
}
function invalidateRulePreview(){
  const form=$('#rule-form');if(!form)return;
  state.rulePreviewSig=null;form.querySelector('button[type=submit]').disabled=true;
  $('#rule-preview').innerHTML='<p class="help">Preview to see the matching payees and changes.</p>';
}
function rulePreviewHTML(p,body){return `<div class="notice"><strong>${p.matched} matching records · ${body.apply_existing?p.would_update:0} will update now</strong><p>${p.skipped_reviewed} reviewed/manual matches skipped · ${p.protected} protected · ${p.unchanged} already match.${body.apply_existing?'':' Existing records will stay as they are.'} Future matching imports use this rule.</p></div>${p.samples.length?`<div class="rule-match-list">${p.samples.map(t=>`<div><span><strong>${esc(t.merchant)}</strong><small>${dateLabel(t.date,{month:'short',day:'numeric',year:'numeric'})} · ${esc(t.account)} · ${dollars(t.amount)}</small><small>${t.status==='would_update'?(body.apply_existing?`${esc(TYPE_NAMES[t.after_type])}${t.category?' · '+esc(t.category):''}${t.tags.length?' · #'+esc(t.tags.join(' #')):''}`:'Future imports only'):esc(t.reason)}</small></span><span class="pill ${t.status==='would_update'&&body.apply_existing?'needs':'grey'}">${t.status==='would_update'?(body.apply_existing?'Update':'Keep'):t.status==='unchanged'?'No change':'Skip'}</span></div>`).join('')}</div>${p.matched>p.samples.length?`<p class="help">Showing ${p.samples.length} of ${p.matched} matching records.</p>`:''}`:'<p class="help">No existing records match. Future matching imports will still use this rule.</p>'}`;}

function newCategory(){modal(`<form id="category-form">${modalHeader('Add spending category')}<div class="modal-body"><div class="field"><label for="category-name">Category name</label><input id="category-name" name="name" placeholder="e.g. Pet care" required maxlength="200"></div><div class="field"><label for="category-bucket">Spending bucket</label><select id="category-bucket" name="bucket"><option value="needs">Needs</option><option value="wants">Wants</option></select></div></div>${modalFooter('Add category')}</form>`,false,'Add spending category');}
function monthlyModal(){const s=state.data.summary;modal(`<form id="monthly-form">${modalHeader('Monthly adjustments',monthLabel(state.month)+' · '+ownerLabel(state.owner)+'. Leave blank to use imported transactions.')}<div class="modal-body"><div class="field"><label for="monthly-income">Monthly take-home income</label><input id="monthly-income" name="income" type="number" step="0.01" min="0" inputmode="decimal" placeholder="Use imported income" value="${s.manual_income?(s.income/100).toFixed(2):''}"><p class="help">Imported income: ${dollars(s.imported_income)}. A manual amount replaces this total for this month.</p></div><div class="field"><label for="monthly-savings">Actual net savings activity</label><input id="monthly-savings" name="savings" type="number" step="0.01" inputmode="decimal" placeholder="Use imported contributions" value="${s.manual_savings?(s.savings/100).toFixed(2):''}"><p class="help">Imported net savings: ${dollars(s.imported_savings)}. Net activity in savings accounts, plus contributions to accounts not imported. A negative value means net withdrawals.</p></div><div class="notice">Leave a field blank to use imported transactions. Left for savings is always calculated from income minus spending. This field only overrides the separate net savings activity figure.</div></div>${modalFooter('Save this month')}</form>`,false,'Monthly income and savings');}

async function openReimbursement(id,keep=false){
  const tx=state.data.transactions.find(tx=>tx.id===id);if(!tx)return;
  const m=keep?state.matcher:{receiptId:id,receipt:null,owner:tx.owner,allDates:false,dateScope:'payment',dateFrom:'',dateTo:'',appliedFrom:'',appliedTo:'',candidateCache:{},approveRemainder:false,search:'',onlyExpected:false,onlyFits:false,showSelected:false,suggestionsOpen:false,restResult:null,restBusy:false,restError:'',restVersion:0,page:0,allocations:{},loading:true,error:''};
  invalidateRemainderSuggestions(m);
  const savedScroll=$('#reimbursement-form .modal-body')?.scrollTop||0,focusId=keep?document.activeElement?.id:null;
  state.matcher=m;m.loading=true;m.error='';const request=(m.request||0)+1;m.request=request;renderReimbursement();
  try{
    const data=await api('/api/reimbursements/candidates?receipt_id='+encodeURIComponent(id)+'&owner='+m.owner+'&all_dates='+(m.allDates?'1':'0')+(m.dateScope==='custom'?'&date_from='+encodeURIComponent(m.appliedFrom)+'&date_to='+encodeURIComponent(m.appliedTo):''));
    if(state.matcher!==m||m.request!==request||!$('#reimbursement-form'))return;
    for(const candidate of data.candidates)m.candidateCache[candidate.id]=candidate;
    Object.assign(m,data,{loading:false,approveRemainder:false});renderReimbursement(focusId);
    $('#reimbursement-form .modal-body').scrollTop=savedScroll;
  }catch(error){if(state.matcher===m&&m.request===request&&$('#reimbursement-form')){m.loading=false;m.error=error.message;renderReimbursement();}}
}

function matcherSelectedCandidates(m){return Object.values(m.candidateCache||{});}
function invalidateRemainderSuggestions(m){
  m.restVersion=(m.restVersion||0)+1;m.restResult=null;m.restBusy=false;m.restError='';
}
async function findReimbursementRemainder(){
  const m=state.matcher;if(!m||m.restBusy||m.loading)return;
  const summary=ReimbursementMatcher.totals(m.receipt,m.allocations,matcherSelectedCandidates(m));
  if(!Object.keys(m.allocations).length||summary.invalid||summary.remaining<=0)return;
  const key=ReimbursementMatcher.selectionKey(m.allocations),version=++m.restVersion;
  m.restBusy=true;m.restResult=null;m.restError='';renderReimbursement('matcher-find-rest');
  try{
    const result=await api('/api/reimbursements/suggest',{
      receipt_id:m.receiptId,owner:m.owner,all_dates:m.allDates,
      date_from:m.dateScope==='custom'?m.appliedFrom:null,date_to:m.dateScope==='custom'?m.appliedTo:null,
      selected:Object.entries(m.allocations).map(([transaction_id,amount])=>({transaction_id,amount})),
    });
    if(state.matcher!==m||m.restVersion!==version||ReimbursementMatcher.selectionKey(m.allocations)!==key)return;
    for(const tx of result.candidates)m.candidateCache[tx.id]=tx;
    m.receipt=result.receipt;m.existing=result.existing;m.candidates=result.candidates;
    m.restResult=result;m.restBusy=false;m.suggestionsOpen=true;
    $('.matcher-suggestions')?.setAttribute('open','');renderReimbursement();
    $('.matcher-suggestions')?.scrollIntoView({block:'nearest'});
  }catch(error){
    if(state.matcher===m&&m.restVersion===version){m.restBusy=false;m.restError=error.message;renderReimbursement('matcher-find-rest');}
  }
}
function renderReimbursement(focusId=null,cursor=null){
  const m=state.matcher;if(!m)return;
  if($('#reimbursement-form .matcher-suggestions'))m.suggestionsOpen=$('#reimbursement-form .matcher-suggestions').open;
  const oldScroll=$('#reimbursement-form .modal-body')?.scrollTop||0,listScroll=$('#matcher-expenses')?.scrollTop||0;
  const receipt=m.receipt,summary=receipt?ReimbursementMatcher.totals(receipt,m.allocations,matcherSelectedCandidates(m)):null;
  const amountLimit=Math.max(0,summary?.remaining??0);
  const q=m.search.toLowerCase();
  const rows=(m.showSelected?matcherSelectedCandidates(m):(m.candidates||[])).filter(tx=>(!m.onlyExpected||tx.expected_reimbursement)&&(!m.onlyFits||tx.remaining<=amountLimit||tx.id in m.allocations)&&(!m.showSelected||tx.id in m.allocations)&&(!q||[tx.merchant,tx.account_name,...tx.tags,...tx.group_ids.map(groupName)].some(text=>text.toLowerCase().includes(q))));
  m.page=Math.min(m.page,Math.max(0,Math.ceil(rows.length/25)-1));
  const page=rows.slice(m.page*25,m.page*25+25),selected=Object.keys(m.allocations).length;
  const suggestions=selected?(m.restResult?.suggestions||[]):m.suggestions;
  const classificationMatches=selected?(m.restResult?.classification_matches||[]):m.classification_matches;
  const pagination={total:rows.length,page:m.page,size:25,label:'Matching expenses',action:'matcher',unit:'expenses',suffix:` · ${selected} selected across all filters`};
  const content=m.loading?'<p class="help">Loading saved payment and available expenses…</p>':m.error?`<div class="notice warning">${esc(m.error)}</div><button type="button" class="btn" data-action="matcher-retry">Reload matches</button>`:receipt?`
    <div class="matcher-receipt"><strong>${esc(receipt.merchant)} · ${dollars(receipt.amount)}</strong><span>${esc(receipt.account_name)} · ${esc(ownerLabel(receipt.owner))} · ${esc(dateLabel(receipt.date,{month:'short',day:'numeric',year:'numeric'}))}</span></div>
    <div class="matcher-totals" aria-live="polite"><div><small>Received</small><strong>${dollars(receipt.amount)}</strong></div><div><small>Allocated</small><strong>${dollars(summary.allocated)}</strong><small>${dollars(receipt.used)} previously linked</small></div><div class="${summary.remaining<0?'negative':''}"><small>${summary.remaining<0?'Over by':'Remaining'}</small><strong>${dollars(Math.abs(summary.remaining))}</strong></div></div>
    ${summary.invalid?'<p class="negative small">Each selected amount must be positive and fit the expense’s remaining cost.</p>':''}
    ${m.existing.length?`<details class="matcher-existing" ${m.existingOpen?'open':''}><summary>${m.existing.length} existing allocation${m.existing.length===1?'':'s'} · ${dollars(receipt.used)}</summary>${m.existing.map(link=>`<p>${esc(link.merchant)} · ${dollars(link.amount)}</p>`).join('')}<p class="help">Existing links stay intact. Manage them in the payment’s details.</p></details>`:''}
    ${receipt.available>0&&(!selected||m.restResult)?`<details class="matcher-suggestions" ${m.suggestionsOpen?'open':''}><summary>${selected?'Suggestions for the remaining '+dollars(m.restResult.suggestion_target):'Suggested matches'} · ${suggestions.length}</summary><p class="help">${selected?`Keeping ${selected} selected expense${selected===1?'':'s'} (${dollars(m.restResult.fixed_total)}). Suggestions cover the remaining ${dollars(m.restResult.suggestion_target)} within the chosen person and date range. Review their purpose before adding them.`:esc(m.suggestion_note)}</p><div>${suggestions.map((suggestion,index)=>`<button type="button" class="matcher-suggestion" data-action="matcher-suggestion" data-index="${index}"><span><strong>${suggestion.allocations.length} expense${suggestion.allocations.length===1?'':'s'} · ${dollars(suggestion.total)}</strong><small>${esc(suggestion.reason)}</small>${suggestion.late_charges?'<small>Includes charges posted after payment</small>':''}${suggestion.date_from?`<small>${dateLabel(suggestion.date_from,{month:'short',day:'numeric',year:'numeric'})}${suggestion.date_to!==suggestion.date_from?' – '+dateLabel(suggestion.date_to,{month:'short',day:'numeric',year:'numeric'}):''}</small>`:''}<small>${esc(suggestion.allocations.map(row=>m.candidates.find(tx=>tx.id===row.transaction_id)?.merchant||'Expense').slice(0,3).join(' + '))}${suggestion.allocations.length>3?' + …':''}</small></span><span>Review ${icon('right',12)}</span></button>`).join('')||'<p class="help">No exact combination found in this search. Adjust the date range or person, or select expenses manually. Partial matches can be approved.</p>'}</div></details>`:receipt.available<=0?'<p class="notice">All money is linked. You can finish and mark this reimbursement complete.</p>':''}
    ${classificationMatches?.length?`<details class="matcher-type-checks"><summary>Possible matches excluded by transaction type · ${classificationMatches.length}</summary><p class="help">These amounts fit, but include unreviewed entries marked as transfers. Review their transaction types before treating them as reimbursable purchases.</p>${classificationMatches.map(match=>`<article><strong>${match.transactions.length} transaction${match.transactions.length===1?'':'s'} · ${dollars(match.total)}</strong>${match.transactions.map(tx=>`<p>${esc(tx.merchant)} · ${dateLabel(tx.date,{month:'short',day:'numeric',year:'numeric'})} · ${dollars(tx.remaining)}${match.blocked_ids.includes(tx.id)?` · <strong>${esc(TYPE_NAMES[tx.original_type])}</strong>`:''}</p>`).join('')}${match.blocked_ids.map(id=>`<button type="button" class="btn small" data-action="matcher-review-type" data-id="${id}">Review transaction type</button>`).join('')}</article>`).join('')}</details>`:''}
    <div class="matcher-controls"><div class="field"><label for="matcher-owner">Expenses for</label><select id="matcher-owner" data-change="matcher-owner">${option('all','Household',m.owner)}${ownerOptions(m.owner)}</select></div><div class="field"><label for="matcher-date-scope">Expense dates</label><select id="matcher-date-scope" data-change="matcher-date-scope">${option('payment','Around payment',m.dateScope)}${option('custom','Date range',m.dateScope)}${option('all','All dates',m.dateScope)}</select></div><span class="help">${m.dateScope==='custom'?'Matches either purchase or posted date. Order dates can differ.':m.dateScope==='all'?'Any purchase or posted date':'Year before payment + 14 days for delayed charges'}</span></div>
    ${m.dateScope==='custom'?`<div class="matcher-date-range"><div class="field"><label for="matcher-date-from">From</label><input type="date" id="matcher-date-from" data-input="matcher-date-from" value="${esc(m.dateFrom)}"></div><div class="field"><label for="matcher-date-to">Through</label><input type="date" id="matcher-date-to" data-input="matcher-date-to" value="${esc(m.dateTo)}"></div><button type="button" class="btn" id="matcher-apply-dates" data-action="matcher-apply-dates">Apply dates</button></div><p class="help matcher-date-status" role="status">${m.dateFrom!==m.appliedFrom||m.dateTo!==m.appliedTo?'Dates changed · apply to update results.':`Showing ${m.appliedFrom?dateLabel(m.appliedFrom,{month:'short',day:'numeric',year:'numeric'}):'all earlier dates'} through ${m.appliedTo?dateLabel(m.appliedTo,{month:'short',day:'numeric',year:'numeric'}):'all later dates'}.`}</p>`:''}
    <div class="field"><label for="matcher-search">Find expenses</label><input id="matcher-search" data-input="matcher-search" value="${esc(m.search)}" placeholder="Merchant, account, tag, or trip"></div>
    <div class="matcher-filters"><label class="checkbox-label" title="Compare each expense’s unreimbursed amount with the amount remaining after your current selections. Selected expenses stay visible."><input id="matcher-fits" type="checkbox" data-change="matcher-fits" ${m.onlyFits?'checked':''}>Hide amounts over ${dollars(amountLimit)}</label><label class="checkbox-label"><input id="matcher-expected" type="checkbox" data-change="matcher-expected" ${m.onlyExpected?'checked':''}>Marked reimbursable only</label><label class="checkbox-label"><input id="matcher-selected" type="checkbox" data-change="matcher-selected" ${m.showSelected?'checked':''}>Selected only</label><button type="button" class="text-btn" data-action="matcher-clear" ${!selected?'disabled':''}>Clear ${selected} selected</button></div>
    <div class="matcher-find-rest"><div><strong>${selected?`${selected} selected · ${dollars(summary.selected)} fixed`:'Know some of the expenses?'}</strong><p>${selected?(summary.remaining>0?'Find additional expenses for the remaining '+dollars(summary.remaining)+'. Uses the person and date range above; text and list-only filters do not restrict suggestions.':summary.remaining===0?'Your selection covers the remaining payment.':'Reduce the selected amounts before finding more.'):'Select them below, then find suggestions for the rest.'}</p></div><button type="button" id="matcher-find-rest" class="btn" data-action="matcher-find-rest" ${!selected||summary.invalid||summary.remaining<=0||m.restBusy?'disabled':''}>${m.restBusy?'Finding…':'Find the rest'+(selected&&summary.remaining>0?' · '+dollars(summary.remaining):'')}</button></div>
    ${m.restError?`<p class="notice warning" role="alert">${esc(m.restError)}</p>`:''}
    ${tablePagination({...pagination,position:'top'})}
    <div id="matcher-expenses" class="matcher-expenses">${page.map(tx=>{const chosen=tx.id in m.allocations;return `<div class="matcher-expense ${chosen?'chosen':''}"><label><input id="matcher-check-${tx.id}" type="checkbox" data-change="matcher-expense" data-id="${tx.id}" ${chosen?'checked':''}><span><strong>${esc(tx.merchant)}</strong><small>${dateLabel(tx.date,{month:'short',day:'numeric',year:'numeric'})} · ${esc(tx.account_name)} · ${esc(ownerLabel(tx.owner))}</small><small>${esc(tx.category_name||'Uncategorized')}${tx.transaction_date&&tx.transaction_date!==tx.date?' · Purchased '+dateLabel(tx.transaction_date,{month:'short',day:'numeric',year:'numeric'}):''}${tx.days_after_payment?' · Posted '+tx.days_after_payment+' days after payment':''}${tx.expected_reimbursement?' · reimbursement expected':''}${tx.group_ids.length?' · '+esc(tx.group_ids.map(groupName).join(', ')):''}</small></span></label><div class="matcher-expense-amount"><span>${dollars(tx.remaining)} remaining</span>${chosen?`<label for="matcher-amount-${tx.id}">Apply amount</label><input id="matcher-amount-${tx.id}" data-input="matcher-amount" data-id="${tx.id}" aria-label="Amount to apply to ${esc(tx.merchant)}" inputmode="decimal" type="text" value="${esc(m.allocations[tx.id])}">`:''}</div></div>`;}).join('')||'<p class="help matcher-empty">No expenses match these filters. Try changing the amount filter, person, date range, or search.</p>'}</div>
    ${tablePagination(pagination)}
    <p class="help matcher-impact">Confirming marks this payment as a reimbursement. Allocations reduce each expense’s original month, category, and trip cost. Any remaining payment stays unallocated and is not earned income.</p>`:'';
  modal(`<form id="reimbursement-form">${modalHeader('Match reimbursement','Allocate one incoming payment across several purchases.')}<div class="modal-body">${content}</div><div class="modal-footer matcher-footer">${summary&&(summary.canSave||(!selected&&receipt?.used>0))&&summary.remaining>0&&!m.loading&&!m.error?`<div class="matcher-partial"><label class="checkbox-label"><input id="matcher-approve-partial" type="checkbox" data-change="matcher-approve-partial" ${m.approveRemainder?'checked':''}>Accept the ${dollars(summary.remaining)} difference and mark complete</label><p>Save progress keeps this reimbursement open. Finishing records the ${dollars(summary.remaining)} difference, which stays visible and does not count as income.</p></div>`:''}<div class="matcher-footer-actions"><button type="button" class="btn" data-action="matcher-back">Back to payment</button><div class="matcher-save-actions"><button type="submit" name="intent" value="progress" class="btn" ${!summary?.canSave||m.loading||m.error?'disabled':''}>Save progress</button><button type="submit" name="intent" value="complete" class="btn primary" ${!ReimbursementMatcher.canFinish(summary,receipt,m.approveRemainder)||m.loading||m.error?'disabled':''}>Finish & mark complete</button></div></div></div></form>`,false,'Match reimbursement');
  $('#modal').classList.add('reimbursement-modal');
  if(m.saveError)formError($('#reimbursement-form'),new Error(m.saveError));
  if(m.saving)$$('input,select,button',$('#reimbursement-form')).forEach(control=>control.disabled=true);
  $('#reimbursement-form .modal-body').scrollTop=oldScroll;
  if($('#matcher-expenses'))$('#matcher-expenses').scrollTop=listScroll;
  if(focusId){const input=document.getElementById(focusId);input?.focus({preventScroll:true});if(cursor!==null&&input?.setSelectionRange)input.setSelectionRange(cursor,cursor);}
}

function finishReimbursement(id){
  const tx=state.data.transactions.find(tx=>tx.id===id);if(!tx)return;
  const fromEditor=Boolean($('#transaction-form'));
  modal(`${modalHeader('Complete this reimbursement?')}<div class="modal-body"><p class="completion-payee">${esc(tx.merchant)}</p><div class="completion-summary"><div><span>Linked to expenses</span><strong>${dollars(tx.reimbursement_allocated)}</strong></div><div><span>Remaining difference</span><strong>${dollars(tx.reimbursement_remaining)}</strong></div></div><p class="help">Marking complete removes this payment from Review. The difference stays visible in its details and does not count as income. You can reopen it later.</p></div><div class="modal-footer"><button type="button" class="btn" data-action="close-modal">Cancel</button><button type="button" class="btn primary" data-action="complete-reimbursement" data-id="${tx.id}" data-remaining="${tx.reimbursement_remaining}" data-return="${fromEditor?'editor':'review'}">${icon('check',13)} Mark complete</button></div>`,false,'Complete reimbursement');
}
function reimbursementStatus(tx){
  if(tx.type!=='reimbursement'||!tx.reimbursement_allocated)return '';
  const complete=tx.reimbursement_complete,difference=tx.reimbursement_remaining;
  return `<div class="reimbursement-status ${complete?'complete':''}"><div><strong>${complete?(difference?'Complete with a difference':'Fully matched'):difference?'Matching in progress':'Ready to finish?'}</strong><p>${dollars(tx.reimbursement_allocated)} linked${difference?' · '+dollars(difference)+' difference':''}</p>${complete&&difference?'<p>Marked complete. The difference remains visible and is excluded from income.</p>':''}</div>${!complete||difference?`<button type="button" class="btn small ${complete?'':'primary'}" data-action="${complete?'reopen-reimbursement':'finish-reimbursement'}" data-id="${tx.id}">${complete?'Reopen reimbursement':'Mark complete'}</button>`:''}</div>`;
}
function editTx(id){
  state.matcher=null;
  const t=state.data.transactions.find(t=>t.id===id);if(!t)return;
  const duplicate=state.data.transactions.find(x=>x.id===t.duplicate_of),outgoing=t.amount<0;
  const candidates=state.data.transactions.filter(x=>x.id!==t.id&&!['pending','excluded'].includes(x.duplicate_state));
  const refundTargets=candidates.filter(x=>x.type==='expense'&&x.amount<0&&x.reimbursed<Math.abs(x.amount));
  const transferTargets=candidates.filter(x=>x.account_id!==t.account_id&&x.amount===-t.amount&&!x.links.length);
  const categoryExplanation=t.category_reason?`<div class="category-explanation"><strong>Why this category?</strong><p>${esc(t.category_reason)}</p>${t.bank_category?`<p>Bank export category: <span>${esc(t.bank_category)}</span></p>`:''}</div>`:'';
  const canMatchReceipt=t.amount>0&&['income','refund','reimbursement'].includes(t.type)&&!['pending','excluded'].includes(t.duplicate_state)&&t.links.every(link=>link.kind==='reimbursement');
  modal(`<form id="transaction-form" data-id="${t.id}" style="display:contents">${modalHeader(t.merchant,`${t.account_name} · ${dateLabel(t.date,{month:'long',day:'numeric',year:'numeric'})}`)}<div class="modal-body"><div class="transaction-amount money ${t.amount>0?'positive':''}">${t.amount>0?'+':''}${dollars(t.amount)}</div>
  ${transferExplanation(t)}
  ${reimbursementStatus(t)}
  ${canMatchReceipt?`<div class="matcher-entry"><div><strong>Received money for expenses?</strong><p>Match this payment to one or several purchases, including partial amounts.</p></div><button type="button" class="btn" data-action="open-reimbursement" data-id="${t.id}">${icon('link',14)} Match reimbursement</button></div>`:''}
  ${t.duplicate_state==='pending'?`<div class="notice warning editor-notice"><strong>Possible duplicate · excluded from totals</strong><br>${duplicate?`Existing: ${esc(duplicate.description)} · ${duplicate.date} · ${dollars(duplicate.amount)}`:'Original candidate unavailable.'}<div class="row" style="margin-top:10px;flex-wrap:wrap"><button type="button" class="btn small" data-action="resolve-duplicate" data-id="${t.id}" data-state="excluded">Exclude copy</button><button type="button" class="btn small primary" data-action="resolve-duplicate" data-id="${t.id}" data-state="kept">Keep separate</button></div></div>`:t.duplicate_state==='excluded'?`<div class="notice warning editor-notice">This transaction is excluded from reports. <button type="button" class="text-btn" data-action="resolve-duplicate" data-id="${t.id}" data-state="kept">Restore it</button></div>`:''}
  <div class="field"><label for="tx-owner">Whose transaction?</label><select id="tx-owner" name="owner">${ownerOptions(t.owner_override||'',true)}</select><p class="help">Account owner: ${esc(ownerLabel(t.account_owner))}. An override keeps an individual purchase separate.</p></div><div class="field"><label for="tx-merchant">Merchant / payee</label><input id="tx-merchant" name="merchant" value="${esc(t.merchant)}" required maxlength="500"></div><div class="form-row"><div class="field"><label for="tx-date">Posted date</label><input type="date" id="tx-date" name="date" value="${t.date}" required></div><div class="field"><label for="tx-type">Transaction type</label><select id="tx-type" name="type" data-change="tx-type">${Object.entries(TYPE_NAMES).map(([k,v])=>option(k,v,t.type)).join('')}</select></div></div>
  ${incomeEditor(t)}
  <div class="field"><label for="tx-category">Spending category</label><select id="tx-category" name="category_id">${catOptions(t.category_id,'Uncategorized')}</select><p class="help">Categories affect purchases and unlinked refunds. Transfers, income, and savings use their transaction type.</p>${categoryExplanation}</div>${outgoing?`<button type="button" class="btn small" data-action="mark-rent">Set as rent · Housing + rent tag</button><p class="help" style="margin-top:8px">Use Save & create rule to repeat the category, tags, and type for this payee.</p>`:''}
  <details class="details-section" ${t.allocations.length?'open':''}><summary>Split this purchase between categories</summary><p class="help" style="margin:10px 0">Use positive amounts totaling ${dollars(Math.abs(t.amount))}. Refunds and reimbursements reduce these parts proportionally.</p><div id="split-rows">${t.allocations.map(a=>splitRow(a.category_id,(a.amount/100).toFixed(2))).join('')}</div><button type="button" class="text-btn" data-action="add-split">${icon('plus',12)} Add a split</button></details>
  <div class="details-section"><h3>Groups, tags & notes</h3><div class="group-checks">${state.data.groups.map(g=>`<label class="group-check"><input type="checkbox" name="groups" value="${g.id}" ${t.group_ids.includes(g.id)?'checked':''}>${esc(g.name)}</label>`).join('')||'<p class="help">Create a group from the Groups page, then add this transaction.</p>'}</div><div class="field" style="margin-top:19px"><label for="tx-tags">Tags</label><input id="tx-tags" name="tags" value="${esc(t.tags.join(', '))}" placeholder="e.g. work, shared, birthday"><p class="help">Separate tags with commas. Tags can be reused across any group.</p></div><div class="field"><label for="tx-note">Notes</label><textarea id="tx-note" name="note" maxlength="5000" placeholder="Anything you’d like to remember…">${esc(t.note)}</textarea></div>${outgoing?`<label class="check-row"><input type="checkbox" name="expected_reimbursement" ${t.expected_reimbursement?'checked':''}>I expect to be reimbursed for this purchase.</label><p class="help">${t.reimbursed?dollars(t.reimbursed)+' of '+dollars(Math.abs(t.amount))+' has been returned.':'Expected money does not reduce your spending until a receipt is linked.'}</p>`:''}</div>
  <div class="details-section"><h3>Transfers, refunds & reimbursements</h3>${t.links.map(l=>{const other=state.data.transactions.find(x=>x.id===(l.from_id===t.id?l.to_id:l.from_id));return `<div class="link-row">${icon('link',13)}<div class="grow"><strong>${esc(l.kind)} · ${dollars(l.amount)}</strong><br>${esc(other?.merchant||'Linked transaction')} · ${esc(other?.date||'')}</div><button type="button" class="icon-btn" data-action="remove-link" data-id="${l.id}" data-tx="${t.id}" aria-label="Remove link">${icon('close',12)}</button></div>`;}).join('')}
  <p class="help" style="margin-bottom:12px">Save other edits before creating a link. Linked receipts reduce spending in the purchase month, even if received later.</p>
  ${!outgoing&&refundTargets.length?`<div class="field"><label for="link-kind">Link this incoming money as</label><select id="link-kind"><option value="${t.type==='refund'?'refund':'reimbursement'}">${t.type==='refund'?'Refund':'Reimbursement'}</option><option value="${t.type==='refund'?'reimbursement':'refund'}">${t.type==='refund'?'Reimbursement':'Refund'}</option></select></div><div class="field"><label for="link-target">Purchase it belongs to</label><select id="link-target"><option value="">Choose a purchase</option>${refundTargets.map(x=>option(x.id,`${x.date} · ${x.merchant} · ${dollars(Math.abs(x.amount)-x.reimbursed)} remaining`,'')).join('')}</select></div><div class="field-inline"><div class="field"><label for="link-amount">Amount to apply</label><input id="link-amount" type="number" step="0.01" min="0.01" value="${(Math.max(0,t.amount-t.links.filter(l=>l.from_id===t.id).reduce((a,l)=>a+l.amount,0))/100).toFixed(2)}"></div><button type="button" class="btn" data-action="create-receipt-link" data-id="${t.id}">Link receipt</button></div>`:''}
  ${transferTargets.length?`<div class="field"><label for="transfer-target">Pair the other side of a transfer</label><select id="transfer-target"><option value="">Choose equal opposite entry</option>${transferTargets.map(x=>option(x.id,`${x.date} · ${x.account_name} · ${x.merchant}`,'')).join('')}</select><p class="help">Checking → savings counts as one contribution. Credit-card payments count as transfers on both accounts.</p></div><button type="button" class="btn small" data-action="create-transfer" data-id="${t.id}">Pair transfer ${icon('arrows',12)}</button>`:'<p class="help">Import the opposite entry from another account to pair a transfer. An unpaired entry marked Transfer is still excluded from spending.</p>'}
  <p class="help" style="margin-top:13px">For a manually marked savings contribution or withdrawal, mark only one side. Pairing transfers handles this automatically.</p></div>
  <details class="details-section"><summary>Original import details</summary><p class="help" style="margin-top:12px">${t.source_file?`${esc(t.source_file)} · CSV row ${t.source_row}`:'Fictional sample transaction'}<br>Original description: ${esc(t.description)}<br>Original transaction date: ${t.transaction_date}<br>Bank ID: ${esc(t.source_id||'Not supplied')}</p><pre>${esc(JSON.stringify(JSON.parse(t.raw_row||'{}'),null,2))}</pre></details>
  <label class="check-row" style="margin-top:22px"><input type="checkbox" name="reviewed" ${t.reviewed?'checked':''}>I’ve reviewed this transaction.</label></div><div class="modal-footer"><button type="button" class="btn" data-action="close-modal">Cancel</button><button type="submit" name="intent" value="rule" class="btn">Save & create rule</button><button type="submit" class="btn primary">Save transaction ${icon('check',13)}</button></div></form>`,true,'Edit transaction');
}
function splitRow(category='',amount=''){return `<div class="split-row"><select name="split_category" aria-label="Split category" required>${catOptions(category)}</select><input name="split_amount" aria-label="Split amount" type="number" step="0.01" min="0.01" value="${esc(amount)}" placeholder="0.00" required><button type="button" class="icon-btn" data-action="remove-split" aria-label="Remove split">${icon('close',12)}</button></div>`;}

function bulkModal(kind){
  let fields='';
  if(kind==='income')fields=`<div class="form-row"><div class="field"><label for="bulk-income-source">Income source</label><select id="bulk-income-source" name="income_source">${option('','Keep source unchanged','')}${Object.entries(state.data.income_sources).map(([key,label])=>option(key,label,'')).join('')}</select></div><div class="field"><label for="bulk-income-frequency">Income timing</label><select id="bulk-income-frequency" name="income_frequency">${option('','Keep timing unchanged','')}${Object.entries(state.data.income_frequencies).map(([key,label])=>option(key,label,'')).join('')}</select></div></div><p class="help">Applies only to the selected income entries. Amounts, notes, dates, and other classifications stay intact.</p>`;
  if(kind==='category')fields=`<div class="field"><label for="bulk-value">Set spending category</label><select name="value" id="bulk-value" required>${catOptions('')}</select></div><p class="help">This replaces category splits on the selected transactions and marks them reviewed. Transaction types stay unchanged.</p>`;
  if(kind==='group')fields=`<div class="field"><label for="bulk-value">Add to group</label><select name="value" id="bulk-value" required><option value="">Choose group</option>${state.data.groups.map(g=>option(g.id,g.name,'')).join('')}</select></div><p class="help">Existing group memberships are preserved.</p>`;
  if(kind==='tag')fields='<div class="field"><label for="bulk-value">Tag to add</label><input name="value" id="bulk-value" required maxlength="60" placeholder="e.g. work"></div><p class="help">Existing tags are preserved.</p>';
  modal(`<form id="bulk-form" data-kind="${kind}">${modalHeader(`Update ${state.selected.size} transactions.`)}<div class="modal-body">${fields}</div>${modalFooter('Apply changes')}</form>`,false,'Bulk edit transactions');
}

function bindDropzone(){
  const zone=$('#dropzone');if(!zone||state.demo)return;
  zone.addEventListener('dragover',e=>{e.preventDefault();zone.classList.add('dragging');});
  zone.addEventListener('dragleave',()=>zone.classList.remove('dragging'));
  zone.addEventListener('drop',e=>{e.preventDefault();zone.classList.remove('dragging');addFiles([...e.dataTransfer.files]);});
}
function addFiles(files){
  if(state.demo)return toast('Switch to your own workspace before importing files.',true);
  let added=0;
  for(const f of files){if(!f.name.toLowerCase().endsWith('.csv')){toast('Please choose CSV files.',true);continue;}if(f.size>8*1024*1024){toast(f.name+' is larger than 8 MB.',true);continue;}if(!state.files.some(x=>x.name===f.name&&x.size===f.size&&x.lastModified===f.lastModified)){state.files.push(f);added++;}}
  if(added){state.importResult=null;renderApp();}
}
async function previewImport(mapping=null,amountSign=null){
  if(!state.importAccount)return toast('Choose or add an account first.',true);
  if(!state.files.length)return toast('Choose a CSV first.',true);
  state.importBusy=true;renderApp();
  try{
    const file=state.files[0],content=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());
    const body={account_id:state.importAccount,filename:file.name,content,provider:state.importProvider};
    if(mapping)body.mapping=mapping;if(amountSign)body.amount_sign=amountSign;
    state.draft=await api('/api/import/preview',body);state.previewPage=0;
    if(!state.draft.filename)state.draft.filename=file.name;
  }catch(e){toast(e.message.includes('encoded')?'Could not read UTF-8 text. Re-export this file as a UTF-8 CSV.':e.message,true);}
  finally{state.importBusy=false;renderApp();}
}

async function handleAction(el,event){
  const action=el.dataset.action;
  if(el.disabled||el.getAttribute('aria-disabled')==='true')return;
  if(action==='history-back'){if(navigation.canGoBack())window.history.back();return;}
  if(action==='income-breakdown'){
    const filters={type:'income'};
    if(el.dataset.kind==='source')filters.incomeSource=el.dataset.value;
    if(el.dataset.kind==='frequency')filters.incomeFrequency=el.dataset.value;
    if(state.page==='patterns'){
      const end=new Date(Number(state.patterns.end_month.slice(0,4)),Number(state.patterns.end_month.slice(5)),0).getDate();
      Object.assign(filters,{allTime:true,dateFrom:state.patterns.start_month+'-01',dateTo:state.patterns.end_month+'-'+String(end).padStart(2,'0')});
    }
    return showTransactions(filters);
  }
  if(action==='finish-reimbursement')return finishReimbursement(el.dataset.id);
  if(action==='complete-reimbursement'){
    el.disabled=true;
    try{
      const result=await api('/api/reimbursements/status',{receipt_id:el.dataset.id,closed:true,expected_remaining:Number(el.dataset.remaining)});
      const id=el.dataset.id,fromEditor=el.dataset.return==='editor';closeModal();await refresh();if(fromEditor)editTx(id);
      toast('Reimbursement marked complete.'+(result.remaining?' '+dollars(result.remaining)+' difference recorded.':''));
    }finally{if(el.isConnected)el.disabled=false;}return;
  }
  if(action==='reopen-reimbursement'){
    await api('/api/reimbursements/status',{receipt_id:el.dataset.id,closed:false});await refresh();editTx(el.dataset.id);
    return toast('Reimbursement reopened for matching.');
  }
  if(action==='open-reimbursement')return openReimbursement(el.dataset.id);
  if(action.startsWith('matcher-')){
    const m=state.matcher;if(!m)return;
    if(action==='matcher-back')return editTx(m.receiptId);
    if(action==='matcher-review-type')return editTx(el.dataset.id);
    if(action==='matcher-retry')return openReimbursement(m.receiptId,true);
    if(action==='matcher-find-rest')return findReimbursementRemainder();
    if(action==='matcher-clear'){invalidateRemainderSuggestions(m);m.allocations={};m.approveRemainder=false;return renderReimbursement();}
    if(action==='matcher-apply-dates'){
      const from=$('#matcher-date-from'),to=$('#matcher-date-to');
      if(!from.reportValidity()||!to.reportValidity())return;
      if(!from.value&&!to.value)return toast('Choose a start or end date, or select All dates.',true);
      if(from.value&&to.value&&from.value>to.value)return toast('The start date must be on or before the end date.',true);
      m.dateFrom=m.appliedFrom=from.value;m.dateTo=m.appliedTo=to.value;m.page=0;
      return openReimbursement(m.receiptId,true);
    }
    if(action==='matcher-prev'||action==='matcher-next'){m.page+=action==='matcher-next'?1:-1;return renderReimbursement();}
    if(action==='matcher-suggestion'){
      const suggestions=Object.keys(m.allocations).length?m.restResult?.suggestions:m.suggestions;
      const suggestion=suggestions?.[Number(el.dataset.index)];if(!suggestion)return;
      m.allocations=ReimbursementMatcher.withSuggestion(m.allocations,suggestion);
      invalidateRemainderSuggestions(m);
      m.approveRemainder=false;m.showSelected=true;m.onlyExpected=false;m.search='';m.page=0;return renderReimbursement();
    }
  }
  if(action==='toggle-view-settings'){
    if(state.viewMenuOpen)return closeViewSettings(true);
    closeFlowFilter();closeIncomeSourceFilter();state.viewMenuOpen=true;renderApp();$('#view-settings-panel input')?.focus({preventScroll:true});return;
  }
  if(action==='close-view-settings')return closeViewSettings(true);
  if(action==='toggle-flow-filter'){
    if(state.flowMenuOpen)return closeFlowFilter(true);
    closeViewSettings();closeIncomeSourceFilter();state.flowMenuOpen=true;renderApp();$('#flow-all')?.focus();return;
  }
  if(action==='toggle-income-source-filter'){
    if(state.incomeSourceMenuOpen)return closeIncomeSourceFilter(true);
    closeFlowFilter();closeViewSettings();state.incomeSourceMenuOpen=true;renderApp();$('#income-filter-all')?.focus({preventScroll:true});return;
  }
  if(action==='close-income-source-filter')return closeIncomeSourceFilter(true);
  if(action==='clear-income-source-filter'){state.incomeSource=[];state.tablePage=0;state.selected.clear();renderApp();$('#income-filter-all')?.focus({preventScroll:true});return;}
  if(action==='close-flow-filter')return closeFlowFilter(true);
  if(action==='clear-flow-filter'){state.flowTypes=[];state.tablePage=0;state.selected.clear();renderApp();$('#flow-all')?.focus();return;}
  if(action==='pattern-window'){state.patternMonths=Number(el.dataset.months);return refresh();}
  if(action==='pattern-prev'||action==='pattern-next'){
    const [year,month]=state.patternEnd.split('-').map(Number);
    const date=new Date(year,month-1+(action==='pattern-next'?1:-1),1);
    const end=`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}`;
    if(end<'1901-01'||end>lastCompletedMonth())return;
    state.patternEnd=end;return refresh();
  }
  if(action==='pattern-latest'){state.patternEnd=lastCompletedMonth();return refresh();}
  if(action==='pattern-month')return navigate('overview',()=>{state.month=el.dataset.month;sessionStorage.setItem('balance-month',state.month);});
  if(action==='pattern-transactions'||action==='pattern-category'||action==='pattern-bucket'){
    const end=new Date(Number(state.patterns.end_month.slice(0,4)),Number(state.patterns.end_month.slice(5)),0).getDate();
    return showTransactions({allTime:true,dateFrom:state.patterns.start_month+'-01',dateTo:state.patterns.end_month+'-'+String(end).padStart(2,'0'),category:el.dataset.category||(el.dataset.bucket==='uncategorized'?'uncategorized':''),bucket:['needs','wants'].includes(el.dataset.bucket)?el.dataset.bucket:'',type:'spending'});
  }
  if(action==='pattern-savings'){
    const end=new Date(Number(state.patterns.end_month.slice(0,4)),Number(state.patterns.end_month.slice(5)),0).getDate();
    return showTransactions({allTime:true,dateFrom:state.patterns.start_month+'-01',dateTo:state.patterns.end_month+'-'+String(end).padStart(2,'0'),savingsDestination:el.dataset.destination||'all'});
  }
  if(action==='clear-savings-destination'){state.savingsDestination='';state.tablePage=0;state.selected.clear();return renderApp();}
  if(action==='pattern-change')return showTransactions({month:state.patterns.end_month,category:el.dataset.category,type:'spending'});
  if(action==='clear-date-range'){state.dateFrom='';state.dateTo='';return renderApp();}

  if(action==='income-transactions')return showTransactions({type:'income'});
  if(action==='overview-month'){state.month=el.dataset.month;sessionStorage.setItem('balance-month',state.month);return refresh();}
  if(action==='owner-scope'){state.owner=el.dataset.owner;sessionStorage.setItem('balance-owner',state.owner);state.tablePage=0;state.selected.clear();return refresh();}
  if(action==='account-transactions')return showTransactions({account:el.dataset.id,allTime:true});
  if(action==='attention')return navigate('review',()=>{state.reviewAllTime=false;state.reviewYear=state.month.slice(0,4);state.reviewTab=el.dataset.tab==='duplicates'?'duplicates':el.dataset.tab==='incoming'?'incoming':'uncategorized';});
  if(action==='reconcile'){const result=await api('/api/reconcile',{});await refresh();return toast(result.paired+' transfers matched. Ambiguous entries remain unpaired.');}
  if(el.tagName==='A')event.preventDefault();
  if(el.disabled)return;
  if(action==='nav'){if(el.dataset.page===state.page)return;return navigate(el.dataset.page,()=>{if(el.dataset.page!=='transactions')resetFilters();});}
  if(action==='menu'){return $('.sidebar').classList.toggle('open');}
  if(action==='month-prev'||action==='month-next'){const [y,m]=state.month.split('-').map(Number);const d=new Date(y,m-1+(action==='month-next'?1:-1),1);state.month=`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`;if(state.page==='review'){state.reviewYear=state.month.slice(0,4);state.reviewAllTime=false;}sessionStorage.setItem('balance-month',state.month);state.tablePage=0;return refresh();}
  if(action==='demo')return navigate('overview',()=>{state.demo=!state.demo;localStorage.setItem('balance-demo',state.demo?'1':'0');state.files=[];state.draft=null;state.importResult=null;state.importAccount='';state.month=thisMonth();resetFilters();});
  if(action==='monthly')return monthlyModal();
  if(action==='all-transactions')return showTransactions();
  if(action==='breakdown'||action==='bucket')return navigate('breakdown',()=>{resetFilters();state.breakdownKind=el.dataset.breakdown||el.dataset.bucket||'needs';});
  if(action==='breakdown-month'){state.month=el.dataset.month;sessionStorage.setItem('balance-month',state.month);window.scrollTo(0,0);return refresh();}
  if(action==='breakdown-ledger'){const kind=el.dataset.ledgerKind||state.breakdownKind;return showTransactions({...(kind==='income'?{type:'income'}:kind==='surplus'?{flowTypes:TransactionFlows.keys(TransactionFlows.groups(state.data.transactions)).filter(id=>['income','expense','refund'].includes(id.split(':')[1]))}:kind==='savings'?{savingsDestination:el.dataset.account||'all'}:{bucket:kind}),...(el.dataset.account&&kind!=='savings'?{account:el.dataset.account}:{}),...(el.dataset.merchant?{search:el.dataset.merchant}:{})});}
  if(action==='category')return showTransactions({category:el.dataset.category});
  if(action==='uncategorized')return showTransactions({category:'uncategorized'});
  if(action==='clear-bucket'){state.bucket='';state.category='';state.tablePage=0;return renderApp();}
  if(action==='clear-filters'){resetFilters();state.allTime=true;return renderApp();}
  if(action==='edit-tx')return editTx(el.dataset.id);
  if(action==='close-modal')return closeModal();
  if(action==='new-account')return newAccount();
  if(action==='new-group')return newGroup();
  if(action==='new-rule')return newRule();
  if(action==='edit-rule')return newRule(state.data.rules.find(r=>r.id===el.dataset.id),true);
  if(action==='mark-rent'){
    $('#tx-category').value='housing';syncCategoryPicker($('#tx-category'));$('#tx-type').value='expense';
    const tags=$('#tx-tags').value.split(',').map(t=>t.trim()).filter(Boolean);
    if(!tags.includes('rent'))tags.push('rent');$('#tx-tags').value=tags.join(', ');
    $('#transaction-form [name=reviewed]').checked=true;
    return toast('Rent selected. Save this payment, or Save & create rule for matching payments.');
  }
  if(action==='rent-preset'){
    $('#rule-category').value='housing';syncCategoryPicker($('#rule-category'));$('#rule-type').value='expense';$('#rule-direction').value='outgoing';
    const tags=$('#rule-tags').value.split(',').map(t=>t.trim()).filter(Boolean);
    if(!tags.includes('rent'))tags.push('rent');$('#rule-tags').value=tags.join(', ');return invalidateRulePreview();
  }
  if(action==='preview-rule'){
    const form=$('#rule-form');if(!form.reportValidity())return;
    const body=ruleFormBody(form),signature=JSON.stringify(body);el.disabled=true;
    try{
      const result=await api('/api/rules/preview',body);
      if(!form.isConnected||JSON.stringify(ruleFormBody(form))!==signature)return;
      state.rulePreviewSig=signature;$('#rule-preview').innerHTML=rulePreviewHTML(result,body);
      form.querySelector('button[type=submit]').disabled=false;
    }finally{if(el.isConnected)el.disabled=false;}return;
  }
  if(action==='new-category')return newCategory();
  if(action==='view-group')return showTransactions({group:el.dataset.id,allTime:true});
  if(action==='export')return download('/api/export');
  if(action==='backup')return download('/api/backup');
  if(action==='browse-files')return $('#csv-files').click();
  if(action==='remove-file'){state.files.splice(Number(el.dataset.index),1);return renderApp();}
  if(action==='preview-import')return previewImport();
  if(action==='cancel-preview'){state.draft=null;state.previewPage=0;return renderApp();}
  if(action==='skip-exact'){state.draft.plan.forEach(r=>{if(r.status==='exact_match')r.decision='skip';});return renderApp();}
  if(action==='preview-prev'||action==='preview-next'){state.previewPage+=action==='preview-next'?1:-1;return renderApp();}
  if(action==='commit-import'){
    if(state.importBusy)return;
    const accepted=$('#accept-errors')?.checked||false;
    if(state.draft.errors.length&&!accepted)return toast('Acknowledge skipping invalid rows before importing.',true);
    state.importBusy=true;renderApp();
    try{const decisions=Object.fromEntries(state.draft.plan.map(r=>[String(r.row),r.decision]));state.importResult=await api('/api/import/commit',{draft_id:state.draft.draft_id,decisions,accept_errors:accepted});state.files.shift();state.draft=null;await refresh(false);const dates=state.data.transactions.map(t=>t.date.slice(0,7)).sort();if(dates.length&&!state.data.transactions.some(t=>t.date.startsWith(state.month))){state.month=dates[dates.length-1];sessionStorage.setItem('balance-month',state.month);await refresh(false);}toast(`${state.importResult.added} added. ${state.importResult.pending?state.importResult.pending+' matches need your review.':'Your import is complete.'}`);}finally{state.importBusy=false;renderApp();}return;
  }
  if(action==='sort-table'){
    const key=el.dataset.sort;setTableSort(state.sortMode===key+'-desc'?key+'-asc':key+'-desc');
    $(`[data-action="sort-table"][data-sort="${key}"]`)?.focus({preventScroll:true});return;
  }
  if(action==='toggle-table-group'){
    const key=el.dataset.groupKey;state.expandedTableGroups.has(key)?state.expandedTableGroups.delete(key):state.expandedTableGroups.add(key);
    renderApp();$$('[data-action="toggle-table-group"]').find(button=>button.dataset.groupKey===key)?.focus({preventScroll:true});return;
  }
  if(action==='expand-table-groups'||action==='collapse-table-groups'){
    if(action==='collapse-table-groups')state.expandedTableGroups.clear();
    else currentTransactionPage().groups?.forEach(group=>state.expandedTableGroups.add(group.id));
    renderApp();$(`[data-action="${action}"]`)?.focus({preventScroll:true});return;
  }
  if(action==='table-prev'||action==='table-next'){state.tablePage=Math.max(0,state.tablePage+(action==='table-next'?1:-1));return renderApp();}
  if(action==='clear-selection'){state.selected.clear();selectionAnchor=null;return renderApp();}
  if(action==='bulk-category'||action==='bulk-group'||action==='bulk-tag'||action==='bulk-income')return bulkModal(action.split('-')[1]);
  if(action==='bulk-reviewed'){await api('/api/transactions/bulk',{ids:[...state.selected],changes:{reviewed:true}});state.selected.clear();await refresh();return toast('Selected transactions marked reviewed.');}
  if(action==='review-year'){state.reviewYear=el.dataset.year;return renderApp();}
  if(action==='review-all-months'){state.reviewAllTime=true;state.tablePage=0;return renderApp();}
  if(action==='review-month'){
    state.reviewAllTime=false;state.month=el.dataset.month;state.reviewYear=state.month.slice(0,4);state.tablePage=0;
    const pending=state.data.transactions.filter(t=>matchesOwner(t)&&t.review_reason&&t.date.startsWith(state.month));
    const matchesTab=t=>({attention:t.review_reason!=='Confirm category',uncategorized:t.review_reason==='Choose category',incoming:t.review_reason==='Confirm transaction type',duplicates:t.duplicate_state==='pending',suggestions:t.review_reason==='Confirm category',all:true})[state.reviewTab];
    if(pending.length&&!pending.some(matchesTab))state.reviewTab=pending.some(t=>t.review_reason!=='Confirm category')?'attention':'suggestions';
    sessionStorage.setItem('balance-month',state.month);return refresh();
  }
  if(action==='review-tab'){state.reviewTab=el.dataset.tab;state.tablePage=0;return renderApp();}
  if(action==='review-duplicates')return navigate('review',()=>{state.reviewAllTime=true;state.reviewTab='duplicates';});
  if(action==='resolve-duplicate'){
    await api('/api/transactions/'+el.dataset.id,{duplicate_state:el.dataset.state},'PATCH');closeModal();await refresh();return toast(el.dataset.state==='excluded'?'Duplicate excluded. The original is unchanged.':'Kept as a separate transaction.');
  }
  if(action==='confirm-income'){await api('/api/transactions/'+el.dataset.id,{reviewed:true},'PATCH');await refresh();return toast('Transaction type confirmed.');}
  if(action==='choose-category')return openCategoryPicker(el);
  if(action==='close-category-picker')return closeCategoryPicker(true);
  if(action==='pick-category'){
    const picker=el.closest('.category-picker'),control=$('[data-category-value]',picker),category=state.data.categories.find(c=>c.id===el.dataset.category);
    if(!category&&el.dataset.category!=='')return;
    control.value=category?.id||'';syncCategoryPicker(control);
    const reviewActions = picker.closest('.review-category-actions');
    if (reviewActions) {
      $$('[data-action="confirm-category"]', reviewActions).forEach(button => {
        button.disabled = !control.value;
      });
    }
    closeCategoryPicker(true);control.dispatchEvent(new Event('change',{bubbles:true}));return;
  }
  if(action==='confirm-category'){
    const id = el.dataset.id;
    const category = $('#review-category-' + id)?.value;
    if (!category) return toast('Choose a category first.', true);
    const remember = el.hasAttribute('data-remember-merchant');
    const buttons = $$('button', el.closest('.review-category-actions'));
    buttons.forEach(button => { button.disabled = true; });
    try {
      const result = await api('/api/transactions/' + id, {category_id: category, reviewed: true, remember}, 'PATCH');
      await refresh();
      if (!remember) return toast('Category saved.');
      const updated = result.merchant_updated;
      if (!updated) return toast('Category and merchant rule saved.');
      return toast(`Merchant rule saved. ${updated} other ${updated === 1 ? 'transaction' : 'transactions'} categorized.`);
    } finally {
      buttons.forEach(button => { button.disabled = false; });
    }
  }
  if(action==='approve-suggestions'){
    const ids=state.data.transactions.filter(t=>matchesOwner(t)&&(state.reviewAllTime||t.date.startsWith(state.month))&&t.review_reason==='Confirm category'&&t.category_id&&t.duplicate_state!=='pending').map(t=>t.id);
    for(let i=0;i<ids.length;i+=1000)await api('/api/transactions/bulk',{ids:ids.slice(i,i+1000),changes:{reviewed:true}});
    await refresh();return toast(`${ids.length} category suggestions confirmed.`);
  }
  if(action==='add-split'){const rows=$('#split-rows');rows.insertAdjacentHTML('beforeend',splitRow());bindCategoryPickers(rows);return;}
  if(action==='remove-split')return el.closest('.split-row').remove();
  if(action==='delete-rule'){await api('/api/rules/'+el.dataset.id,{},'DELETE');await refresh();return toast('Rule removed. Existing categories stay as you set them.');}
  if(action==='remove-link'){await api('/api/links/'+el.dataset.id,{},'DELETE');await refresh();editTx(el.dataset.tx);return toast('Link removed. Check transaction types if needed.');}
  if(action==='create-receipt-link'){
    const target=$('#link-target').value;if(!target)return toast('Choose the purchase this reimburses.',true);
    await api('/api/links',{kind:$('#link-kind').value,from_id:el.dataset.id,to_id:target,amount:$('#link-amount').value});await refresh();editTx(el.dataset.id);return toast('Receipt linked. The purchase’s net cost is updated.');
  }
  if(action==='create-transfer'){
    const id=el.dataset.id,target=$('#transfer-target').value;if(!target)return toast('Choose the opposite transfer entry.',true);
    const tx=state.data.transactions.find(t=>t.id===id),outgoing=tx.amount<0;
    await api('/api/links',{kind:'transfer',from_id:outgoing?id:target,to_id:outgoing?target:id});await refresh();editTx(id);return toast('Transfer paired. Both sides are counted correctly.');
  }
}

function selectTableCheckbox(input,shift=false){
  const page=currentTransactionPage(),scope=tableScrollScope(),id=input.dataset.id;
  if(input.dataset.change==='select-page'||input.dataset.change==='select-table-group'){
    const rows=(input.dataset.change==='select-page'?page.rows:page.groups?.find(group=>group.id===input.dataset.groupKey)?.rows||[]).map(tx=>tx.id);
    const checked=!rows.every(key=>state.selected.has(key));
    rows.forEach(key=>checked?state.selected.add(key):state.selected.delete(key));
    selectionAnchor=null;
  }else{
    const rows=$$('[data-change=select-tx]').map(el=>el.dataset.id);
    state.selected=TableSelection.toggle(rows,state.selected,id,selectionAnchor?.scope===scope?selectionAnchor.id:null,shift);
    selectionAnchor={id,scope};
  }
  renderApp();
  // Rendering replaces the checkbox; retain keyboard focus without scrolling the row.
  const replacement=$$('[data-change="'+input.dataset.change+'"]').find(el=>el.dataset.id===id&&el.dataset.groupKey===input.dataset.groupKey);
  replacement?.focus({preventScroll:true});
}

document.addEventListener('click',event=>{
  const selectionTarget=event.target.closest('.transaction-select-target');
  if(selectionTarget){
    event.preventDefault();
    selectTableCheckbox(selectionTarget.querySelector('input'),event.shiftKey);
    return;
  }
  if(activeCategoryPicker&&!event.target.closest('.category-picker'))closeCategoryPicker();
  if(state.incomeSourceMenuOpen&&!event.target.closest('.income-source-filter'))closeIncomeSourceFilter();
  if(state.flowMenuOpen&&!event.target.closest('.flow-filter'))closeFlowFilter();
  if(state.viewMenuOpen&&!event.target.closest('.view-settings'))closeViewSettings();
  const el=event.target.closest('[data-action]');if(!el)return;
  Promise.resolve(handleAction(el,event)).catch(e=>toast(e.message,true));
});

document.addEventListener('keydown',event=>{
  if(['Enter',' '].includes(event.key)&&event.target.matches('.pattern-pie-slice')){event.preventDefault();event.target.dispatchEvent(new MouseEvent('click',{bubbles:true}));return;}
  if(event.key==='Enter'&&event.target.matches('.matcher-date-range input')){event.preventDefault();$('[data-action=matcher-apply-dates]')?.click();return;}
  if(activeCategoryPicker&&event.target.closest('.category-picker')){
    if(event.key==='Escape'){event.preventDefault();event.stopPropagation();closeCategoryPicker(true);return;}
    const buttons=$$('.category-option',activeCategoryPicker),index=buttons.indexOf(event.target);
    if(['ArrowDown','ArrowUp','Home','End'].includes(event.key)&&buttons.length){
      if(['Home','End'].includes(event.key)&&event.target.matches('input'))return;
      event.preventDefault();
      const next=event.key==='Home'?0:event.key==='End'?buttons.length-1:event.key==='ArrowDown'?(index+1)%buttons.length:index<0?buttons.length-1:(index-1+buttons.length)%buttons.length;
      buttons[next].focus();return;
    }
    if(event.key==='Enter'&&event.target.matches('input')){event.preventDefault();buttons[0]?.click();return;}
  }
  if(event.key==='Escape'&&state.incomeSourceMenuOpen){event.preventDefault();closeIncomeSourceFilter(true);return;}
  if(event.key==='Escape'&&state.viewMenuOpen){event.preventDefault();closeViewSettings(true);return;}
  if(event.key==='Escape'&&state.flowMenuOpen){event.preventDefault();closeFlowFilter(true);}
});
document.addEventListener('focusin',event=>{
  if(activeCategoryPicker&&!event.target.closest('.category-picker'))closeCategoryPicker();
  if(state.incomeSourceMenuOpen&&!event.target.closest('.income-source-filter'))closeIncomeSourceFilter();
  if(state.flowMenuOpen&&!event.target.closest('.flow-filter'))closeFlowFilter();
  if(state.viewMenuOpen&&!event.target.closest('.view-settings'))closeViewSettings();
});

document.addEventListener('change',async event=>{
  const el=event.target,key=el.dataset.change;if(el.closest('#rule-form'))invalidateRulePreview();if(!key)return;
  try{
    if(key==='tx-type'){
      const active=el.value==='income';$('#income-editor').classList.toggle('hidden',!active);
      $$('select',$('#income-editor')).forEach(select=>select.disabled=!active);return;
    }
    if(key==='pattern-include-savings'){
      const previous=capturePatternPie(),scrollY=window.scrollY;
      state.patternIncludeSavings=el.checked;localStorage.setItem('balance-pattern-savings',el.checked?'1':'0');
      renderApp();window.scrollTo({top:scrollY,behavior:'instant'});animatePatternPie(previous);
      $('#pattern-include-savings')?.focus({preventScroll:true});return;
    }
    if(key==='income-detail'){$('.income-equity-note').classList.toggle('hidden',el.value!=='equity');return;}
    if(key.startsWith('matcher-')){
      const m=state.matcher;if(!m)return;
      if(key==='matcher-owner'){
        m.owner=el.value;m.allocations={};m.candidateCache={};m.approveRemainder=false;m.page=0;
        return await openReimbursement(m.receiptId,true);
      }
      if(key==='matcher-date-scope'){
        m.dateScope=el.value;m.allDates=el.value!=='payment';m.page=0;
        if(el.value==='custom'&&!m.appliedFrom&&!m.appliedTo){
          m.dateFrom=m.appliedFrom=m.receipt.date.slice(0,7)+'-01';
          const end=new Date(Number(m.receipt.date.slice(0,4)),Number(m.receipt.date.slice(5,7)),0).getDate();
          m.dateTo=m.appliedTo=m.receipt.date.slice(0,7)+'-'+String(end).padStart(2,'0');
        }
        return await openReimbursement(m.receiptId,true);
      }
      if(key==='matcher-approve-partial'){m.approveRemainder=el.checked;renderReimbursement(el.id);return;}
      if(key==='matcher-fits')m.onlyFits=el.checked;
      if(key==='matcher-expected')m.onlyExpected=el.checked;
      if(key==='matcher-selected')m.showSelected=el.checked;
      if(key==='matcher-expense'){
        invalidateRemainderSuggestions(m);m.approveRemainder=false;
        const tx=matcherSelectedCandidates(m).find(tx=>tx.id===el.dataset.id);
        if(el.checked)m.allocations[tx.id]=(tx.remaining/100).toFixed(2);else delete m.allocations[tx.id];
      }else m.page=0;
      renderReimbursement(el.id);return;
    }
    if(key==='table-sort'){setTableSort(el.value);focusViewSetting(key);return;}
    if(key==='table-group'){
      if(!TableSelection.groupModes.includes(el.value))return;
      state.groupMode=el.value;state.tablePage=0;state.expandedTableGroups.clear();selectionAnchor=null;
      localStorage.setItem('balance-table-grouping',state.groupMode);renderApp();focusViewSetting(key);return;
    }
    if(key==='show-groups'){state.showGroups=el.checked;localStorage.setItem('balance-show-groups',state.showGroups?'1':'0');renderApp();focusViewSetting(key);return;}
    if(key==='income-source-filter'){
      const ids=Object.keys(state.data.income_sources),keys=el.dataset.source==='all'?ids:[el.dataset.source];
      const scroll=$('#income-source-filter-panel .flow-filter-options').scrollTop;
      state.incomeSource=TransactionFlows.toggle(TransactionFlows.incomeSelection(state.incomeSource),keys,el.checked,ids);
      state.tablePage=0;state.selected.clear();renderApp();
      $('#income-source-filter-panel .flow-filter-options').scrollTop=scroll;document.getElementById(el.id)?.focus({preventScroll:true});return;
    }
    if(key==='flow-filter'){
      const groups=TransactionFlows.groups(state.data.transactions),allIds=TransactionFlows.keys(groups),id=el.dataset.flow;
      const ids=id==='all'?allIds:groups.find(group=>group.id===id)?.options.map(option=>option.id)||[id];
      const scroll=$('#flow-filter-panel .flow-filter-options')?.scrollTop||0;
      state.flowTypes=TransactionFlows.toggle(state.flowTypes,ids,el.checked,allIds);
      state.tablePage=0;state.selected.clear();renderApp();
      $('#flow-filter-panel .flow-filter-options').scrollTop=scroll;
      document.getElementById(el.id)?.focus({preventScroll:true});
      return;
    }
    if(key==='pattern-end'){if(!/^\d{4}-(0[1-9]|1[0-2])$/.test(el.value)||el.value<'1901-01'||el.value>lastCompletedMonth())return toast('Choose a completed calendar month.',true);state.patternEnd=el.value;await refresh();}
    if(key==='month'){if(!/^\d{4}-\d{2}$/.test(el.value))return;state.month=el.value;if(state.page==='review'){state.reviewYear=state.month.slice(0,4);state.reviewAllTime=false;}sessionStorage.setItem('balance-month',state.month);state.tablePage=0;state.selected.clear();await refresh();}
    if(key==='filter'){state[el.dataset.key]=el.value;state.tablePage=0;state.selected.clear();renderApp();}
    if(key==='review-all-time'){state.reviewAllTime=el.checked;state.tablePage=0;renderApp();}
    if(key==='all-time'&&state.dateFrom){state.dateFrom='';state.dateTo='';}
    if(key==='all-time'||key==='show-excluded'){state[key==='all-time'?'allTime':'showExcluded']=el.checked;state.tablePage=0;state.selected.clear();renderApp();focusViewSetting(key);}
    if(key==='select-tx'||key==='select-page'||key==='select-table-group')return selectTableCheckbox(el);
    if(key==='import-account'){state.importAccount=el.value;state.importProvider=state.data.accounts.find(a=>a.id===el.value)?.provider||'auto';renderApp();}
    if(key==='import-provider')state.importProvider=el.value;
    if(key==='new-account-provider'&&el.value==='capitalone_bank'&&$('#account-kind').value==='credit')$('#account-kind').value='checking';
    if(key==='new-account-kind'&&['checking','savings'].includes(el.value)&&$('#account-provider').value==='apple')$('#account-provider').value='generic';
    if(key==='import-decision'){state.draft.plan.find(r=>r.row===Number(el.dataset.row)).decision=el.value;renderApp();}
    if(key==='account-owner'){await api('/api/accounts/'+el.dataset.id,{owner:el.value},'PATCH');await refresh();toast('Account ownership updated. Individual overrides are preserved.');}
    if(key==='category-bucket'){await api('/api/categories/'+el.dataset.id,{bucket:el.value},'PATCH');await refresh();toast('Category bucket updated across all months.');}
  }catch(e){toast(e.message,true);}
});
document.addEventListener('change',event=>{if(event.target.id==='csv-files')addFiles([...event.target.files]);});
document.addEventListener('input',event=>{
  const el=event.target;
  if(activeCategoryPicker&&el.matches('.category-panel input')){categoryResults(el.value);return;}
  if(state.matcher&&el.dataset.input?.startsWith('matcher-')){
    if(el.dataset.input==='matcher-date-from'||el.dataset.input==='matcher-date-to'){
      state.matcher[el.dataset.input==='matcher-date-from'?'dateFrom':'dateTo']=el.value;
      const status=$('.matcher-date-status');if(status)status.textContent='Dates changed · apply to update results.';return;
    }
    if(el.dataset.input==='matcher-search'){state.matcher.search=el.value;state.matcher.page=0;}
    else {invalidateRemainderSuggestions(state.matcher);state.matcher.allocations[el.dataset.id]=el.value;state.matcher.approveRemainder=false;}
    renderReimbursement(el.id,el.selectionStart);return;
  }
  if(el.closest('#rule-form'))invalidateRulePreview();
  if(el.dataset.input==='search'){const pos=el.selectionStart;state.search=el.value;state.tablePage=0;state.selected.clear();renderApp();const input=$('#transaction-search');input.focus();input.setSelectionRange(pos,pos);}
});

document.addEventListener('submit',async event=>{
  const form=event.target;if(!(form instanceof HTMLFormElement))return;event.preventDefault();
  const buttons=$$('button[type=submit]',form),fd=new FormData(form),values=Object.fromEntries(fd.entries());
  buttons.forEach(button=>button.disabled=true);
  try{
    if(form.id==='simplefin-connect-form'){
      await api('/api/simplefin/connect',values);
      form.reset();
      try {await api('/api/simplefin/discover',{});}
      finally {await refresh();}
      toast('SimpleFIN connected. Choose which accounts to sync.');
      return;
    }
    if(form.id==='simplefin-discover-form'){
      await api('/api/simplefin/discover',{});await refresh();return;
    }
    if(form.id==='simplefin-sync-form'){
      const bridge=await api('/api/simplefin/sync',{accounts:values});
      await refresh();
      const {added, matched, pending}=bridge.last_result;
      toast(`${added} new transactions.${matched?` ${matched} matched to CSV.`:''} ${pending} held for review.`);
      return;
    }
    if(form.id==='reimbursement-form'){
      const m=state.matcher,totals=ReimbursementMatcher.totals(m.receipt,m.allocations,matcherSelectedCandidates(m));
      if(m.saving)return;
      const intent=event.submitter?.value==='complete'?'complete':'progress';
      if(intent==='progress'&&!totals.canSave)throw new Error('Choose valid allocations within the payment’s remaining amount.');
      if(intent==='complete'&&!ReimbursementMatcher.canFinish(totals,m.receipt,m.approveRemainder))throw new Error('Review the selected amounts and accept any remaining difference before finishing.');
      m.saving=true;m.saveError='';renderReimbursement();
      try{
        const allocations=Object.entries(m.allocations).map(([transaction_id,amount])=>({transaction_id,amount}));
        const result=allocations.length?await api('/api/reimbursements/allocate',{receipt_id:m.receiptId,allocations,mode:intent,accept_difference:m.approveRemainder,expected_remaining:totals.remaining}):
          await api('/api/reimbursements/status',{receipt_id:m.receiptId,closed:true,expected_remaining:totals.remaining});
        const receiptId=m.receiptId;m.saving=false;
        if(intent==='progress'){
          m.allocations={};m.candidateCache={};m.approveRemainder=false;m.showSelected=false;m.existingOpen=true;m.saveError='';
          await refresh();if(state.matcher!==m)return;await openReimbursement(receiptId,true);
          toast('Progress saved. '+(result.remaining?dollars(result.remaining)+' left to match.':'All money linked; ready to mark complete.'));
        }else{
          closeModal();await refresh();editTx(receiptId);
          toast('Reimbursement complete.'+(result.remaining?' '+dollars(result.remaining)+' difference recorded.':''));
        }
      }catch(error){m.saving=false;m.saveError=error.message;renderReimbursement();}
      return;
    }
    if(form.id==='account-form'){const result=await api('/api/accounts',values);state.importAccount=result.id;state.importProvider=values.provider;closeModal();await refresh();toast('Account added. Ready for your CSV.');}
    if(form.id==='group-form'){await api('/api/groups',values);closeModal();await refresh();toast('Group created. Add purchases from Transactions.');}
    if(form.id==='rule-form'){
      const body=ruleFormBody(form);if(JSON.stringify(body)!==state.rulePreviewSig)throw new Error('Preview these matches before saving the rule.');
      const result=await api('/api/rules'+(form.dataset.ruleId?'/'+form.dataset.ruleId:''),body,form.dataset.ruleId?'PATCH':'POST');
      closeModal();await refresh();toast(`Rule saved. ${result.applied} existing transactions updated. Future matching imports will use it.`);
    }
    if(form.id==='category-form'){await api('/api/categories',values);closeModal();await refresh();toast('Category added.');}
    if(form.id==='monthly-form'){await api('/api/monthly-inputs',{month:state.month,owner:state.owner,income:values.income,savings:values.savings});closeModal();await refresh();toast('Monthly income and savings updated.');}
    if(form.id==='people-form'){await api('/api/people',values);await refresh();toast('Names updated.');}
    if(form.id==='mapping-form'){const amountSign=values.amount_sign;delete values.amount_sign;return await previewImport(values,amountSign);}
    if(form.id==='transaction-form'){
      const allocations=$$('.split-row',form).map(row=>({category_id:$('select',row).value,amount:$('input',row).value}));
      await api('/api/transactions/'+form.dataset.id,{owner:values.owner||null,merchant:values.merchant,date:values.date,type:values.type,...(values.type==='income'?{income_source:values.income_source==='auto'?null:values.income_source,income_frequency:values.income_frequency==='auto'?null:values.income_frequency}:{}),category_id:values.category_id,tags:(values.tags||'').split(',').map(s=>s.trim()).filter(Boolean),note:values.note,reviewed:fd.has('reviewed'),expected_reimbursement:fd.has('expected_reimbursement'),remember:fd.has('remember'),group_ids:fd.getAll('groups'),allocations},'PATCH');
      const makeRule=event.submitter?.value==='rule',txId=form.dataset.id;
      closeModal();await refresh();toast('Transaction saved.');
      if(makeRule)newRule(state.data.transactions.find(t=>t.id===txId));
    }
    if(form.id==='bulk-form'){
      const kind=form.dataset.kind,ids=[...state.selected];
      if(kind==='income'){
        const changes={};if(values.income_source)changes.income_source=values.income_source;if(values.income_frequency)changes.income_frequency=values.income_frequency;
        if(!Object.keys(changes).length)throw new Error('Choose an income source or timing to apply.');
        await api('/api/transactions/bulk',{ids,changes});
      }else if(kind==='category')await api('/api/transactions/bulk',{ids,changes:{category_id:values.value,allocations:[],reviewed:true}});
      else for(const id of ids){const tx=state.data.transactions.find(t=>t.id===id);const change=kind==='group'?{group_ids:[...new Set([...tx.group_ids,values.value])]}:{tags:[...new Set([...tx.tags,values.value.trim()])]};await api('/api/transactions/'+id,change,'PATCH');}
      state.selected.clear();closeModal();await refresh();toast(`${ids.length} transactions updated.`);
    }
  }catch(e){if(form.isConnected)formError(form,e);else toast(e.message,true);}
  finally{buttons.forEach(button=>{if(button.isConnected)button.disabled=form.id==='rule-form'&&state.rulePreviewSig!==JSON.stringify(ruleFormBody(form));});}
});

const initialNavigation=navigation.accept(window.history.state)||{view:{page:BalanceNavigation.pages.includes(location.hash.slice(1))?location.hash.slice(1):state.page},scroll:0};
restoreNavigation(initialNavigation).catch(error=>{$('#app').innerHTML=`<section class="error-page"><h1>Let’s reconnect.</h1><p>${esc(error.message)} Make sure the local server is still running, then refresh this page.</p><button class="btn primary" id="retry-load">Try again</button></section>`;$('#retry-load').addEventListener('click',()=>location.reload());});
