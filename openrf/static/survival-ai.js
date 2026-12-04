'use strict';
(() => {
  const $=id=>document.getElementById('survival-ai-'+id);
  if(!$('panel'))return;
  const base='/api/emergency/survival-library';
  const selected=new Map();let busy=false,searchSequence=0,refreshSequence=0;
  const historyEnabled=!!document.querySelector?.('#survival-ai-history');let lastAnswer=null,historyBusy=false,historyItems=[],historyReady=false;
  async function api(path,body){
    const reply=await OpenRFCore.request(base+path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const data=await reply.json();if(!reply.ok)throw Error(data.error||'Local request failed');return data;
  }
  function controls(){ $('ask').disabled=busy||historyBusy; $('ask').textContent=busy?'Working locally…':'Ask local model'; $('refresh').disabled=busy; $('model').disabled=busy; $('clear-answer').disabled=busy||historyBusy; $('search-text').disabled=busy||historyBusy; $('clear-index').disabled=busy||historyBusy; $('consent').disabled=busy; if(historyEnabled)$('save').disabled=busy||historyBusy||!lastAnswer||!!lastAnswer.saved_id; }
  async function refresh(){
    const seq=++refreshSequence;$('status').textContent='Checking loopback services…';
    try{const data=await api('/ai/status');if(seq!==refreshSequence)return;const prior=$('model').value;$('model').replaceChildren();
      const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Select installed local model';$('model').append(placeholder);
      for(const model of data.models){const o=document.createElement('option');o.value=model.name;o.textContent=`${model.name} (${(model.size_bytes/1024**3).toFixed(2)} GiB on disk)`;$('model').append(o);}
      $('model').value=data.models.some(m=>m.name===prior)?prior:(data.models.length===1?data.models[0].name:'');
      $('status').textContent=`Ollama: ${data.ollama} · CLI ${data.ollama_cli?'found':'not found'} · ${data.architecture} · ${data.memory_bytes?`${(data.memory_bytes/1024**3).toFixed(1)} GiB total RAM`:'RAM unknown'}. ${data.models.length?data.models.length+' installed local model(s).':'No installed local models. Open Manage models to download one.'} PDF text extraction: ${data.pdf_text_available?'available':'requires poppler-utils'}. Model speed and memory fit are not verified.`;
    }catch(e){$('status').textContent=e.message;$('model').replaceChildren();}finally{controls();}
  }
  function selection(){ $('selection').textContent=selected.size?`Selected (${selected.size}/4): ${[...selected.keys()].join(' · ')}`:'No reference files selected. Up to four may be selected.'; }
  async function find(){
    const seq=++searchSequence;const query=encodeURIComponent($('find').value);$('files').replaceChildren();
    try{const pages=await Promise.all(['text','html','pdf','epub','zim'].map(f=>api(`?q=${query}&format=${f}`)));if(seq!==searchSequence)return;
      for(const file of pages.flatMap(p=>p.resources).filter(r=>r.availability==='present')){
        const row=document.createElement('label'),box=document.createElement('input');box.type='checkbox';box.checked=selected.has(file.relative_path);
        box.addEventListener('change',()=>{if(box.checked){if(selected.size>=4&&!selected.has(file.relative_path)){box.checked=false;return;}selected.set(file.relative_path,{file:file.relative_path,revision:file.revision});}else selected.delete(file.relative_path);selection();});
        row.append(box,document.createTextNode(' '+file.relative_path));$('files').append(row);
      }
      if(pages.some(p=>p.has_more)){const p=document.createElement('p');p.textContent='Showing first 100 matches per format. Narrow your search.';$('files').append(p);}
    }catch(e){if(seq===searchSequence)$('selection').textContent=e.message;}
  }
  function revealOutput(){ const output=$('output'); if(output?.getClientRects?.().length)output.scrollIntoView({block:'nearest'}); }
  function clearAnswer(showPlaceholder=true){ lastAnswer=null;if(historyEnabled){$('save-status').textContent='';controls();} $('sources').replaceChildren(); $('result-status').textContent=showPlaceholder?'No answer yet.':''; $('answer').textContent=''; }
  function showSources(sources){
    for(const source of sources){const d=document.createElement('details'),title=document.createElement('summary'),p=document.createElement('p');
      const location=source.page?` · page ${source.page}`:Number.isInteger(source.chapter)?` · chapter ${source.chapter+1}`:'';
      title.textContent=`[${source.id}] ${source.title}${location}`;p.textContent=source.text;d.append(title,p);
      if(source.kind==='document'){const a=document.createElement('a'),q='?file='+encodeURIComponent(source.title)+'&revision='+encodeURIComponent(source.revision);
        a.href=base+(source.format==='pdf'?'/document/media'+q+(source.page?'#page='+source.page:''):'/document'+q+(Number.isInteger(source.chapter)?'&chapter='+source.chapter:''));
        a.target='_blank';a.rel='noopener noreferrer';a.textContent=source.format==='pdf'?'Open original PDF page':'Open indexed source text (JSON)';d.append(a);}
      else if(source.kind==='zim'){const b=document.createElement('button');b.type='button';b.className='btn outline';b.textContent='Open original ZIM article';b.addEventListener('click',()=>{document.dispatchEvent(new CustomEvent('openrf:survival-source-open',{detail:{archive:source.archive,root:source.root,fingerprint:source.fingerprint,path:source.path,title:source.title}}));});d.append(b);const a=document.createElement('p');a.textContent=source.archive;d.append(a);}
      else if(source.kind==='handbook'&&/^https:\/\//.test(source.reference||'')){const a=document.createElement('a');a.href=source.reference;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Original publisher (online)';d.append(a);}
      if(source.notice||source.truncated){const n=document.createElement('p');n.textContent=(source.notice||'Search was limited.')+(source.truncated?' Coverage may be incomplete.':'');d.append(n);}$('sources').append(d);
    }
  }
  async function searchText(){
    if(busy||historyBusy||!$('question').value.trim())return;
    if(!confirm('Search selected local references and cache extracted PDF/EPUB text in the private library database? No AI or internet request is used; selected ZIMs use temporary local Kiwix readers.'))return;
    busy=true;controls();clearAnswer(false);$('result-status').textContent='Extracting and searching local text…';$('answer').textContent='Searching your selected local references…';revealOutput();
    try{const result=await api('/ai/search',{confirm:true,question:$('question').value,files:[...selected.values()],handbook:$('handbook').checked});
      $('result-status').textContent=result.state==='no_sources'?'No matching references in the searched text.':`Found ${result.sources.length} ranked excerpts (up to six). No AI used.`; $('answer').textContent=result.state==='no_sources'?'No matching text excerpts were found in the selected local references. Review the query, handbook toggle or selected files and try again.':'Open the source excerpts below to review the matching local text.'; if(result.notices?.length)$('result-status').textContent+=' · '+result.notices.join(' · ');showSources(result.sources);
    }catch(e){$('result-status').textContent=e.message;$('answer').textContent='The local text search could not be completed.';}finally{busy=false;controls();revealOutput();}
  }
  async function clearIndex(){
    if(busy||historyBusy||!confirm('Clear cached extracted PDF/EPUB text for all library folders? Original files are retained.'))return;
    busy=true;controls();clearAnswer(false);$('result-status').textContent='Clearing extracted-text cache…';$('answer').textContent='Waiting for the cache clear operation to finish…';revealOutput();try{const result=await api('/ai/clear-index',{confirm:true});$('result-status').textContent=`Cleared ${result.cleared} cached reference entries.`;$('answer').textContent='The extracted-text cache was cleared. Original files were not changed.';}catch(e){$('result-status').textContent=e.message;$('answer').textContent='Unable to clear the extracted-text cache.';}finally{busy=false;controls();revealOutput();}
  }
  async function ask(){
    if(busy||historyBusy)return;
    const problem=!$('model').value?'No local model selected. Check local services & models or open Manage models to install one.':!$('question').value.trim()?'Enter a question first.':!$('consent').checked?'Check the local AI confirmation box above the Ask button first.':null;
    if(problem){clearAnswer(false);$('result-status').textContent=problem;revealOutput();return;}
    busy=true;controls();clearAnswer(false);$('result-status').textContent='Generating locally. This can be slow on a Raspberry Pi.';$('answer').textContent='Waiting for the local model to respond…';revealOutput();
    const question=$('question').value,model=$('model').value;
    try{const result=await api('/ai/ask',{confirm:true,model,question,files:[...selected.values()],handbook:$('handbook').checked});
      $('answer').textContent=result.answer||'The local model returned no answer text.';$('result-status').textContent=result.state==='no_sources'?'No matching references.':`AI-generated, not verified.${result.citation_warning?' Missing or invalid source IDs; do not rely on this answer.':''} Read the excerpts below.`;
      if(result.notices?.length)$('result-status').textContent+=' · '+result.notices.join(' · ');showSources(result.sources);
      if(historyEnabled&&result.state==='answered'){lastAnswer={question,model,result,saved_id:result.saved_id};$('save-status').textContent=result.saved_id?'Automatically saved locally.':result.save_error||'Not saved. Use Save response to keep this answer.';if(result.saved_id)await loadHistory();}
    }catch(e){$('result-status').textContent=e.message;$('answer').textContent='The local model request failed before an answer was returned.';}finally{busy=false;controls();revealOutput();}
  }
  $('refresh').addEventListener('click',refresh);$('model').addEventListener('change',controls);$('find-button').addEventListener('click',find);$('clear').addEventListener('click',()=>{selected.clear();selection();find();});$('ask').addEventListener('click',ask);$('clear-answer').addEventListener('click',()=>clearAnswer(true));$('search-text').addEventListener('click',searchText);$('clear-index').addEventListener('click',clearIndex);$('consent').checked=false;clearAnswer(true);controls();
  function renderHistory(){
    const query=$('history-search').value.trim().toLowerCase();$('history-list').replaceChildren();
    const items=historyItems.filter(item=>(item.question+' '+item.model).toLowerCase().includes(query));
    $('history-status').textContent=`${items.length} matching · ${historyItems.length} saved response(s).`;
    for(const item of items){
      const card=document.createElement('article');card.className='emergency-record';
      const q=document.createElement('strong');q.textContent=item.question;q.style.overflowWrap='anywhere';
      const meta=document.createElement('p');meta.className='small muted';meta.textContent=`${new Date(item.saved_at).toLocaleString()} · ${item.model}`;
      const actions=document.createElement('div');actions.className='button-line';
      const open=document.createElement('button');open.type='button';open.className='btn outline';open.textContent='View response';open.addEventListener('click',()=>historyAction('open',item.id));
      const remove=document.createElement('button');remove.type='button';remove.className='btn ghost';remove.textContent='Delete';remove.addEventListener('click',()=>{if(remove.textContent==='Delete'){remove.textContent='Confirm delete';return;}historyAction('delete',item.id);});
      actions.append(open,remove);card.append(q,meta,actions);$('history-list').append(card);
    }
  }
  async function loadHistory(){
    try{const d=await api('/ai/history');historyItems=d.items;historyReady=true;$('auto-save').checked=d.auto_save;$('auto-save').disabled=false;$('history-settings-status').textContent=d.auto_save?'Auto-save enabled.':'Auto-save off.';renderHistory();}
    catch(e){historyReady=false;$('auto-save').disabled=true;$('history-settings-status').textContent='History setting unavailable.';$('history-status').textContent=e.message;}
  }
  async function historyAction(action,id){
    if(busy||historyBusy)return;historyBusy=true;controls();
    try{
      if(action==='save'){
        const snapshot=lastAnswer;if(!snapshot||snapshot.saved_id)return;
        const d=await api('/ai/history/save',{confirm:true,question:snapshot.question,model:snapshot.model,result:snapshot.result});snapshot.saved_id=d.id;$('save-status').textContent='Saved locally.';await loadHistory();
      }else if(action==='open'){
        const d=await api('/ai/history/open',{confirm:true,id});clearAnswer(false);$('answer').textContent=d.result.answer;$('result-status').textContent=`Saved response · ${d.model} · ${new Date(d.saved_at).toLocaleString()} · AI-generated, not verified.${d.result.citation_warning?' Missing or invalid source IDs.':''} Question: ${d.question}`;
        if(d.result.notices?.length)$('result-status').textContent+=' · '+d.result.notices.join(' · ');showSources(d.result.sources);lastAnswer={question:d.question,model:d.model,result:d.result,saved_id:d.id};$('save-status').textContent='Saved snapshot. No model request was made.';revealOutput();
      }else if(action==='delete'){
        await api('/ai/history/delete',{confirm:true,id});if(lastAnswer?.saved_id===id){lastAnswer.saved_id=null;$('save-status').textContent='Deleted from saved history.';}await loadHistory();
      }
    }catch(e){$(action==='save'?'save-status':'history-status').textContent=e.message;}finally{historyBusy=false;controls();}
  }
  if(historyEnabled){
    $('save').addEventListener('click',()=>historyAction('save'));$('history-refresh').addEventListener('click',loadHistory);$('history-search').addEventListener('input',()=>{if(historyReady)renderHistory();});
    $('auto-save').addEventListener('change',async()=>{const value=$('auto-save').checked;$('auto-save').disabled=true;try{await api('/ai/history/settings',{confirm:true,auto_save:value});}catch(e){await loadHistory();$('history-settings-status').textContent='Setting not changed: '+e.message;return;}await loadHistory();});
    loadHistory();
  }
  // Model management is opt-in; no startup download, removal, or polling.
  if (!$('model-manager')) return;
  let managerBusy=false, managerData=null, managerTimer=null;
  function managerControls(){
    const locked=managerBusy||!managerData?.ready||managerData?.busy||managerData?.job?.state==='running';
    const preset=managerData?.presets?.find(p=>p.name===$('preset').value);
    $('pull').disabled=locked||!preset||!!preset.installed||!$('pull-consent').checked;
    $('remove').disabled=locked||!managerData?.models?.some(m=>m.name===$('remove-model').value);
    $('manager-refresh').disabled=managerBusy;
  }
  function optionList(node,items,label){
    const prior=node.value;node.replaceChildren();const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent=label;node.append(placeholder);
    for(const item of items){const o=document.createElement('option');o.value=item.name;o.textContent=item.label;node.append(o);}
    node.value=items.some(p=>p.name===prior)?prior:'';
  }
  async function refreshManager(){
    if(managerBusy)return;
    if(managerTimer!==null){clearTimeout(managerTimer);managerTimer=null;}
    managerBusy=true;managerControls();
    try{
      const previous=managerData?.job?.state;
      managerData=await api('/ai/models');
      const d=managerData,j=d.job||{};
      $('manager-status').textContent=`Ollama: ${d.ready?'responding':'unavailable'} · ${d.memory_bytes?(d.memory_bytes/1024**3).toFixed(1)+' GiB total RAM':'RAM unknown'} · Model-store free space not verified.`;
      optionList($('preset'),d.presets.map(p=>({name:p.name,label:`${p.name} · ~${(p.estimated_bytes/1e9).toFixed(2)} GB · ${p.planning_ram_gib} GiB RAM planning target · ${p.installed?'installed':p.memory_fit==='planning_fit'?'within RAM planning target':p.memory_fit==='unknown'?'RAM unknown':'below RAM target'} · ${p.note}`})),'Select suggested model');
      optionList($('remove-model'),d.models.map(m=>({name:m.name,label:`${m.name} · ${(m.size_bytes/1024**3).toFixed(2)} GiB on disk`})), 'Select installed model');
      const progress=$('model-progress'),show=j.state==='running'&&Number.isFinite(j.blob_total)&&j.blob_total>0;
      progress.hidden=!show;progress.value=show?Math.floor(j.blob_completed/j.blob_total*100):0;
      $('model-job').textContent=j.model?`${j.model} · ${j.state} · ${j.phase||''}${show?' · current blob '+progress.value+'%':''}`:'No download started in this OpenRF process.';
      if(j.state==='running')managerTimer=setTimeout(refreshManager,1500);
      else if(previous==='running'||j.state==='complete')await refresh();
    }catch(e){managerData=null;$('manager-status').textContent=e.message;$('model-progress').hidden=true;$('model-job').textContent='Status unavailable; refresh to check inventory.';}
    finally{managerBusy=false;managerControls();}
  }
  async function modelAction(action){
    if(managerBusy||!managerData?.ready||managerData.busy||managerData.job?.state==='running')return;
    const model=$(action==='pull'?'preset':'remove-model').value;
    if(!model)return;
    const preset=managerData.presets.find(p=>p.name===model);
    if(action==='pull'&&(!preset||preset.installed))return;
    if(action==='remove'&&!managerData.models.some(m=>m.name===model))return;
    if(action==='pull'&&!$('pull-consent').checked)return;
    if(action==='remove'&&!confirm(`Remove ${model} from the local Ollama service? Other applications using this service may lose access to it. This cannot be undone without reinstalling the model.`))return;
    if(action==='pull')$('pull-consent').checked=false;
    managerBusy=true;managerControls();$('model-job').textContent=action==='pull'?'Starting local model download…':'Removing local model…';
    try{const result=await api('/ai/models/'+action,{confirm:true,model});if(action==='pull')managerData.job=result;else $('manager-status').textContent='Removal confirmed.';}
    catch(e){$('manager-status').textContent=e.message;managerBusy=false;managerData=null;managerControls();return;}
    managerBusy=false;await refreshManager();if(action==='remove')await refresh();
  }
  $('manager-refresh').addEventListener('click',refreshManager);
  $('preset').addEventListener('change',()=>{$('pull-consent').checked=false;managerControls();});$('pull-consent').addEventListener('change',managerControls);$('remove-model').addEventListener('change',managerControls);
  $('pull').addEventListener('click',()=>modelAction('pull'));$('remove').addEventListener('click',()=>modelAction('remove'));
  managerControls();
})();
