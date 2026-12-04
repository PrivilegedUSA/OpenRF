'use strict';
(() => {
  const $=id=>document.getElementById('survival-education-'+id);
  if(!$('panel'))return;
  const base='/api/emergency/survival-library/education';
  let status=null,media=null,busy=false,timer=null;
  async function api(path='',body){
    const res=await OpenRFCore.request(base+path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const data=await res.json();if(!res.ok)throw Error(data.error||'Education request failed');return data;
  }
  function controls(){
    const locked=busy||status?.busy||status?.job?.state==='running';
    $('refresh').disabled=busy;$('scan').disabled=locked;$('inventory').disabled=locked||!status?.cli_available||!status?.home_initialized;
    $('import').disabled=$('inventory').disabled||!media||!media.channels.some(c=>c.id===$('channel').value);
    $('path').disabled=locked;$('channel').disabled=locked;
  }
  function paint(){
    const d=status,j=d.job;
    const port=Number.isInteger(d.port)&&d.port>=1&&d.port<=65535?d.port:null;
    const link=$('open');link.hidden=!port||d.service!=='port_responding_unverified';link.href=port?`http://127.0.0.1:${port}/`:'';link.textContent=port?`Open local education server (${port})`:'Open local education server';
    $('status').textContent=`Kolibri CLI ${d.cli_available?'found':'not found'} · home ${d.home_initialized?'initialized':'not initialized'} · ${d.home} · ${d.home_free_bytes===null?'free space unknown':(d.home_free_bytes/1024**3).toFixed(2)+' GiB free on home filesystem'} · port ${port??'invalid configuration'} ${d.service==='port_responding_unverified'?'responding (identity unverified)':'unavailable'}`;
    $('job').textContent=j.channel?`${j.channel} · ${j.state} · ${j.phase}`:'No import started in this OpenRF process.';
  }
  async function refresh(){
    if(busy)return;if(timer!==null){clearTimeout(timer);timer=null;}busy=true;controls();
    try{status=await api();paint();if(status.job.state==='running')timer=setTimeout(refresh,2000);}
    catch(e){status=null;$('open').hidden=true;$('status').textContent=e.message;$('job').textContent='Status unavailable; refresh before starting a new operation.';}
    finally{busy=false;controls();}
  }
  async function inventory(){
    if($('inventory').disabled||!confirm('List channels in the configured local Kolibri installation? Confirm it uses the same OS account and home as your learning server.'))return;
    busy=true;controls();$('channels').replaceChildren();
    try{const d=await api('/inventory',{confirm:true});for(const c of d.channels){const p=document.createElement('p');p.textContent=`${c.position}. ${c.name} · ${c.id}`;$('channels').append(p);}const note=document.createElement('p');note.textContent=d.channels.length?d.note:'No channels listed by this CLI.';$('channels').append(note);}
    catch(e){$('channels').textContent=e.message;}
    finally{busy=false;controls();}
  }
  function clearMedia(){media=null;$('channel').replaceChildren();const o=document.createElement('option');o.value='';o.textContent='Scan export first';$('channel').append(o);$('channel').value='';$('media').textContent='';controls();}
  async function scan(){
    if(busy||status?.busy)return;clearMedia();busy=true;controls();
    try{media=await api('/scan',{path:$('path').value});for(const c of media.channels){const o=document.createElement('option');o.value=c.id;o.textContent=`${c.id} · ${(c.database_bytes/1024**2).toFixed(2)} MiB database`;$('channel').append(o);}$('media').textContent=`${media.channels.length} exported channel databases. ${media.note}`;}
    catch(e){$('media').textContent=e.message;}
    finally{busy=false;controls();}
  }
  async function start(){
    if($('import').disabled||!confirm('Import the entire selected channel from this trusted export into the configured Kolibri home? This may update an existing channel. Confirm adequate content-store space and no other Kolibri management tasks.'))return;
    busy=true;controls();
    try{const job=await api('/import',{confirm:true,path:media.path,channel:$('channel').value});status.job=job;paint();$('channels').replaceChildren();}
    catch(e){$('job').textContent=e.message;busy=false;controls();return;}
    busy=false;await refresh();
  }
  $('refresh').addEventListener('click',refresh);$('inventory').addEventListener('click',inventory);$('scan').addEventListener('click',scan);$('path').addEventListener('input',clearMedia);$('channel').addEventListener('change',controls);$('import').addEventListener('click',start);controls();
})();
