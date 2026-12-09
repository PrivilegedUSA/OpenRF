'use strict';
/* v0.2.101: explicit inventory and field topology planning, never network control. */
(()=>{
  const el=id=>document.getElementById(id);
  if(!el('field-network-panel'))return;
  let busy=false,report=null;
  const create=(tag,cl,value)=>{const node=document.createElement(tag);node.className=cl;node.textContent=value;return node;};
  const bool=value=>value===true?'OS reports yes':value===false?'OS reports no':'Not established';
  function show(){
    const modes=el('field-network-mode-detail'),interfaces=el('field-network-interfaces');
    modes.replaceChildren();interfaces.replaceChildren();
    if(!report)return;
    const mode=el('field-network-mode').value;
    const item=(report.proposed_roles||[]).find(role=>role.id===mode);
    if(item){
      const entry=create('div','field-network-row','');
      entry.append(create('strong','',item.label),
        create('span','',item.description),
        create('small','muted',report.mode_candidates?.[mode]===true?
          'Some OS prerequisites reported. Configuration, security, hardware operation and connectivity are UNVERIFIED.':
          'Required hardware or mode support has not been demonstrated. No network can be started from this panel.'));
      modes.append(entry);
    }
    const candidates=report.interfaces||[];
    if(!candidates.length){
      interfaces.append(create('p','small muted','No Linux-visible wireless interfaces with supported PHY hints were found. WSL may not see Windows wireless adapters.'));
    }
    for(const iface of candidates){
      const row=create('div','field-network-row','');
      row.append(create('strong','',`${iface.name} · ${iface.classification==='halow_driver_candidate'?'Possible HaLow':'Possible regular Wi-Fi'}`),
        create('span','',`Linux PHY ${iface.phy||'unknown'} · OS ${iface.os_operstate||'unknown'}`),
        create('small','muted',`AP: ${bool(iface.os_reports_ap_mode)} · Station: ${bool(iface.os_reports_station_mode)} · simultaneous roles: unverified · remote peer: unverified`));
      interfaces.append(row);
    }
    const known=Object.entries(report.tool_presence||{}).filter(([,present])=>present).map(([name])=>name);
    interfaces.append(create('p','small muted',`Available local network tools: ${known.join(', ')||'none reported'}. Having tools installed is not proof of adapter support.`));
  }
  async function inspect(){
    if(busy)return;busy=true;
    const button=el('field-network-refresh');button.disabled=true;
    el('field-network-status').textContent='Inspecting local Linux interface and supported-mode hints; no radio action…';
    try{
      const response=await OpenRFCore.request('/api/network/field-readiness',{cache:'no-store'});
      if(!response.ok)throw Error(`Host request failed (${response.status})`);
      const data=await response.json();
      if(data.kind!=='PASSIVE_FIELD_NETWORK_FOUNDATION'||data.read_only!==true||
          data.activation_available!==false||data.radio_actions_performed!==false)
        throw Error('Unexpected network readiness format');
      report=data;
      show();
      el('field-network-status').textContent=`Linux-only inspection · ${data.observed_at_utc}. No hotspot, gateway or long-range RF connection was activated.`;
    }catch(error){
      report=null;show();
      el('field-network-status').textContent=`Field networking readiness unavailable: ${error.message}. No configuration changed.`;
    }finally{button.disabled=false;busy=false;}
  }
  el('field-network-refresh').addEventListener('click',inspect);
  el('field-network-mode').addEventListener('change',show);
})();

/* Phase 3A: explicit local network inventory; no background collection. */
(()=>{
  const el=id=>document.getElementById(id);
  if(!el('network-inventory-panel'))return;
  const refresh=el('network-inventory-refresh'),status=el('network-inventory-status'),results=el('network-inventory-results');
  const save=el('network-inventory-save');if(save)save.checked=false;
  let generation=0;
  function row(title,detail){
    const box=document.createElement('div');box.className='field-network-row';
    const heading=document.createElement('strong');heading.textContent=title;
    const text=document.createElement('span');text.textContent=detail;
    box.append(heading,text);results.append(box);
  }
  function display(data){
    results.replaceChildren();
    row('Interfaces',`${data.inventory_status} · address query: ${data.address_status}${data.interface_limit_reached?' · limited inventory':''}`);
    for(const item of data.interfaces){
      const addresses=item.address_reported?(item.addresses.map(a=>`${a.address}/${a.prefix_length}`).join(', ')||'No address reported'):'Address information unavailable';
      row(`${item.name} · ${item.kind}`,`OS state: ${item.operstate} · carrier: ${item.carrier===true?'reported up':item.carrier===false?'reported down':'unknown'} · ${addresses}${item.address_limit_reached?' · address list limited':''}`);
    }
    row('Default routes',`IPv4: ${data.route_status['4']} · IPv6: ${data.route_status['6']} · main routing table only`);
    for(const route of data.default_routes)row(`IPv${route.family} · ${route.interface}`,`${route.gateway||'On-link / no gateway reported'} · metric: ${route.metric??'not reported'}`);
    row('Configured DNS resolver addresses',`${data.resolver_status} · ${data.resolver_addresses.join(', ')||'None reported'} · may be a local stub; not a DNS test`);
  }
  refresh.addEventListener('click',async()=>{
    const current=++generation;refresh.disabled=true;results.replaceChildren();status.textContent='Reading local Linux network configuration…';
    try{
      const wanted=save?.checked===true;if(save)save.checked=false;
      const options=wanted?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({save_history:true}),cache:'no-store'}:{cache:'no-store'};
      const response=await OpenRFCore.request('/api/network/inventory',options);
      if(!response.ok)throw Error('Inventory unavailable');
      const data=await response.json();
      if(current!==generation)return;
      if(data.kind!=='PASSIVE_NETWORK_SNAPSHOT'||data.read_only!==true||data.external_requests!==false||data.connectivity_verified!==false)throw Error('Unexpected report');
      display(data);
      status.textContent=`${data.observed_at_utc} · ${data.platform==='wsl_hint'?'WSL Linux namespace':data.platform==='linux_namespace'?'Linux namespace':'Platform unknown'} · connectivity not tested.${data.history_saved?' Saved locally.':data.history_status?' History not saved: '+data.history_status+'.':''}`;
    }catch(error){if(current===generation){results.replaceChildren();status.textContent='Local inventory unavailable. No configuration changed.';}}
    finally{if(current===generation)refresh.disabled=false;}
  });
  el('network-inventory-clear').addEventListener('click',()=>{generation++;if(save)save.checked=false;refresh.disabled=false;results.replaceChildren();status.textContent='Report cleared. Saved history is separate.';});
})();
