'use strict';
(() => {
  const root=document.getElementById('survival-library-panel');
  if(!root)return;
  const tabs=[...root.querySelectorAll('[data-survival-tab]')];
  const keys=tabs.map(t=>t.dataset.survivalTab);
  const panels=keys.map(key=>document.getElementById('survival-view-'+key));
  let current;
  function scrollToLibrary(){root.scrollIntoView({block:"start",behavior:"instant"});}
  function open(key,{focus=false,reset=true}={}){
    if(!keys.includes(key))return;
    const changed=current!==key;current=key;
    tabs.forEach((tab,i)=>{const active=keys[i]===key;tab.setAttribute('aria-selected',String(active));tab.tabIndex=active?0:-1;panels[i].hidden=!active;});
    window.OpenRFWorkspaceTabs?.remember('survival-library',key);
    if(changed&&reset&&root.getClientRects().length)scrollToLibrary();
    if(focus)tabs[keys.indexOf(key)].focus({preventScroll:true});
  }
  tabs.forEach((tab,i)=>{
    tab.addEventListener('click',()=>open(keys[i]));
    tab.addEventListener('keydown',e=>{let next;switch(e.key){case 'ArrowRight':next=(i+1)%keys.length;break;case 'ArrowLeft':next=(i+keys.length-1)%keys.length;break;case 'Home':next=0;break;case 'End':next=keys.length-1;break;default:return;}e.preventDefault();open(keys[next],{focus:true});});
  });
  root.addEventListener('click',e=>{
    const link=e.target.closest('[data-survival-open]');
    if(link){open(link.dataset.survivalOpen);const target=document.getElementById(link.dataset.survivalTarget);target?.scrollIntoView({block:'start',behavior:'instant'});return;}
    if(e.target.closest('[data-survival-top]')){scrollToLibrary();tabs[keys.indexOf(current)].focus({preventScroll:true});}
  });
  // AI source buttons must reveal the actual reader before its handler runs.
  document.addEventListener('openrf:survival-source-open',()=>open('library'));
  open(window.OpenRFWorkspaceTabs?.restore('survival-library',keys,'assistant')||'assistant',{reset:false});
  window.OpenRFSurvivalTabs=Object.freeze({open,current:()=>current});
})();
