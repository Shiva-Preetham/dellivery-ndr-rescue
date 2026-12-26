import {$,api,button,el,locales,notice,options,scenarios,time} from './common.js';

const copy = {
  slots:'Pick a slot|समय चुनें|Slot chunein|நேரம் தேர்வு|సమయం ఎంచుకోండి',
  help:'Human support|सहायता लें|Agent se baat|உதவி|సహాయం',
  stop:'Opt out|संदेश रोकें|Messages roko|நிறுத்து|ఆపండి',
  message:'Type a message|संदेश लिखें|Message likhein|செய்தி எழுதவும்|సందేశం రాయండి',
  confirm:'Confirm|पुष्टि करें|Confirm karein|உறுதி செய்|నిర్ధారించు',
  revise:'Change|बदलें|Badlein|மாற்று|మార్చు',
  morning:'Morning|सुबह|Subah|காலை|ఉదయం',
  afternoon:'Afternoon|दोपहर|Dopahar|மதியம்|మధ్యాహ్నం',
  evening:'Evening|शाम|Shaam|மாலை|సాయంత్రం',
  closedDay:'Unavailable|उपलब्ध नहीं|Available nahi|கிடைக்கவில்லை|అందుబాటులో లేదు',
  waiting:'Waiting for support|सहायता की प्रतीक्षा|Agent ka intezar|உதவிக்காக காத்திருக்கிறோம்|సహాయం కోసం వేచి ఉండండి',
  review:'Under review|जाँच जारी है|Check ho raha hai|சரிபார்க்கப்படுகிறது|పరిశీలనలో ఉంది',
  human:'Support joined|सहायता जुड़ गई|Agent aa gaye|உதவியாளர் இணைந்தார்|సిబ్బంది చేరారు',
  stopped:'Messages stopped|संदेश बंद हैं|Messages band hain|செய்திகள் நிறுத்தப்பட்டன|సందేశాలు ఆపబడ్డాయి',
  resolved:'Shipment updated|अपडेट हो गया|Update ho gaya|புதுப்பிக்கப்பட்டது|నవీకరించబడింది',
  writing:'Checking shipment…|जाँच जारी है|Check ho raha hai|சரிபார்க்கப்படுகிறது|పరిశీలనలో ఉంది',
  closed:'Chat closed|चैट समाप्त|Chat band|உரையாடல் முடிந்தது|చాట్ ముగిసింది'
};
let current, reason=Object.keys(scenarios)[0], busy=false, epoch=0, failures=0;
const tr=key=>copy[key].split('|')[Object.keys(locales).indexOf(current.language)-1];
options($('locale'),locales);
function choose(value){
  reason=value;
  $('subject').textContent=scenarios[value][0];
  $('prompt').textContent=scenarios[value][1];
  for(const child of $('scenarios').children)child.setAttribute('aria-pressed',child.value===value);
}
for(const [key,[name,,path]] of Object.entries(scenarios)){
  const node=button(name,()=>choose(key));
  node.value=key;
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');
  const line=document.createElementNS(icon.namespaceURI,'path');
  line.setAttribute('d',path);
  icon.setAttribute('viewBox','0 0 24 24');
  icon.append(line);
  node.prepend(icon);
  $('scenarios').append(node);
}
choose(reason);
function processing(on){
  busy=on;
  $('typing').hidden=!on||!current;
  for(const n of document.querySelectorAll('button,select')) n.disabled=on;
  $('launch').textContent=on?'Opening…':'Start conversation →';
  if(on)$('thread').scrollTop=$('thread').scrollHeight;
}
function render(data){
  const reset=current?.id!==data.id;
  current=data;
  document.body.classList.add('active');
  if(reset){choose(data.reason);$('text').value='';}
  $('locale').value=data.manual?data.language:'auto';
  $('identity').textContent=data.brand+' · •••• '+data.suffix+' · '+locales[data.language];
  $('welcome').hidden=true;
  for(const key of ['tools','switch','newCase'])$(key).hidden=false;
  const log=$('log');
  log.replaceChildren();
  let last;
  for(const m of data.messages){
    const day=new Date(m.at).toLocaleDateString('en-IN',{day:'numeric',month:'short',timeZone:'Asia/Kolkata'});
    if(day!==last)log.append(el('small',day+' · IST','day'));
    last=day;
    const line=el('div','','bubble '+m.role);
    if(m.role==='operator')line.append(el('strong','Support · '));
    line.append(document.createTextNode(m.text),el('time',time(m.at)));
    log.append(line);
  }
  const state=data.state;
  $('status').textContent=copy[state]?tr(state):'';
  $('actions').replaceChildren();
  if(data.proposal){
    $('actions').append(el('strong',data.proposal));
    for(const decision of ['confirm','revise']){
      $('actions').append(button(tr(decision),()=>send('decision',{decision,revision:data.revision}),decision==='revise'?'quiet':''));
    }
  }
  $('composer').hidden=['stopped','resolved','closed','writing'].includes(state);
  for(const key of ['slots','help','stop']) $(key).textContent=tr(key);
  $('text').placeholder=tr('message');
  $('slots').hidden=!['collect','confirm'].includes(state);
  $('help').hidden=!['collect','confirm','closed'].includes(state);
  $('stop').hidden=state==='stopped';
  $('thread').scrollTop=$('thread').scrollHeight;
}
async function refresh(){
  if(busy||document.hidden)return;
  const tick=++epoch;
  try{
    const data=await api('chat');
    if(tick!==epoch)return;
    const restored=failures>0;
    if(restored){failures=0;notice();}
    if(current&&current.id!==data.id){
      $('picker').close();
      notice('Another tab opened a different chat. Reload to continue.');
      return;
    }
    if(restored||current?.version!==data.version||current?.state!==data.state)render(data);
  }catch(e){
    if(tick!==epoch)return;
    if(e.status===401&&!current)return;
    failures++;
    notice('Updates paused. Check your connection or reload.');
    if(failures>=2)for(const n of document.querySelectorAll('#actions button'))n.disabled=true;
  }
}
async function send(route,fields={}){
  if(busy)return;
  let review=false;
  const launch=route==='start';
  const data=launch?{reason,locale:$('locale').value}:{request_id:crypto.randomUUID(),...fields};
  if(!launch&&route!=='stop')data.version=current.version;
  epoch++;
  processing(true);
  notice();
  try{
    const result=await api(launch?'demo/session':'chat/'+route,data,'POST',current?.id);
    render(result);
    if(route==='messages'&&$('text').value.trim()===fields.text)$('text').value='';
    document.body.classList.remove('choosing');
  }catch(e){
    review=e.code==='NEEDS_REVIEW';
    notice(e.message);
    if(current)$('locale').value=current.manual?current.language:'auto';
  }finally{processing(false);}
  if(current)await refresh();
  // The stored, localized review message takes precedence over a transport alert.
  if(review&&current?.state==='review'&&!failures)notice();
}
$('launch').onclick=$('newCase').onclick=()=>send('start');
$('switch').onclick=()=>document.body.classList.toggle('choosing');
$('locale').onchange=()=>{if(current)send('language',{locale:$('locale').value});};
$('help').onclick=()=>send('help');
$('stop').onclick=()=>send('stop');
$('composer').onsubmit=e=>{
  e.preventDefault();
  const text=$('text').value.trim();
  if(text)send('messages',{text});
};
$('slots').onclick=async()=>{
  notice();
  try{
    const {days,policy_version}=await api('chat/slots');
    $('pickTitle').textContent=tr('slots');
    $('hint').textContent='Asia / Kolkata · IST';
    $('choices').replaceChildren();
    for(const day of days){
      const lang=current.language==='hinglish'?'en':current.language;
      const date=new Date(day.date+'T12:00:00+05:30').toLocaleDateString(lang+'-IN',{weekday:'long',day:'numeric',month:'short',timeZone:'Asia/Kolkata'});
      const row=el('div');
      row.append(el('strong',date));
      if(!day.slots.length)row.append(el('small',tr('closedDay')));
      for(const slot of day.slots)row.append(button(tr(slot),()=>{
        $('picker').close();
        send('selection',{policy_version,date:day.date,slot});
      },'quiet'));
      $('choices').append(row);
    }
    $('picker').showModal();
  }catch(e){notice(e.message);}
};
refresh();
setInterval(()=>{if(current)refresh();},3000);
document.addEventListener('visibilitychange',refresh);
