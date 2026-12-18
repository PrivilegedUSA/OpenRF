/* Offline feature directory and explicit authenticated local saved-record search. */
(() => {
  'use strict';
  // Page IDs are resolved through the real shell registry at binding time.
  // Descriptions describe where to find a feature, not its current availability.
  const catalog = Object.freeze([
    ['overview','Overview','Field overview and shortcuts','dashboard home status'],
    ['map','Map','Survey map, navigation and map layers','gps directions route satellite topographic offline'],
    ['messages','Meshtastic','Messaging → Meshtastic','lora mesh text inbox'],
    ['reticulum','Reticulum','Messaging → Reticulum','lxmf mesh text file inbox'],
    ['meshcore','MeshCore','Messaging → MeshCore','lora mesh text inbox'],
    ['community','Community','Community → Feed and Manage','posts comments reactions export retention moderation'],
    ['mesh-network','Mesh Network','Mesh Network dashboard','nodes topology telemetry'],
    ['emergency','Emergency readiness','Emergency workspace','sos family preparedness'],
    ['scanner','Analysis','Wireless analysis workspace','scanner wifi wi-fi bluetooth ble rf'],
    ['spectrum','Signal viewer','Spectrum and waterfall workspace','sdr fft spectrum waterfall'],
    ['radio','Radio Receiver','Radio receiver workspace','sdr listening frequency'],
    ['hamradio','Ham Radio','Amateur radio workspace','ham amateur transceiver chirp aprs'],
    ['sessions','Sessions','Field surveys and investigations','session investigation survey'],
    ['vehicle','Vehicle Diagnostics','Vehicle diagnostic workspace','car obd obd-ii elm327 dtc engine trouble codes garage'],
    ['animal-tracking','Animal Tracking','Animal profiles and collar management','roamrf pet dog livestock gps collar'],
    ['hardware','Hardware','Hardware manager','device sensor driver usb serial'],
    ['surveillance','Surveillance','Surveillance Hub','camera webcam motion recording'],
    ['weather','Weather Station','Weather workspace','temperature humidity pressure forecast sensor NOAA SAME weather radio alerts storm lightning fire weather vapor pressure deficit NOAA tide tables high low tides'],
    ['field-toolkit','Field Toolkit','Offline field calculators','antenna wavelength power solar battery coordinates standard scientific calculator fractions percentages unit conversions distance temperature mass weight volume speed pressure energy electrical angle camping survival water food fuel stove supply endurance hiking pace travel time heat index wind chill media music video supply inventory expiration maintenance reminders trip planner overdue check-ins emergency contact expected return'],
    ['field-journal','Field Journal','Private field notes workspace','journal notes entries logs'],
    ['trips','Trips & Maps','Saved trips and offline maps workspace','offline area maps routing downloads'],
    ['discoveries','Saved','Saved discoveries and observations','records observations discoveries export'],
    ['browser','Web Browser','Browser workspace','web internet tabs'],
    ['settings','App Settings','Application and device settings','preferences settings configuration appearance theme daylight night vision high contrast'],
    ['map','Map Layers','Map → Layers','basemap overlays markers layers flock cameras cellular'],
    ['map','Animal locations and movement trails','Map → Layers → Animal Tracking','pet tracking safe zones gps collar history'],
    ['animal-tracking','Animal safe-zone alerts','Animal Tracking → Tracking notifications','escape reentry lost contact geofence'],
    ['animal-tracking','RoamRF data exchange','Animal Tracking → RoamRF data exchange','import export profiles safe zones'],
    ['animal-tracking','Collar configuration','Animal Tracking → Collar configuration','gps broadcast interval meshtastic usb'],
    ['map','Traffic and ALPR camera layers','Map → Layers → Cameras','flock license plate red light speed cameras'],
    ['map','Cellular coverage and towers','Map → Layers → Cellular','fcc bdc opencellid coverage lte 5g'],
    ['map','Offline map reference layers','Map → Layers → Map Intelligence','wildfire flood shelters water public lands'],
    ['map','Offline Area Manager','Map → Offline tools → Offline map files','download regional raster maps storage readiness'],
    ['field-toolkit','Natural-building materials','Field Toolkit → Natural building','adobe cob clay earth brick sand straw fiber plaster compressed earth block shrinkage trial batch mix ratio'],
    ['field-toolkit','Construction calculators','Field Toolkit → Construction','concrete footings roof pitch framing studs lumber board feet drywall tile masonry brick block paint decking geometry diagonal gravel fill'],
    ['field-toolkit','Emergency Medical ID','Field Toolkit → Medical ID','allergy allergies medications conditions emergency contacts printable wallet card'],
    ['field-toolkit','Calendar and timers','Field Toolkit → Calendar & timers','events alarms recurring reminders stopwatch birthdays watch rotations inventory schedule'],
    ['field-toolkit','Local music and video','Field Toolkit → Media','offline playback playlists album artwork instructional videos'],
    ['field-toolkit','Radio propagation calculators','Field Toolkit workspace','link budget fresnel line of sight terrain'],
    ['emergency','Survival Library','Emergency → Survival Library','kiwix zim kolibri books documents offline ai ollama'],
    ['emergency','Encrypted emergency backup','Emergency → Encrypted emergency data backup','database backup restore recovery'],
    ['settings','Personal Vault','App Settings → Personal vault','encryption private records passphrase'],
    ['settings','System self-test','App Settings → System health','diagnostics backend database modules hardware power health'],
    ['settings','Device storage','App Settings → Device storage','disk space capacity filesystem'],
    ['settings','Offline field readiness','App Settings → System health → Offline field readiness','preflight preparation checklist maps library offline'],
    ['settings','Local notification inbox','App Settings → Local notification inbox','alerts warnings notifications'],
    ['settings','Automation rules','App Settings → Automation rules','scheduled checks local automation'],
    ['settings','Device ecosystem','App Settings → Device ecosystem profile','peer device card exchange pocket'],
    ['hardware','Universal remote controls','Hardware workspace','infrared ir subghz garage gate smart home'],
    ['hardware','Satellite and digital radio','Hardware workspace','satellite messaging orbit pass telemetry'],
    ['hardware','Network Toolkit','Hardware → Radios & Networks → Field network','network inventory connectivity wireless channels history'],
    ['community','Participants & Pairing','Community → Manage','invite invitation participants guest pairing qr code certificate companion profile access key discovery'],
  ].map(([page, title, detail, keywords]) => Object.freeze({page, title, detail, keywords})));
  const normalize = value => String(value).normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
  function search(query, available = catalog) {
    const phrase = normalize(String(query ?? '').slice(0,120));
    if (!phrase) return available.filter((entry) => catalog.indexOf(entry) < 23).slice(0,24);
    const words = [...new Set(phrase.split(' '))];
    return available.map((entry, index) => {
      const title = normalize(entry.title), detail = normalize(entry.detail), keywords = normalize(entry.keywords);
      const all = `${title} ${detail} ${keywords}`;
      if (!words.every(word => all.includes(word))) return null;
      const score = (title===phrase ? 100 : title.startsWith(phrase) ? 60 : title.includes(phrase) ? 35 : 0)
        + words.reduce((sum,word) => sum+(title.split(' ').includes(word)?12:title.includes(word)?7:detail.includes(word)?4:1),0);
      return {entry, score, index};
    }).filter(Boolean).sort((a,b)=>b.score-a.score || a.index-b.index).slice(0,24).map(item=>item.entry);
  }
  function bind({navigate, validPage, recordSearch}) {
    const get = id => document.getElementById(id);
    const trigger=get('feature-search-open'), dialog=get('feature-search-dialog'), input=get('feature-search-input'), results=get('feature-search-results'), status=get('feature-search-status');
    if (!trigger || !dialog || !input || !results || !status || typeof dialog.showModal!=='function') return;
    const available = catalog.filter(entry=>validPage(entry.page) && get('page-'+entry.page));
    if (!available.length) return;
    const scope=get('feature-search-scope'), submit=get('feature-search-record-submit');
    const recordMode=()=>Boolean(scope && submit && recordSearch && scope.value!=='features');
    let buttons=[], openedFrom=null, restoreFocus=true, generation=0, pending=null;
    function invalidate(){generation++;pending?.abort();pending=null;}
    function clear(){results.replaceChildren();buttons=[];}
    function resetScope(){if(scope)scope.value='features';if(submit)submit.hidden=true;}
    async function runRecords(){
      if(!dialog.open || !recordMode())return;
      invalidate();clear();
      const query=input.value.trim(), selectedScope=scope.value;
      if(query.length<2){status.textContent='Enter at least two characters.';return;}
      const mine=generation; pending=new AbortController();
      status.textContent='Searching saved records locally…';
      try{
        const response=await recordSearch(query,selectedScope,pending.signal);
        if(mine!==generation || !dialog.open || !recordMode() || scope.value!==selectedScope || input.value.trim()!==query)return;
        const scopes={journal:['field-journal','Field Journal'],investigations:['sessions','Investigations'],observations:['discoveries','Saved observations']};
        if(!Array.isArray(response.results) || !Array.isArray(response.limited_scopes))throw new Error('Invalid search response');
        for(const item of response.results.slice(0,24)){
          if(!item || !Object.hasOwn(scopes,item.scope) || (selectedScope!=='all' && item.scope!==selectedScope))continue;
          const [page,domain]=scopes[item.scope];
          if(item.page!==page || !validPage(page) || !get('page-'+page) || !Number.isSafeInteger(item.id) || item.id<1 || typeof item.title!=='string' || typeof item.detail!=='string' || typeof item.timestamp!=='string')continue;
          addResult({page,title:item.title,detail:`${domain} · #${item.id} · ${item.detail} · ${item.timestamp} · Open workspace`});
        }
        status.textContent=`${buttons.length} saved ${buttons.length===1?'match':'matches'}${response.more_matches?' (up to 24 shown)':''}. ${response.limited_scopes.length?'Only the latest 2,000 records per selected type were searched; older records may be omitted.':'Only supported metadata searched.'} Workspace filters are unchanged.`;
      }catch(_){if(mine===generation && dialog.open){clear();status.textContent='Local record search unavailable. Try again.';}}
      finally{if(mine===generation)pending=null;}
    }
    function addResult(entry){
        const renderedGeneration=generation;
        const button=document.createElement('button'); button.type='button'; button.className='feature-search-result';
        const title=document.createElement('strong'); title.textContent=entry.title;
        const detail=document.createElement('span'); detail.textContent=entry.detail;
        button.append(title,detail); results.append(button); buttons.push(button);
        button.addEventListener('click',()=>{
          if (renderedGeneration!==generation || !dialog.open || !validPage(entry.page) || !get('page-'+entry.page)) return;
          restoreFocus=false; dialog.close();
          navigate(entry.page);
          if(entry.page==='community' && entry.title==='Participants & Pairing'){
            get('community-setup')?.click();
            return;
          }
          if(entry.page==='settings'){
            const tab={'Personal Vault':'vault','Device storage':'storage','Offline field readiness':'system','System self-test':'system','Local notification inbox':'notifications','Automation rules':'automation','Device ecosystem':'devices'}[entry.title]||'appearance';
            window.OpenRFSettingsTabs?.open(tab);
          }
          const heading=entry.page==='map' ? get('map-search-toggle') : get('page-'+entry.page).querySelector('.section-heading h2, h2');
          if(heading){heading.setAttribute('tabindex','-1');heading.focus({preventScroll:true});}
          else trigger.focus({preventScroll:true});
        });
    }
    function render() {
      invalidate();clear();
      if(submit)submit.hidden=!recordMode();
      if(recordMode()){
        status.textContent='Enter a query and select Search saved records. No search history is stored.';
        return;
      }
      const matches=search(input.value,available);
      for(const entry of matches)addResult(entry);
      status.textContent=matches.length ? `${matches.length} ${matches.length===1?'match':'matches'}${matches.length===24?' (showing up to 24)':''}` : 'No matching features. Try a different tool or workspace name.';
      results.scrollTop=0;
    }
    function open(from = document.activeElement) {
      if (dialog.open || document.querySelector('dialog[open]') || trigger.closest('[inert]')) return;
      openedFrom=from; restoreFocus=true; resetScope(); input.value=''; render(); dialog.showModal(); input.focus();
    }
    trigger.disabled=false; trigger.addEventListener('click',()=>open(trigger));
    get('feature-search-close').addEventListener('click',()=>dialog.close());
    dialog.addEventListener('close',()=>{
      if(dialog.open) return;
      // Clear private queries and results; no persistent history or external search.
      invalidate();resetScope();input.value=''; clear(); status.textContent='';
      if(restoreFocus && openedFrom?.isConnected) openedFrom.focus({preventScroll:true});
      openedFrom=null;
    });
    input.addEventListener('input',render);
    scope?.addEventListener('change',()=>{input.value='';render();input.focus();});
    submit?.addEventListener('click',runRecords);
    dialog.addEventListener('keydown',event=>{
      if(event.key==='Escape' && !event.isComposing){event.preventDefault();event.stopPropagation();dialog.close();return;}
      const index=buttons.indexOf(document.activeElement);
      if(event.key==='Enter' && document.activeElement===input && recordMode() && !event.isComposing){event.preventDefault();runRecords();}
      else if(event.key==='Enter' && document.activeElement===input && buttons.length && !event.isComposing){event.preventDefault();buttons[0].click();}
      else if(event.key==='ArrowDown' && buttons.length && (index>=0 || document.activeElement===input)){event.preventDefault();buttons[Math.min(index+1,buttons.length-1)].focus();}
      else if(event.key==='ArrowUp' && index>=0){event.preventDefault();(buttons[index-1]||input).focus();}
    });
    document.addEventListener('keydown',event=>{
      if(event.defaultPrevented || event.repeat || event.isComposing || event.altKey || event.shiftKey || !(event.ctrlKey||event.metaKey) || event.key.toLowerCase()!=='k') return;
      if(dialog.open){event.preventDefault();input.focus();return;}
      if(event.target?.closest?.('input, textarea, select, [contenteditable]:not([contenteditable="false"])') || document.querySelector('dialog[open]') || trigger.closest('[inert]')) return;
      event.preventDefault();open();
    });
  }
  window.OpenRFFeatureSearch=Object.freeze({catalog,search,bind});
})();
