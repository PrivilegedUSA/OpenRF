'use strict';
/* Phase 3D: explicit retrieval and deletion of private historical reports. */
(()=>{
  const el=id=>document.getElementById('network-history-'+id);
  if(!el('panel'))return;
  const results=el('results'),chart=el('comparison'),status=el('status');
  let generation=0,page=1,filters={},busy=false;
  function text(parent,tag,value){const n=document.createElement(tag);n.textContent=String(value);parent.append(n);return n;}
  function bar(parent,label,value,max){
    if(typeof value!=='number'||!Number.isFinite(value)||value<0||value>max||max<=0)return;
    text(parent,'span',label);const b=document.createElement('progress');b.max=max;b.value=value;b.setAttribute('aria-label',label);parent.append(b);
  }
  function box(parent,title){const n=document.createElement('div');n.className='field-network-row';text(n,'strong',title);parent.append(n);return n;}
  function comparisons(records){
    chart.replaceChildren();
    const groups=new Map();
    for(const r of records){const d=r.report;let key;
      if(['ping','gateway'].includes(r.kind)&&d.target&&d.packet_loss_percent!=null)key=`${r.kind} · ${d.target}`;
      if(r.kind==='utilization'&&d.utilization?.status==='measured')key=`Busy time · ${d.platform} · ${d.interface} · ${d.utilization.frequency_mhz} MHz`;
      if(r.kind==='scan'&&d.status==='reported')key=`AP distribution · ${d.platform} · ${d.interface}`;
      if(key){if(!groups.has(key))groups.set(key,[]);groups.get(key).push(r);}
    }
    for(const [key,rows] of groups){if(rows.length<2)continue;
      const section=box(chart,key+' · displayed-page comparison');
      text(section,'span','Historical snapshots; matching labels do not guarantee the same physical network or conditions.');
      const max=Math.max(1,...rows.map(r=>Number.isFinite(r.report.latency_ms?.average)?r.report.latency_ms.average:0));
      const apMax=Math.max(1,...rows.flatMap(r=>(r.report.channels||[]).map(c=>c.access_points||0)));
      for(const r of [...rows].sort((a,b)=>a.id-b.id)){const d=r.report,label=`#${r.id} · ${d.observed_at_utc||r.saved_at_utc}`;
        text(section,'strong',label);
        if(r.kind==='scan'){text(section,'span','Reported AP counts by center frequency; omitted centers are unknown, not zero. Cached results possible.');for(const c of d.channels||[])bar(section,`${c.frequency_mhz} MHz: ${c.access_points} APs`,c.access_points,apMax);}
        else if(r.kind==='utilization')bar(section,`Driver busy time: ${d.utilization.busy_percent}%`,d.utilization.busy_percent,100);
        else {if(d.latency_ms?.average==null)text(section,'span','Average RTT: unavailable');else bar(section,`Average RTT: ${d.latency_ms.average} ms`,d.latency_ms.average,max);bar(section,`Packet loss: ${d.packet_loss_percent}%`,d.packet_loss_percent,100);}
      }
    }
    if(!chart.children.length)text(chart,'p','Load at least two comparable measurements on this page to see historical bars.');
  }
  function render(data){
    results.replaceChildren();comparisons(data.records);
    for(const r of data.records){const d=r.report,n=box(results,`#${r.id} · ${r.kind} · ${d.status||d.inventory_status||'snapshot'}`);
      text(n,'span',`Saved ${r.saved_at_utc} · measured/retrieved ${d.observed_at_utc||'unknown'}`);
      if(d.target)text(n,'span',d.target);if(d.interface)text(n,'span',d.interface);
      const detail=document.createElement('details');text(detail,'summary','View full saved snapshot');text(detail,'pre',JSON.stringify(d,null,2));detail.className='network-history-detail';n.append(detail);
      const del=text(n,'button','Delete snapshot');del.type='button';del.className='btn danger-outline';del.addEventListener('click',()=>{if(confirm(`Delete saved network snapshot #${r.id}?`))remove({id:r.id});});
    }
    status.textContent=`${data.matched} matching · ${data.total}/${data.limit} saved · page ${data.page}. Historical, not live.`;
    el('prev').disabled=data.page<=1;el('next').disabled=data.page*data.page_size>=data.matched;
  }
  async function load(newPage){
    if(busy)return;page=newPage;const current=++generation;busy=true;status.textContent='Reading local saved history…';el('prev').disabled=true;el('next').disabled=true;
    try{const query=new URLSearchParams({...filters,page:String(page)});const response=await OpenRFCore.request('/api/network/history?'+query.toString(),{cache:'no-store'});if(!response.ok)throw Error('History unavailable');const data=await response.json();if(current===generation)render(data);}
    catch(error){if(current===generation){results.replaceChildren();chart.replaceChildren();status.textContent='Saved history unavailable.';}}
    finally{busy=false;}
  }
  async function remove(selection){
    if(busy)return;busy=true;generation++;status.textContent='Deleting selected saved history…';
    try{const response=await OpenRFCore.request('/api/network/history/remove',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...selection,confirmed:true}),cache:'no-store'});if(!response.ok)throw Error('Deletion failed');await response.json();busy=false;await load(1);}
    catch(error){status.textContent='History deletion failed.';}
    finally{busy=false;}
  }
  el('load').addEventListener('click',()=>{if(busy)return;filters={kind:el('kind').value,q:el('query').value.trim(),sort:el('sort').value};load(1);});
  el('prev').addEventListener('click',()=>load(page-1));el('next').addEventListener('click',()=>load(page+1));
  el('prune').addEventListener('click',()=>{const value=el('retention').value;if(confirm(value==='all'?'Delete ALL saved network history?':`Delete saved network snapshots older than ${value} days?`))remove(value==='all'?{all:true}:{older_than_days:Number(value)});});
})();
