'use strict';
// Exercise both owner controllers through their DOM events and JSON boundary.
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const flush = () => new Promise(resolve => setImmediate(resolve));
const endpoint = '/api/emergency/survival-library/sharing';
module.exports = function owner(initial) {
  const nodes = new Map(), events = {}, calls = [];
  let tick;
  const test = {approved:false, current:initial, downloads:[], calls, flush, events};
  const node = tag => ({
    tag, children:[], events:{}, attrs:{}, value:'', style:{}, textContent:'',
    classList:{contains:() => test.visible !== false},
    append(...items){this.children.push(...items);},
    replaceChildren(...items){this.children=items;},
    setAttribute(k,v){this.attrs[k]=v;}, removeAttribute(k){delete this.attrs[k];},
    toggleAttribute(k,v){this.attrs[k]=v;}, addEventListener(k,cb){this.events[k]=cb;},
    focus(){}, scrollIntoView(){},
    click(){if(this.download)test.downloads.push([this.download,this.href.content]);else if(!this.disabled)this.events.click();}
  });
  function get(id) {
    if (!nodes.has(id)) nodes.set(id, node(id));
    return nodes.get(id);
  }
  const $ = id => get('community-' + id);
  const all = n => [n,...n.children.flatMap(all)];
  const find = label => [...nodes.values()].flatMap(all).find(n =>
    n.tag === 'button' && (n.attrs['aria-label'] || n.textContent) === label);
  const context = {
    window:{scrollTo(){}}, document:{getElementById:get,addEventListener:(k,cb)=>events[k]=cb,createElement:node},
    confirm:() => test.approved, queueMicrotask, MutationObserver:class{observe(){}},
    setTimeout(fn,ms){if(ms===5000)tick=fn;}, clearTimeout(){tick=null;},
    Blob:class{constructor(parts){this.content=parts.join('');}},URL:{createObjectURL:blob=>blob,revokeObjectURL(){}},
    OpenRFCore:{requestJSON:async (url,options) => {
      if(!options.body){
        assert.equal(url, endpoint+'?view=pairing');
        if(test.failure)throw new Error('status unavailable');
      } else {
        const body=JSON.parse(options.body);
        assert.equal(options.method,'POST');
        assert.equal(body.confirm,true);
        calls.push([url.slice(endpoint.length),body]);
      }
      return test.current;
    }}
  };
  vm.createContext(context);
  for(const file of ['community-pairing','community-management']){
    vm.runInContext(fs.readFileSync('openrf/static/'+file+'.js','utf8'),context);
  }
  $('manage-view').hidden=true;
  $('pair-minutes').value='30';
  return Object.assign(test, {$, find,
    texts:id=>all($(id)).map(n=>n.textContent),
    show:async()=>{$('setup').click();await flush();},
    render:async data=>{test.current=data;$('manage-refresh').click();await flush();},
    click:async label=>{const b=find(label);assert.ok(b,label);b.click();await flush();},
    tick:async()=>{assert.ok(tick);tick();await flush();},
    submit:async id=>{$(id).events.submit({preventDefault(){}});await flush();}
  });
};
