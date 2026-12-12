/* Local, opt-in appearance preference. Classic never sets a theme attribute. */
(() => {
  'use strict';
  const key='openrf.appearance.v1';
  const themes=Object.freeze({classic:'OpenRF Classic',daylight:'Daylight',contrast:'High Contrast','night-vision':'Night Vision'});
  const normalize=value=>typeof value==='string' && Object.hasOwn(themes,value)?value:'classic';
  const select=document.getElementById('appearance-theme');
  const status=document.getElementById('appearance-status');
  if(!select||!status)return;
  let current='classic';
  try{current=normalize(OpenRFCore.preferences.read(window,'local',key));}catch(_){/* classic fallback */}
  function apply(value){
    current=normalize(value);
    if(current==='classic')document.documentElement.removeAttribute('data-openrf-theme');
    else document.documentElement.setAttribute('data-openrf-theme',current);
    select.value=current;
    status.textContent=`${themes[current]} selected.`;
  }
  apply(current);
  select.addEventListener('change',()=>{
    apply(select.value);
    try{
      OpenRFCore.preferences.write(window,'local',key,current);
      if(OpenRFCore.preferences.read(window,'local',key)!==current)throw Error('Storage unavailable');
    }catch(_){status.textContent+= ' Browser storage unavailable; selection applies to this session only.';}
  });
})();
