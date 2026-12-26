export const $ = id => document.getElementById(id);
export const locales = {auto:"Auto detect",en:"English",hi:"हिन्दी",hinglish:"Hinglish",ta:"தமிழ்",te:"తెలుగు"};
export const scenarios = {
  CUSTOMER_NOT_REACHABLE:["Customer unreachable","Choose another time for a missed delivery.","M7 3H4q-2 0-1 5 3 10 13 13 5 1 5-1v-4l-5-2-2 2-6-6 2-2zM15 4l6 6m0-6-6 6"],
  ADDRESS_ISSUE:["Address issue","Correct the address with a landmark and PIN.","M12 22S4 14 4 9a8 8 0 1 1 16 0q0 5-8 13ZM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0"],
  CUSTOMER_REFUSED:["Customer refused","Clarify whether to keep the order or return it.","M3 9h12a6 6 0 0 1 0 12H9M9 3 3 9l6 6"],
  FUTURE_DELIVERY_REQUESTED:["Future delivery","Find an eligible day and delivery window.","M3 5h18v16H3zM7 3v4m10-4v4M3 11h18m-13 5h4"],
  COD_NOT_READY:["Cash not ready","Explore switching from cash to online payment.","M3 5h18v15H3zM3 10h18m-14 5h3"]
};
export const el = (tag, text='', cls='') => {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = cls;
  return node;
};
export function button(label, action, cls=''){
  const node=el('button',label,cls);
  node.type='button';
  node.onclick=action;
  return node;
}
export function options(node,entries){
  for(const [key,text] of Object.entries(entries)) node.add(new Option(text,key));
}
export function notice(message=''){
  $('notice').textContent=message;
  $('notice').hidden=!message;
}
export function time(value,day=false){
  return new Date(value).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',...(day?{day:'numeric',month:'short'}:{}),hour:'numeric',minute:'2-digit'});
}
const errors={
  LOGIN_FAILED:'Check the operator password.',
  SESSION_REQUIRED:'Session expired. Please sign in again.',
  NO_FRESH_CASE:'No unused shipment is ready. Try a different scenario or retry in a moment.',
  STALE_VIEW:'This case changed. Read the latest messages before continuing.',
  CASE_CHANGED:'Another tab opened a different chat. Reload before sending.',
  INVALID_SLOT:'That window has expired. Please pick again.',
  RATE_LIMIT:'Temporarily busy. Wait a minute before trying again.',
  NEEDS_REVIEW:'We could not verify the change. Support needs to check the shipment.'
};
export async function api(path, data, method=data?'POST':'GET',caseId=''){
  const r=await fetch('/api/'+path,{method,headers:{'X-NDR':'1','X-Case':caseId,'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,signal:AbortSignal.timeout(45000)});
  const result=await r.json();
  if(!r.ok){
    const error=new Error(errors[result.error?.code]||'Request failed. Refresh to check the latest state.');
    error.status=r.status;
    error.code=result.error?.code;
    throw error;
  }
  return result;
}
