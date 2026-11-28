/* Offline coverage planning and verified transfer controls. */
(function(){
  'use strict';
  function plan(rows,mode,selected){
    const chosen=rows.filter(r=>mode==='nation'||selected.includes(mode==='region'?r.region:r.state));
    const active=chosen.filter(r=>r.status==='active');
    const updates=active.filter(r=>r.update==='newer_revision');
    const missing=chosen.filter(r=>r.status==='missing');
    const review=chosen.filter(r=>r.status==='inactive'||r.status==='originals');
    const candidates=[...missing,...updates];
    const known=candidates.filter(r=>r.offer);
    const transfers=known.filter(r=>Number.isSafeInteger(r.offer.download_bytes));
    return {chosen:chosen.length,active:active.length,updates:updates.length,missing:missing.length,review:review.length,
      installed:chosen.reduce((n,r)=>n+(r.bytes||0)+r.original_bytes,0),candidates:candidates.length,
      known:known.length,installedEstimate:known.reduce((n,r)=>n+r.offer.bytes,0),
      transferKnown:transfers.length,transferEstimate:transfers.reduce((n,r)=>n+r.offer.download_bytes,0)};
  }
  function downloadable(rows,mode,selected){return rows.filter(r=>(mode==='nation'||selected.includes(mode==='region'?r.region:r.state))&&r.status==='missing'&&r.offer&&r.offer.sha256&&r.offer.download_bytes===r.offer.bytes);}
  function size(n){if(n===0)return '0 B';const units=['B','KiB','MiB','GiB','TiB'];let i=0;while(n>=1024&&i<units.length-1){n/=1024;i++;}return `${n.toFixed(i?1:0)} ${units[i]}`;}
  if(typeof module!=='undefined'&&module.exports)module.exports={plan,size,downloadable};
  if(typeof document==='undefined')return;
  const el=id=>document.getElementById(id),panel=el('coverage-download-manager');
  if(!panel)return;
  const mode=el('coverage-download-mode'),root=el('coverage-download-choices'),status=el('coverage-download-status'),summary=el('coverage-download-plan');
  let data=null,busy=false,job={status:'idle',items:[]},acting=false,polling=false;
  const start=el('coverage-transfer-start'),pause=el('coverage-transfer-pause'),resume=el('coverage-transfer-resume'),jobStatus=el('coverage-transfer-status'),bar=el('coverage-transfer-progress');
  const selected=()=>[...(selections[mode.value]||[])];
  const running=()=>['running','pausing'].includes(job.status);
  function controls(){start.disabled=acting||running()||!data?.downloads_enabled||!downloadable(data.states,mode.value,selected()).length;pause.disabled=acting||job.status!=='running';resume.disabled=acting||!data?.downloads_enabled||!['paused','failed'].includes(job.status);}
  const selections={state:new Set(),region:new Set()};
  function line(parent,label,value){const row=document.createElement('div');const a=document.createElement('span'),b=document.createElement('strong');a.textContent=label;b.textContent=value;row.append(a,b);parent.append(row);}
  function showPlan(){
    summary.replaceChildren();if(!data)return;
    const p=plan(data.states,mode.value,[...(selections[mode.value]||[])]);
    line(summary,'Selected jurisdictions',`${p.chosen} / ${data.states.length}`);
    line(summary,'Active coverage',String(p.active));line(summary,'Missing coverage',String(p.missing));
    line(summary,'Newer revisions in catalog',String(p.updates));line(summary,'Existing packs needing review',String(p.review));
    line(summary,'Selected local database storage',size(p.installed));
    line(summary,'New / replacement pack size',p.candidates?`${size(p.installedEstimate)} known (${p.known}/${p.candidates} packs)`:'0 B');
    line(summary,'Download size',p.candidates?(p.transferKnown?`${size(p.transferEstimate)} known (${p.transferKnown}/${p.candidates})`:'Not available yet'):'0 B');
    line(summary,'Available coverage-drive space',size(data.free_bytes));
    const ready=downloadable(data.states,mode.value,selected());
    line(summary,'Missing packs ready to download',String(data.downloads_enabled?ready.length:0));
    if(data.downloads_enabled)line(summary,'Download bytes for missing packs',size(ready.reduce((n,r)=>n+r.offer.bytes,0)));
    controls();
  }
  function render(){
    root.replaceChildren();if(!data)return;
    const m=mode.value;el('coverage-download-all').disabled=m==='nation';el('coverage-download-none').disabled=m==='nation';
    const rows=m==='region'?data.regions.map(region=>({key:region,label:region,detail:`${data.states.filter(r=>r.region===region).length} jurisdictions`})):data.states.slice().sort((a,b)=>a.name.localeCompare(b.name)).map(r=>({key:r.state,label:r.name,detail:`${({active:'Active',inactive:'Inactive pack',originals:'Original packs',missing:'Not installed'})[r.status]}${r.vintage?' · '+r.vintage:''}${r.update==='newer_revision'?' · Newer revision available':''}${r.bytes?' · '+size(r.bytes):''}`}));
    if(m==='nation'){const p=document.createElement('p');p.textContent='All 50 states and Washington, DC selected.';root.append(p);}else for(const item of rows){
      const label=document.createElement('label'),input=document.createElement('input'),content=document.createElement('span'),small=document.createElement('small');
      input.type='checkbox';input.checked=selections[m].has(item.key);input.onchange=()=>{if(input.checked)selections[m].add(item.key);else selections[m].delete(item.key);showPlan();};
      content.textContent=item.label;small.textContent=item.detail;content.append(small);label.append(input,content);root.append(label);
    }showPlan();
  }
  async function refresh(){if(busy)return;busy=true;status.textContent='Checking local coverage inventory…';try{
    const res=await fetch('/api/cellular/coverage/downloads/status',{cache:'no-store'});if(!res.ok)throw Error('Inventory unavailable');data=await res.json();
    const count=data.states.filter(r=>r.status==='active').length;
    const source=data.catalog==='openrf-coverage-distribution-draft'?'Local compiler draft; not a public download catalog.':data.catalog==='openrf-coverage-distribution'?(data.downloads_enabled?'Published catalog configured.':'Published catalog; HTTPS source or transport metadata missing.'):'No distribution catalog available yet.';
    status.textContent=`${count} active state packs. ${source}${data.catalog_error?' '+data.catalog_error:''}`;render();
  }catch(e){status.textContent='Could not refresh coverage inventory.';if(!data)summary.replaceChildren();}finally{busy=false;}}
  function showJob(){
    const items=job.items||[],current=items.find(i=>['downloading','hashing','validating','installing','paused','failed'].includes(i.status));
    const done=items.filter(i=>['installed','skipped'].includes(i.status)).length;
    bar.hidden=!current;bar.max=current?.total||1;bar.value=current?.received||0;
    const name=current&&(data?.states.find(r=>r.state===current.state)?.name||current.state);
    jobStatus.textContent=job.status==='idle'?'':`${job.status} · ${done}/${items.length} resolved${current?' · '+name+': '+current.status+' · '+size(current.received)+' / '+size(current.total)+(current.message?' · '+current.message:''):''}`;
    controls();
  }
  async function poll(){if(polling)return;polling=true;try{
    const r=await fetch('/api/cellular/coverage/downloads/job',{cache:'no-store'});if(!r.ok)throw Error('Job status unavailable');
    const old=job.status;job=await r.json();showJob();
    if(['running','pausing'].includes(old)&&!running()){await refresh();if(job.status==='complete')el('cellular-reload')?.click();}
  }catch(e){jobStatus.textContent='Transfer status unavailable; refresh to reconnect.';}finally{polling=false;}}
  async function action(name,body){if(acting)return;acting=true;controls();try{
    const r=await fetch('/api/cellular/coverage/downloads/'+name,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirm:true,...body})});const result=await r.json();if(!r.ok)throw Error(result.error||'Transfer request failed');job=result;showJob();if(job.status==='complete'){await refresh();el('cellular-reload')?.click();}
  }catch(e){jobStatus.textContent=e.message;}finally{acting=false;controls();}}
  start.onclick=()=>{if(!data)return;const rows=data.states.filter(r=>mode.value==='nation'||selected().includes(mode.value==='region'?r.region:r.state));const ready=downloadable(data.states,mode.value,selected());if(ready.length&&window.confirm(`Download ${ready.length} missing coverage pack(s)? Existing packs will be kept.`))action('start',{states:rows.map(r=>r.state)});};
  pause.onclick=()=>action('pause',{});resume.onclick=()=>action('resume',{});
  setInterval(()=>{if(panel.open||running())poll();},2000);
  mode.onchange=render;el('coverage-download-all').onclick=()=>{if(!data||mode.value==='nation')return;const m=mode.value;selections[m]=new Set(m==='region'?data.regions:data.states.map(r=>r.state));render();};
  el('coverage-download-none').onclick=()=>{if(mode.value==='nation')return;selections[mode.value].clear();render();};
  el('coverage-download-refresh').onclick=()=>{refresh();poll();};panel.addEventListener('toggle',()=>{if(panel.open){refresh();poll();}});
})();
