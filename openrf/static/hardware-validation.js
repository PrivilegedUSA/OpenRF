'use strict';
(()=>{
  const $=k=>document.getElementById('hw-validation-'+k), status=$('status');
  if(!status)return;
  const path='/api/hardware/validation', outcomes=['pending','blocked','failed','operator_reported_pass'];
  const api=body=>OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  let rows=[],busy=false;
  const selected=()=>rows.find(r=>r.check_key===$('check').value);
  function controls(){for(const k of ['check','outcome','hardware','reference','notes','consent'])$(k).disabled=busy||!selected()&&k!=='check';$('refresh').disabled=busy;$('save').disabled=busy||!selected()||!$('consent').checked;}
  function edit(){const r=selected();$('consent').checked=false;for(const k of ['hardware','reference','notes'])$(k).value=r?.[k]||'';$('outcome').value=r?.outcome||'pending';$('guidance').textContent=r?r.guidance+' · Last recorded: '+(r.updated_at_utc||'never'):'Select a check.';controls();}
  function show(d){if(!d||d.kind!=='OPENRF_HARDWARE_VALIDATION'||d.schema_version!==1||d.hardware_verified!==false||d.control_authorized!==false||d.performs_transmission!==false||!Array.isArray(d.checks)||d.checks.length!==14||new Set(d.checks.map(r=>r.check_key)).size!==14||!d.checks.every(r=>r&&typeof r.check_key==='string'&&Number.isSafeInteger(r.revision)&&r.revision>=0&&outcomes.includes(r.outcome)&&['title','guidance','hardware','reference','notes'].every(k=>typeof r[k]==='string')&&(r.updated_at_utc===null||typeof r.updated_at_utc==='string')))throw Error('Invalid validation checklist.');
    const previous=$('check').value;rows=d.checks;$('check').replaceChildren();for(const [v,t] of [['','Choose a check'],...rows.map(r=>[r.check_key,r.title+' — '+r.outcome.replaceAll('_',' ')])]){const o=document.createElement('option');o.value=v;o.textContent=t;$('check').append(o);}$('check').value=rows.some(r=>r.check_key===previous)?previous:'';
    $('summary').textContent=outcomes.map(o=>o.replaceAll('_',' ')+': '+rows.filter(r=>r.outcome===o).length).join(' · ')+' · No hardware verified by this register.';edit();}
  async function request(body){if(busy)return;busy=true;$('consent').checked=false;controls();try{show(await api(body));status.textContent=body?'Local operator record saved; hardware remains unverified.':'Checklist refreshed; no devices opened.';}catch(e){rows=[];edit();status.textContent=(e.message||'Request failed.')+' Refresh before retrying.';}finally{busy=false;controls();}}
  $('refresh').addEventListener('click',()=>request());$('check').addEventListener('change',edit);$('consent').addEventListener('change',controls);
  for(const k of ['outcome','hardware','reference','notes'])$(k).addEventListener('input',()=>{$('consent').checked=false;controls();});
  $('save').addEventListener('click',()=>{const r=selected();if(busy||!r||!$('consent').checked)return;return request({confirm:true,check_key:r.check_key,revision:r.revision,outcome:$('outcome').value,hardware:$('hardware').value,reference:$('reference').value,notes:$('notes').value});});controls();
})();
