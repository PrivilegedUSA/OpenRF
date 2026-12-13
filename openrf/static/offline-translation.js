/* Private local translation; nothing is sent or saved automatically. */
(function(){
  'use strict';
  const LANGUAGES=Object.freeze({en:'English',es:'Spanish',fr:'French',de:'German',it:'Italian',pt:'Portuguese',uk:'Ukrainian',ru:'Russian',ar:'Arabic',zh:'Chinese',ja:'Japanese',ko:'Korean'});
  const PHRASES=Object.freeze([
    ['I need help.','Necesito ayuda.'],['Please call emergency services.','Por favor, llame a los servicios de emergencia.'],
    ['I need a doctor.','Necesito un médico.'],['Someone is injured.','Hay una persona herida.'],
    ['Where is the nearest hospital?','¿Dónde está el hospital más cercano?'],['Where can I find drinking water?','¿Dónde puedo encontrar agua potable?'],
    ['I am lost.','No sé dónde estoy.'],['Is this road open?','¿Está abierta esta carretera?'],
    ['Is it safe to stay here?','¿Es seguro quedarse aquí?'],['I need shelter.','Necesito refugio.'],
    ['Please speak slowly.','Por favor, hable despacio.'],['I do not understand.','No entiendo.'],
    ['Do you speak English?','¿Habla inglés?'],['Can you show me on the map?','¿Puede indicármelo en el mapa?'],
    ['Where is the restroom?','¿Dónde está el baño?'],['Thank you.','Gracias.']
  ].map(Object.freeze));
  function payload(source,target,text,consent){
    if(consent!==true||!Object.hasOwn(LANGUAGES,source)||!Object.hasOwn(LANGUAGES,target)||source===target||typeof text!=='string'||!text.trim()||text.length>2000||/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(text))return null;
    return {source,target,text,consent:true};
  }
  if(typeof module!=='undefined'&&module.exports)module.exports={LANGUAGES,PHRASES,payload};
  if(typeof document==='undefined')return;
  const $=id=>document.getElementById('offline-translation-'+id),panel=$('panel');if(!panel)return;
  const visible=()=>!document.hidden&&panel.isConnected&&!!panel.closest('.page.active')&&!panel.closest('[hidden]');
  let ready=false,busy=false,epoch=0,pending=null;
  const source=$('source'),target=$('target'),input=$('input'),result=$('result'),consent=$('consent'),phrase=$('phrase');
  const setStatus=s=>{$('status').textContent=s;};
  function option(select,value,label){const o=document.createElement('option');o.value=value;o.textContent=label;select.append(o);}
  for(const [code,label] of Object.entries(LANGUAGES)){option(source,code,label);option(target,code,label);}target.value='es';
  option(phrase,'','Choose a phrase');PHRASES.forEach(([en,es],i)=>option(phrase,String(i),`${en} / ${es}`));
  phrase.addEventListener('change',()=>{$('phrase-result').textContent=phrase.value===''?'':PHRASES[Number(phrase.value)].join('\n');});
  function controls(){
    for(const el of [source,target,input,consent,$('transcript')])el.disabled=busy;
    $('check').disabled=busy;$('run').disabled=busy||!ready||!payload(source.value,target.value,input.value,consent.checked);
  }
  function clear(note='Cleared.'){
    epoch++;pending?.abort();pending=null;ready=busy=false;input.value=result.value='';consent.checked=false;phrase.value='';$('phrase-result').textContent='';$('large').checked=false;result.classList.remove('offline-translation-large');$('engine').textContent='Not checked.';source.value='en';target.value='es';setStatus(note);controls();
  }
  async function request(method,body,signal){
    const response=await OpenRFCore.request('/api/device/offline-translation',{method,credentials:'same-origin',cache:'no-store',signal,...(body?{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});
    const data=await response.json();if(!response.ok)throw Error(typeof data.error==='string'?data.error:'Local translation request failed.');return data;
  }
  async function check(){if(!visible()||busy)return;const g=++epoch;busy=true;ready=false;controls();pending=new AbortController();try{const data=await request('GET',null,pending.signal);if(g!==epoch||!visible())return;ready=data.state==='configured';$('engine').textContent=ready?'Executable configured; installed models and offline inference not verified.':data.state==='busy'?'Engine busy; check again later.':'Unavailable: install and configure local Argos Translate and language packs.';}catch{if(g===epoch)$('engine').textContent='Engine check failed.';}finally{if(g===epoch){pending=null;busy=false;controls();}}}
  async function run(){const body=payload(source.value,target.value,input.value,consent.checked);if(!body||!ready||busy||!visible())return;const g=++epoch;busy=true;result.value='';controls();pending=new AbortController();setStatus('Processing locally (up to 60 seconds)…');try{const data=await request('POST',body,pending.signal);if(g!==epoch||!visible())return;if(typeof data.text!=='string'||!data.text.trim()||data.source!==body.source||data.target!==body.target)throw Error('Invalid local translation result.');result.value=data.text;setStatus('Review required: machine translation may be incorrect.');}catch(e){if(g===epoch)setStatus(e.message||'Translation failed.');}finally{if(g===epoch){pending=null;busy=false;consent.checked=false;controls();}}}
  function edited(){result.value='';consent.checked=false;setStatus('Review source text and languages before translating.');controls();}
  input.addEventListener('input',edited);source.addEventListener('change',edited);target.addEventListener('change',edited);consent.addEventListener('change',controls);
  $('transcript').addEventListener('click',()=>{if(!visible()||busy)return;const text=document.getElementById('offline-speech-text')?.value;if(!text||text.length>2000){setStatus('No reviewed English transcription of 2000 characters or fewer available.');return;}input.value=text;source.value='en';if(target.value==='en')target.value='es';edited();});
  $('large').addEventListener('change',()=>result.classList.toggle('offline-translation-large',$('large').checked));
  $('check').addEventListener('click',check);$('run').addEventListener('click',run);$('clear').addEventListener('click',()=>clear());
  const guard=()=>{if(!visible()&&(ready||busy||input.value||result.value||consent.checked||phrase.value||$('large').checked))clear('Workspace hidden; private text discarded.');};
  new MutationObserver(guard).observe(document.getElementById('page-hardware'),{attributes:true,subtree:true,attributeFilter:['class','hidden']});document.addEventListener('visibilitychange',guard);window.addEventListener('pagehide',()=>clear());clear('Idle.');
})();
