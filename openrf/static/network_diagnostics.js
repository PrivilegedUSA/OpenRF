'use strict';
/* Phase 3B: explicit bounded active diagnostics, never background probes. */
(()=>{
  const el=id=>document.getElementById(id);
  if(!el('network-diagnostic-panel'))return;
  const kind=el('network-diagnostic-kind'),target=el('network-diagnostic-target'),consent=el('network-diagnostic-consent');
  const save=el('network-diagnostic-save');if(save)save.checked=false;
  const run=el('network-diagnostic-run'),clear=el('network-diagnostic-clear'),status=el('network-diagnostic-status'),results=el('network-diagnostic-results');
  let generation=0,busy=false;
  function row(title,detail){
    const box=document.createElement('div');box.className='field-network-row';
    const heading=document.createElement('strong');heading.textContent=title;
    const text=document.createElement('span');text.textContent=detail;box.append(heading,text);results.append(box);
  }
  const messages={reply_observed:'ICMP reply observed from the tested destination.',no_reply:'No ICMP reply observed; filtering or packet loss may be responsible.',resolved:'System resolver returned addresses; internet availability is not established.',not_resolved:'The system resolver did not return an address.',tool_unavailable:'Required Linux utility unavailable (ping or getent).',execution_unavailable:'Unable to launch the Linux utility.',timeout:'Diagnostic exceeded its time limit; measurements unavailable.',probe_failed:'Diagnostic failed; check Linux permissions and network configuration.',invalid_output:'Unrecognized diagnostic output; measurements unavailable.',gateway_inventory_unavailable:'Default route information unavailable or incomplete.',gateway_ambiguous:'Multiple IPv4 gateways reported. Inspect inventory and ping one authorized IP explicitly.',gateway_not_reported:'No IPv4 gateway reported; an on-link or IPv6 route may exist.'};
  function resetInput(){consent.checked=false;if(save)save.checked=false;target.disabled=kind.value==='gateway';target.placeholder=kind.value==='dns'?'Enter a fully qualified hostname':'Enter one IP address';}
  kind.addEventListener('change',()=>{target.value='';resetInput();});target.addEventListener('input',()=>{consent.checked=false;if(save)save.checked=false;});resetInput();
  run.addEventListener('click',async()=>{
    if(busy)return;
    if(!consent.checked){status.textContent='Authorize this one diagnostic first.';return;}
    const body={kind:kind.value,authorized:true};if(kind.value!=='gateway')body.target=target.value.trim();
    if(save?.checked)body.save_history=true;if(save)save.checked=false;
    consent.checked=false;busy=true;run.disabled=true;const current=++generation;results.replaceChildren();status.textContent='Running one bounded diagnostic…';
    try{
      const response=await OpenRFCore.request('/api/network/diagnostic',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
      const data=await response.json();if(current!==generation)return;
      if(response.status===409){status.textContent='Another diagnostic is running. Try again after it finishes.';return;}
      if(!response.ok){status.textContent='Diagnostic rejected. Check the destination and authorization.';return;}
      if(data.kind!=='ACTIVE_NETWORK_DIAGNOSTIC'||typeof data.history_saved!=='boolean'||data.internet_verified!==false)throw Error('Unexpected report');
      row('Tested destination',data.target||'Not selected');
      if(data.packets_sent!=null)row('ICMP packets',`${data.packets_received} of ${data.packets_sent} replies · ${data.packet_loss_percent}% loss`);
      if(data.latency_ms)row('Round-trip latency',`${data.latency_ms.min} / ${data.latency_ms.average} / ${data.latency_ms.max} ms (min / avg / max)`);
      if(Array.isArray(data.addresses))row('System resolver addresses',`${data.addresses.join(', ')||'None reported'}${data.address_limit_reached?' · list limited':''}${data.elapsed_ms!=null?` · ${data.elapsed_ms} ms elapsed`:''}`);
      status.textContent=`${messages[data.status]||'Diagnostic unavailable.'} ${data.observed_at_utc||''} ${data.history_saved?'Saved locally.':data.history_status?'History not saved: '+data.history_status+'.':'No history saved.'} Internet not verified.`;
    }catch(error){if(current===generation)status.textContent='Diagnostic unavailable. No result recorded.';}
    finally{busy=false;run.disabled=false;}
  });
  clear.addEventListener('click',()=>{generation++;consent.checked=false;if(save)save.checked=false;results.replaceChildren();status.textContent=busy?'Result cleared; in-flight test will finish within its time limit.':'Result cleared. Saved history is separate.';});
})();
