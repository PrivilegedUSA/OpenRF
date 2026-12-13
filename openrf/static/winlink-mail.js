/* Private local message preparation only; never contacts Pat or a gateway. */
(function(root){'use strict';
const labels=Object.freeze({draft:'Draft',queued_not_sent:'Local outbox — not sent',handed_off_unverified:'Reported handoff — delivery unverified',received_operator_reported:'Manual inbox — operator reported'});
const fields=['address','subject','message','gateway'];
function handoffText(item){return `To: ${item.address}\nSubject: ${item.subject}\n\n${item.message}`;}
function template(kind){return kind==='incident'?'Incident / situation:\nLocation (if appropriate):\nTime and time zone:\nAssistance requested:\nContact / reply plan:\n':'Status:\nLocation (if appropriate):\nTime and time zone:\nNext planned check-in:\n';}
if(typeof module==='object'&&module.exports)module.exports={labels,handoffText,template};if(!root?.document)return;
const $=id=>document.getElementById('winlink-'+id),panel=document.getElementById('ham-panel-winlink'),page=document.getElementById('page-hamradio');if(!panel||!$('form'))return;
let items=[],editing=null,busy=false,generation=0,loaded=false;
const visible=()=>!panel.hidden&&page.classList.contains('active');
const say=s=>{$('status').textContent=s;};
function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
function button(text,fn){const n=node('button',text,'btn outline');n.type='button';n.disabled=busy;n.addEventListener('click',fn);return n;}
function clear(){editing=null;$('form').reset();$('form-title').textContent='New local message';$('type').disabled=busy;}
function controls(){for(const n of panel.querySelectorAll('button,input,textarea,select'))n.disabled=busy;$('type').disabled=busy||!!editing;}
function render(){ $('list').replaceChildren();if(!loaded)return;const selected=items.filter(i=>$('filter').value==='all'||i.state===$('filter').value);
 for(const i of selected){const card=node('section',undefined,'winlink-record');card.append(node('h4',i.subject),node('p',`${labels[i.state]} · ${i.address}`),node('p',`Updated: ${i.updated_at_utc} · Gateway/mode: ${i.gateway||'Not recorded'}`,'small muted'),node('pre',i.message));const a=node('div',undefined,'button-line');
 const act=(action,question)=>{if(!busy&&root.confirm(question))request({action,confirmed:true,id:i.id,revision:i.revision},true);};
 if(['draft','received_operator_reported'].includes(i.state))a.append(button('Edit',()=>{editing=i;$('type').value=i.state==='draft'?'create':'record_incoming';for(const f of fields)$(f).value=i[f];$('confirm').checked=false;$('form-title').textContent='Edit local record';controls();$('address').focus();}));
 if(i.state==='draft')a.append(button('Stage in local outbox',()=>act('queue','Stage locally? Nothing will be sent.')));
 if(i.state==='queued_not_sent'){
 a.append(button('Return to drafts',()=>act('unqueue','Return this unsent record to drafts?')),button('Record manual handoff',()=>act('handoff','Confirm you manually transferred this message into Pat. This does not establish transmission or delivery.')));
 const details=node('details');details.append(node('summary','Reviewed text for manual Pat copy'));const copy=node('textarea',undefined,'field');copy.readOnly=true;copy.rows=6;copy.value=handoffText(i);copy.setAttribute('aria-label','Reviewed message for manual copy');details.append(copy,button('Select text',()=>{copy.focus();copy.select();}));card.append(details);}
 a.append(button('Delete local record',()=>act('delete','Delete this local record? Copies in Pat or backups are not affected.')));card.append(a);$('list').append(card);}
 if(!selected.length)$('list').append(node('p','No matching records.','muted'));}
async function request(body=null,reset=false){if(busy||!visible())return;const token=++generation;busy=true;controls();say('Reading private local mailbox…');try{const options={method:body?'POST':'GET',cache:'no-store'};if(body){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body);}const data=await root.OpenRFCore.requestJSON('/api/radio/winlink',options);if(token!==generation||!visible())return;if(data?.kind!=='WINLINK_LOCAL_MAIL'||!Array.isArray(data.items)||data.items.some(i=>!Object.hasOwn(labels,i.state)))throw Error('Invalid local mailbox response');items=data.items;loaded=true;if(reset)clear();say(`${items.length} / ${data.limit} saved · Pat executable ${data.pat_executable_found?'found on backend PATH (not verified)':'not found on backend PATH'} · gateway and delivery unverified`);}catch(e){if(token===generation&&visible()){say(`Mailbox request unsuccessful: ${e.message}. Refresh before retrying a write.`);}}finally{if(token===generation){busy=false;controls();render();}}}
$('form').addEventListener('submit',e=>{e.preventDefault();if(busy||!$('form').reportValidity())return;const body={action:editing?'update':$('type').value,confirmed:$('confirm').checked};if(editing)Object.assign(body,{id:editing.id,revision:editing.revision});for(const f of fields)body[f]=$(f).value;request(body,true);});
$('refresh').addEventListener('click',()=>request());$('cancel').addEventListener('click',clear);$('filter').addEventListener('change',render);
for(const [id,kind] of [['template','checkin'],['incident','incident']])$(id).addEventListener('click',()=>{if(!$('message').value||root.confirm('Replace the current message text with a blank template?'))$('message').value=template(kind);});
let wasVisible=visible();const observer=new MutationObserver(()=>{const now=visible();if(wasVisible&&!now){generation++;busy=false;loaded=false;items=[];clear();$('filter').value='all';$('list').replaceChildren();controls();say('Load to view private records.');}wasVisible=now;});observer.observe(panel,{attributes:true,attributeFilter:['hidden']});observer.observe(page,{attributes:true,attributeFilter:['class']});
})(typeof window!=='undefined'?window:null);
