import {$,api,button,el,locales,notice,options,scenarios,time} from './common.js';

const form=$('filters').elements;
options(form.reason,{'':'All scenarios',...Object.fromEntries(Object.entries(scenarios).map(([k,v])=>[k,v[0]]))});
options(form.state,{'':'All states',collect:'Collecting',confirm:'Confirming',writing:'Verifying',review:'Review',waiting:'Waiting',human:'Human',stopped:'Stopped',closed:'Closed',resolved:'Resolved'});
const {auto,...languages}=locales;
options(form.locale,{'':'All languages',...languages});
options(form.urgency,{'':'All deadlines',due:'Due',urgent:'Within 5 min',overdue:'Overdue',posted:'Posted',held:'Held',suppressed:'Suppressed'});

let selected,offset=0,params='',generation=0,delta=0,busy=false,signature='',stale=0;
function login(){
  $('login').hidden=false;
  $('desk').hidden=true;
  selected=null;
  $('detail').replaceChildren(el('h2','Case timeline'));
  $('list').replaceChildren();
  signature='';
}
function tick(){
  for(const node of document.querySelectorAll('[data-due]')){
    const diff=Math.floor((Number(node.dataset.due)-Date.now()-delta)/1000);
    const seconds=Math.abs(diff);
    node.textContent=(diff<0?'Overdue ':'Due ')+Math.floor(seconds/60)+'m '+String(seconds%60).padStart(2,'0')+'s';
    node.classList.toggle('attention',diff<=300);
  }
}
function renderList(result){
  delta=Date.parse(result.server_now)-Date.now();
  $('sync').textContent='Updated '+time(result.server_now)+' IST';
  $('count').textContent=result.total+(result.total===1?' case':' cases');
  $('prev').disabled=offset===0;
  $('next').disabled=offset+25>=result.total;
  const list=$('list');
  const key=JSON.stringify([selected,result.cases]);
  if(list.dataset.key===key)return;
  list.dataset.key=key;
  list.replaceChildren();
  if(!result.cases.length)list.append(el('p','No matching cases. Change the filters or check again later.'));
  for(const c of result.cases){
    const row=button('',async()=>{
      selected=c.id;
      await refresh();
      if(innerWidth<850)$('detail').scrollIntoView();
    },'case');
    row.setAttribute('aria-pressed',selected===c.id);
    const label=el('div');
    label.append(el('strong',c.brand+' · •••• '+c.suffix),el('small',scenarios[c.reason][0]+' · '+locales[c.language]));
    const status=el('div');
    const clock=el('small',c.contact);
    if(['urgent','due','overdue'].includes(c.contact))clock.dataset.due=Date.parse(c.due_at);
    if(c.contact==='posted'){
      const late=Date.parse(c.posted_at)>Date.parse(c.due_at);
      clock.textContent=late?'Posted late':'Posted on time';
      clock.classList.toggle('attention',late);
    }
    status.append(el('span',c.state,'badge '+c.state),clock);
    row.append(label,status);
    list.append(row);
  }
  tick();
}
function totals(m){
  const fields={'Shipments':m.total,'Contacted':m.contacted,'Resolved':m.resolved,'Rescued':m.rescued_pct===null?'—':m.rescued_pct+'%','Median resolution':m.median_minutes===null?'—':m.median_minutes+' min','Handoffs':m.handoffs};
  $('metrics').replaceChildren();
  for(const [name,value] of Object.entries(fields)){
    const item=el('div','', 'panel');
    item.append(el('small',name),el('strong',value));
    $('metrics').append(item);
  }
  $('definition').textContent='All imported shipments · '+m.rescued+' verified reattempts, address or payment changes excluding returns / '+m.total+' shipments. Delivery is unconfirmed. Median from attempt to verification. '+m.unknown+' writes to check · '+m.failed+' failed.';
}
function timeline(c){
  const key=JSON.stringify(c);
  if(key===signature)return;
  signature=key;
  const area=$('detail');
  area.replaceChildren(el('div',scenarios[c.reason][0],'eyebrow'),el('h2',c.brand+' · •••• '+c.suffix),
    el('p',locales[c.language]+' · '+c.state+' · First contact due '+time(c.due_at,true)+' IST'));
  const controls=el('div','','controls');
  if(c.state==='stopped')controls.append(el('p','Messaging disabled by the customer.'));
  else if(c.mine){
    const select=el('select');
    select.setAttribute('aria-label','Approved reply');
    options(select,c.replies);
    controls.append(select,button('Send reply',()=>action(c,'reply',select.value)),button('Release',()=>action(c,'release'),'quiet'));
  }else if(c.claimed&&!c.reclaimable)controls.append(el('p','Another operator owns this case.'));
  else if(!['resolved','closed','writing'].includes(c.state))controls.append(button('Take over',()=>action(c,'claim')));
  area.append(controls);
  for(const op of c.operations){
    const box=el('div','','operation');
    box.append(el('strong',op.action+' · '+op.state));
    if(op.error)box.append(el('small',op.error));
    for(const a of op.attempts)box.append(el('small',time(a.at)+' · '+a.phase+' · '+a.result));
    if(['UNKNOWN','REVIEW'].includes(op.state))box.append(button('Check TMS again',()=>action(c,'verify',op.id),'quiet'));
    area.append(box);
  }
  area.append(el('h3','Conversation & events'));
  for(const event of c.events){
    const node=el('div','','event '+event.role);
    node.append(el('small',time(event.at,true)+' · '+(event.role==='system'?event.kind.replaceAll('_',' '):event.role)),el('div',event.text));
    area.append(node);
  }
}
async function refresh(){
  if(busy||document.hidden)return;
  const ticket=++generation;
  try{
    const [page,m,c]=await Promise.all([api('ops/cases?offset='+offset+'&'+params),api('ops/metrics'),selected?api('ops/cases/'+selected):null]);
    if(ticket!==generation)return;
    $('login').hidden=true;
    $('desk').hidden=false;
    if(stale){notice();signature='';stale=0;}
    renderList(page);
    totals(m);
    if(c)timeline(c);
  }catch(e){
    if(ticket!==generation)return;
    if(e.status===401)return login();
    stale++;
    $('sync').textContent='Updates paused';
    if(stale>1)for(const btn of document.querySelectorAll('#detail button'))btn.disabled=true;
    notice(e.message);
  }
}
async function action(c,verb,value){
  if(busy)return;
  generation++;
  busy=true;
  notice();
  try{
    if(verb==='verify')await api('ops/operations/'+value+'/verify',{});
    else await api('ops/cases/'+c.id+'/'+verb,{version:c.version,reply:value});
  }catch(e){notice(e.message);}
  finally{busy=false;await refresh();}
}
$('login').onsubmit=async e=>{
  e.preventDefault();
  notice();
  try{await api('ops/session',{password:$('password').value});await refresh();}
  catch(e){notice(e.message);}
  finally{$('password').value='';}
};
$('logout').onclick=async()=>{
  generation++;
  try{await api('ops/session',undefined,'DELETE');location.reload();}
  catch(e){notice(e.message);}
};
$('filters').onsubmit=e=>{
  e.preventDefault();
  params=new URLSearchParams(new FormData(e.target)).toString();
  offset=0;
  refresh();
};
$('prev').onclick=()=>{offset=Math.max(0,offset-25);refresh();};
$('next').onclick=()=>{offset+=25;refresh();};
refresh();
setInterval(tick,1000);
setInterval(()=>{if(!$('desk').hidden)refresh();},3000);
document.addEventListener('visibilitychange',refresh);
