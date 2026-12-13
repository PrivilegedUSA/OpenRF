/* Local-only Overview presentation preferences. No record content is persisted. */
(() => {
  'use strict';
  const key = 'openrf.overview-layout.v1';
  const widgets = Object.freeze({welcome:'Welcome and survey tools',metrics:'Saved record totals',console:'Development console',export:'Quick export',shortcuts:'Quick shortcuts',upcoming:'Upcoming events'});
  const shortcuts = Object.freeze({map:'Survey map','field-journal':'Field Journal',emergency:'Emergency',messages:'Meshtastic',hardware:'Hardware','field-toolkit':'Field Toolkit','animal-tracking':'Animal Tracking',vehicle:'Vehicle Diagnostics',settings:'App Settings'});
  const ids = Object.keys(widgets);
  const shortcutIds = Object.keys(shortcuts);
  const defaults = () => ({version:1,order:[...ids],hidden:['shortcuts'],shortcuts:['map','field-journal','emergency','hardware']});
  const known = (values, allowed) => [...new Set(Array.isArray(values) ? values.filter(v=>typeof v==='string' && allowed.includes(v)) : [])];
  function normalize(value) {
    if (!value || value.version !== 1 || !Array.isArray(value.order) || !Array.isArray(value.hidden) || !Array.isArray(value.shortcuts)) return defaults();
    const order = known(value.order,ids);
    return {version:1,order:[...order,...ids.filter(id=>!order.includes(id))],hidden:known(value.hidden,ids),shortcuts:known(value.shortcuts,shortcutIds)};
  }
  function move(value,id,offset) {
    const next=normalize(value), index=next.order.indexOf(id), target=index+offset;
    if(index>=0 && (offset===1 || offset===-1) && target>=0 && target<next.order.length) [next.order[index],next.order[target]]=[next.order[target],next.order[index]];
    return next;
  }
  let statsEpoch=0;
  async function loadStats(request) {
    const epoch=++statsEpoch, status=document.getElementById('overview-metrics-status');
    const fields=['observations','mapped','sessions','demo'];
    const render = (data, message) => {
      if(epoch!==statsEpoch) return;
      for(const field of fields){const node=document.getElementById(`metric-${field}`);if(node)node.textContent=Number.isSafeInteger(data?.[field]) && data[field]>=0 ? String(data[field]) : '—';}
      if(status)status.textContent=message;
    };
    render(null,'Loading saved record totals…');
    try {
      const result=await request();
      render(result,fields.every(field=>Number.isSafeInteger(result?.[field]) && result[field]>=0) ? 'Saved totals · last refreshed '+new Date().toLocaleTimeString() : 'Some saved totals are unavailable.');
      return result;
    } catch(error) {render(null,'Saved record totals unavailable.');throw error;}
  }
  let bound=false, discardDraft=()=>{};
  function bind() {
    if(bound)return;
    const get=id=>document.getElementById(id);
    const grid=get('overview-widgets'), toggle=get('overview-customize'), editor=get('overview-layout-editor'), status=get('overview-layout-status');
    if(!grid || !toggle || !editor || !status)return;
    bound=true;
    let layout=defaults(), draft=null;
    try {const raw=OpenRFCore.preferences.read(window,'local',key);if(typeof raw==='string' && raw.length<=4096)layout=normalize(JSON.parse(raw));}catch(_){/* blocked or invalid storage */}
    const widgetNodes=new Map([...grid.querySelectorAll('[data-overview-widget]')].map(node=>[node.dataset.overviewWidget,node]));
    const shortcutNodes=[...grid.querySelectorAll('[data-overview-shortcut]')];
    function render() {
      for(const id of layout.order){const node=widgetNodes.get(id);if(node){node.hidden=layout.hidden.includes(id);grid.append(node);}}
      for(const node of shortcutNodes)node.hidden=!layout.shortcuts.includes(node.dataset.overviewShortcut);
      get('overview-shortcuts-empty').hidden=layout.shortcuts.length!==0;
    }
    function checkbox(label,checked,onChange) {
      const wrap=document.createElement('label'),input=document.createElement('input');input.type='checkbox';input.checked=checked;
      input.addEventListener('change',()=>onChange(input.checked));wrap.append(input,document.createTextNode(label));return wrap;
    }
    function makeButton(label,action,disabled=false) {
      const button=document.createElement('button');button.type='button';button.className='btn outline';button.textContent=label;button.disabled=disabled;button.addEventListener('click',action);return button;
    }
    function renderEditor(focusId,focusDir) {
      const list=get('overview-widget-options'), links=get('overview-shortcut-options');list.replaceChildren();links.replaceChildren();
      for(const [index,id] of draft.order.entries()){
        const row=document.createElement('div');row.className='overview-widget-option';
        row.append(checkbox(widgets[id],!draft.hidden.includes(id),checked=>{draft.hidden=checked?draft.hidden.filter(v=>v!==id):[...draft.hidden,id];}));
        const controls=document.createElement('div');controls.className='overview-order-controls';
        for(const [label,offset,disabled] of [['Up',-1,index===0],['Down',1,index===ids.length-1]]){
          const button=makeButton(label,()=>{draft=move(draft,id,offset);renderEditor(id,offset);},disabled);button.setAttribute('aria-label',`Move ${widgets[id]} ${label.toLowerCase()}`);controls.append(button);
          if(id===focusId && offset===focusDir && !disabled)button.dataset.restoreFocus='yes';
        }
        if(id===focusId && !controls.querySelector('[data-restore-focus]'))controls.querySelector('button:not(:disabled)')?.setAttribute('data-restore-focus','yes');
        row.append(controls);list.append(row);
      }
      for(const id of shortcutIds)links.append(checkbox(shortcuts[id],draft.shortcuts.includes(id),checked=>{draft.shortcuts=checked?[...draft.shortcuts,id]:draft.shortcuts.filter(v=>v!==id);}));
      list.querySelector('[data-restore-focus]')?.focus();
    }
    function close(focus=true){draft=null;editor.hidden=true;toggle.setAttribute('aria-expanded','false');if(focus)toggle.focus();}
    toggle.addEventListener('click',()=>{if(draft){close();return;}draft=normalize(layout);editor.hidden=false;toggle.setAttribute('aria-expanded','true');renderEditor();get('overview-widget-options').querySelector('input')?.focus();});
    get('overview-layout-cancel').addEventListener('click',()=>close());
    get('overview-layout-reset').addEventListener('click',()=>{if(draft){draft=defaults();renderEditor();}});
    get('overview-layout-apply').addEventListener('click',()=>{
      if(!draft)return;
      layout=normalize(draft);render();close();
      let saved=false;try{const value=JSON.stringify(layout);OpenRFCore.preferences.write(window,'local',key,value);saved=OpenRFCore.preferences.read(window,'local',key)===value;}catch(_){/* current layout still applies */}
      status.textContent=saved?'Dashboard layout saved.':'Layout applied for this session; browser storage unavailable.';
    });
    discardDraft=()=>{if(draft)close(false);};
    render();
  }
  window.OpenRFOverviewLayout=Object.freeze({bind,loadStats,normalize,defaults,move,leave:()=>discardDraft()});
})();
