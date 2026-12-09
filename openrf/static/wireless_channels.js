'use strict';
(()=>{
  const el=id=>document.getElementById('wireless-channel-'+id);
  if(!el('panel'))return;
  const mode=el('mode'),consent=el('consent'),run=el('run'),clear=el('clear'),status=el('status'),results=el('results');
  const save=el('save');if(save)save.checked=false;
  let generation=0,busy=false;
  function row(title,detail,count,max){
    const box=document.createElement('div');box.className='field-network-row';
    const heading=document.createElement('strong');heading.textContent=title;
    const text=document.createElement('span');text.textContent=detail;box.append(heading,text);
    if(Number.isInteger(count)&&count>=0&&Number.isInteger(max)&&max>0&&count<=max){
      const bar=document.createElement('progress');bar.max=max;bar.value=count;bar.setAttribute('aria-label',title+' access point count');box.append(bar);
    }
    results.append(box);
  }
  const messages={no_linux_wifi:'No Linux Wi-Fi adapter visible. WSL normally cannot access Windows built-in Wi-Fi.',scan_unavailable:'Scan unavailable: check adapter, NetworkManager and permissions.',reported:'Access point distribution reported; cached results possible.',measured:'Driver-reported busy / active counter delta for the current channel only.',tool_unavailable:'Optional iw utility unavailable.',interface_unavailable:'Interface unavailable.',query_failed:'Driver counter query failed.',counters_unavailable_or_changed:'Counters missing, reset, inconsistent or channel changed; utilization unavailable.'};
  mode.addEventListener('change',()=>{consent.checked=false;if(save)save.checked=false;generation++;results.replaceChildren();status.textContent='Select and authorize one measurement.';});
  run.addEventListener('click',async()=>{
    if(busy)return;
    if(!consent.checked){status.textContent='Authorize one measurement first.';return;}
    const selected=mode.value;const body={mode:selected,authorized:true};if(save?.checked)body.save_history=true;if(save)save.checked=false;consent.checked=false;busy=true;run.disabled=true;const current=++generation;results.replaceChildren();status.textContent='Measuring…';
    try{
      const response=await OpenRFCore.request('/api/network/wireless-channels',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
      if(current!==generation)return;
      if(!response.ok){status.textContent=response.status===429?'Wait 15 seconds between scans.':response.status===409?'Another wireless operation is running.':'Measurement rejected.';return;}
      const data=await response.json();if(current!==generation)return;
      if(data.kind!=='WIRELESS_CHANNEL_SNAPSHOT'||data.mode!==selected||typeof data.history_saved!=='boolean')throw Error('Unexpected report');
      const channels=Array.isArray(data.channels)?data.channels:[];
      const max=Math.max(1,...channels.map(c=>Number.isInteger(c.access_points)?c.access_points:0));
      for(const band of ['2.4 GHz','5 GHz','6 GHz']){
        const group=channels.filter(c=>c.band===band);
        if(selected==='scan'&&data.status==='reported'&&!group.length)row(band,'No access points reported; coverage/support not established.');
        for(const c of group)row(`${band} · channel ${c.channel} · ${c.frequency_mhz} MHz`,`${c.access_points} reported APs${c.nearby_center_count!=null?' · '+c.nearby_center_count+' APs on nearby centers (nominal 20 MHz overlap hint)':''}`,c.access_points,max);
      }
      if(data.utilization?.status==='measured')row('Measured busy-time fraction',`${data.utilization.frequency_mhz} MHz · ${data.utilization.busy_percent}% · ${data.utilization.busy_delta_ms}/${data.utilization.active_delta_ms} ms driver counters`);
      if(selected==='scan')row('Measured utilization','Not measured by access point counts.');
      status.textContent=`${messages[data.status]||'Measurement unavailable.'} ${data.interface||''} ${data.platform||''} ${data.observed_at_utc||''} ${data.scan_limit_possible?'Scan result limit may apply. ':''}${data.excluded_records?'Unsupported/invalid records omitted: '+data.excluded_records+'. ':''}Historical snapshot; ${data.history_saved?'saved locally':data.history_status?'not saved: '+data.history_status:'no history saved'}.`;
    }catch(error){if(current===generation)status.textContent='Wireless measurement unavailable.';}
    finally{busy=false;run.disabled=false;}
  });
  clear.addEventListener('click',()=>{generation++;consent.checked=false;if(save)save.checked=false;results.replaceChildren();status.textContent=busy?'Cleared; in-flight measurement will finish.':'Cleared. Saved history is separate.';});
})();
