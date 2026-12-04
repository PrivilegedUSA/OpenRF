'use strict';
(() => {
  const el=id=>document.getElementById('ham-ble-'+id);
  const address=el('address'), confirm=el('confirm'), read=el('read'), copy=el('copy'), status=el('status'), result=el('result');
  if (!address||!confirm||!read||!copy) return;
  let busy=false, hz=null;
  const valid=()=>/^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$/i.test(address.value.trim());
  function buttons(){read.disabled=busy||!valid()||!confirm.checked;copy.disabled=busy||!Number.isInteger(hz)||hz<24000000||hz>1766000000;}
  function reset(){hz=null;result.replaceChildren();status.textContent='No current snapshot. Read again after changing the selection.';buttons();}
  address.addEventListener('input',reset);confirm.addEventListener('change',reset);
  read.addEventListener('click',async()=>{
    if(busy||!valid()||!confirm.checked)return;
    busy=true;hz=null;address.disabled=confirm.disabled=true;buttons();result.replaceChildren();status.textContent='Reading paired radio…';
    try{
      const r=await OpenRFCore.request('/api/radio/bluetooth/snapshot',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({address:address.value.trim(),confirm_receive_only:true})});
      if(!r.ok)throw Error(`HTTP ${r.status}`);
      const d=await r.json();status.textContent=`${d.state} · ${d.observed_utc||'No timestamp'} · TX LOCKED${d.note?' · '+d.note:''}`;
      if(d.state!=='reported')return;
      hz=d.frequency_hz;
      for(const line of [`Reported vendor/product: ${d.vendor_id}/${d.product_id} · firmware ${d.firmware_version}`,`Reported channel: ${d.channel_id}`,`Reported channel RX: ${(hz/1e6).toFixed(6)} MHz · ${d.mode}`,`Reported radio state at query: ${d.tx_reported?'TX':d.rx_reported?'RX':'idle'}`]){const p=document.createElement('p');p.textContent=line;result.append(p);}
    }catch(e){hz=null;status.textContent=`Snapshot unavailable: ${e.message} · TX LOCKED`;}
    finally{busy=false;address.disabled=confirm.disabled=false;buttons();}
  });
  copy.addEventListener('click',()=>{if(copy.disabled)return;document.dispatchEvent(new CustomEvent('openrf:ham-copy-frequency',{detail:{frequency_hz:hz,source:'Bluetooth radio snapshot'}}));});
  buttons();
})();
