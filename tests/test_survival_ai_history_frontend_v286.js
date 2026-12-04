'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const script=fs.readFileSync('openrf/static/survival-ai.js','utf8');
const html=fs.readFileSync('openrf/static/index.html','utf8');
const nodes=new Map();const node=()=>({value:'',textContent:'',children:[],events:{},style:{},append(...items){this.children.push(...items)},replaceChildren(){this.children=[]},addEventListener(e,fn){this.events[e]=fn}});
const $=id=>{if(!nodes.has(id))nodes.set(id,node());return nodes.get(id)};
const document={getElementById:id=>$(id.replace('survival-ai-','')),querySelector:()=>true,createElement:node,createTextNode:text=>({textContent:text})};
const response={state:'answered',answer:'Example [S1]',sources:[{id:'S1',title:'Water',text:'Reference',kind:'handbook'}]};let items=[],auto=false,stored,calls=[];
const fetch=async(path,opts)=>{const action=path.split('/ai/')[1],body=opts.body?JSON.parse(opts.body):null;calls.push(action);let data;
 if(action==='history')data={items,auto_save:auto};
 else if(action==='status')data={models:[{name:'tiny',size_bytes:100}],ollama:'responding'};
 else if(action==='ask'){data={...response};if(auto){stored={id:'two',question:body.question,model:body.model,result:response,saved_at:'2026-12-03T00:00:00Z'};items=[stored];data.saved_id='two';}}
 else if(action==='history/save'){stored={...body,id:'one',saved_at:'2026-12-03T00:00:00Z'};items=[stored];data={id:'one'};}
 else if(action==='history/open')data=stored;
 else if(action==='history/delete'){items=[];data={deleted:body.id};}
 else if(action==='history/settings'){auto=body.auto_save;data={auto_save:auto};}
 else throw Error(action);
 return {ok:true,json:async()=>data};};
vm.runInNewContext(fs.readFileSync("openrf/static/frontend-core.js","utf8")+"\n"+script,{document,fetch,confirm:()=>true,encodeURIComponent,Map});
const tick=()=>new Promise(r=>setImmediate(r));
(async()=>{await tick();assert.equal($('auto-save').checked,false);assert($('save').disabled);await $('refresh').events.click();$('model').value='tiny';$('question').value='original question';$('consent').checked=true;await $('ask').events.click();assert.equal($('save').disabled,false);assert.equal(items.length,0);$('question').value='edited question';await $('save').events.click();assert.equal(stored.question,'original question');assert($('save').disabled);$('clear-answer').events.click();const prior=calls.filter(c=>c==='ask').length;await $('history-list').children[0].children[2].children[0].events.click();assert.equal($('answer').textContent,response.answer);assert.equal(calls.filter(c=>c==='ask').length,prior);const remove=$('history-list').children[0].children[2].children[1];await remove.events.click();assert.equal(items.length,1);await remove.events.click();assert.equal(items.length,0);$('auto-save').checked=true;await $('auto-save').events.change();assert(auto);await $('ask').events.click();assert($('save').disabled);assert.equal(items.length,1);assert($('save-status').textContent.includes('Automatically saved'));for(const id of ['history','save','auto-save','history-list'])assert(html.includes(`id="survival-ai-${id}"`));console.log('PASS manual and automatic save, captured question, reopen without inference, delete, default off');})().catch(e=>{console.error(e);process.exitCode=1});
