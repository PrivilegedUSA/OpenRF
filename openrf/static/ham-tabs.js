/* Tab navigation only. Existing panels and inputs are never recreated. */
(()=>{
  'use strict';
  const keys=['console','scan','audio','interfaces','aprs','channels','winlink','logbook','study'];
  const tabs=keys.map(k=>document.getElementById('ham-tab-'+k));
  const panels=keys.map(k=>document.getElementById('ham-panel-'+k));
  if([...tabs,...panels].some(n=>!n))return;
  function open(key,focus=false){
    const index=keys.indexOf(key);if(index<0)return;
    keys.forEach((_,i)=>{panels[i].hidden=i!==index;tabs[i].setAttribute('aria-selected',String(i===index));tabs[i].tabIndex=i===index?0:-1;});
    window.OpenRFWorkspaceTabs?.remember('hamradio',key);
    if(focus)tabs[index].focus({preventScroll:true});
    document.dispatchEvent(new CustomEvent('openrf:ham-tab',{detail:{key}}));
  }
  tabs.forEach((tab,i)=>{
    tab.addEventListener('click',()=>open(keys[i]));
    tab.addEventListener('keydown',e=>{const next=e.key==='ArrowRight'?(i+1)%keys.length:e.key==='ArrowLeft'?(i+keys.length-1)%keys.length:e.key==='Home'?0:e.key==='End'?keys.length-1:-1;if(next<0)return;e.preventDefault();open(keys[next],true);});
  });
  document.addEventListener('openrf:ham-copy-frequency',()=>open('console'));
  open(window.OpenRFWorkspaceTabs?.restore('hamradio',keys,'console')||'console');
  window.OpenRFHamTabs=Object.freeze({open,current:()=>keys.find((_,i)=>!panels[i].hidden)});
})();
