'use strict';
// Execute the actual main-process handlers with Electron doubles, not Chromium.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const {EventEmitter}=require('node:events');
const security=require('../tools/openrf-electron/security');
const local='http://127.0.0.1:8765/';
const origin=new URL(local).origin;
for(const url of [local,local+'#map',local+'index.html'])assert(security.isLocalShellUrl(url,local));
for(const url of [local+'api/meta',local+'?x=1',local+'static/index.html','http://localhost:8765/','http://127.0.0.1:8766/','https://example.org/','http://user@127.0.0.1:8765/'])assert(!security.isLocalShellUrl(url,local),url);
for(const url of ['https://router.lan/','https://router.home.arpa/','https://node.test/','https://node.localhost./'])assert(!security.isPublicWebUrl(url),url);
let window, remote;
const handlers={};
const app=new EventEmitter();
app.requestSingleInstanceLock=()=>true;
app.whenReady=()=>Promise.resolve();
app.quit=()=>{};
class Contents extends EventEmitter{
  constructor(){super();this.mainFrame={url:local};}
  setWindowOpenHandler(fn){this.popup=fn;}
  loadURL(url){this.mainFrame.url=url;return Promise.resolve();}
  send(){}
}
class Window extends EventEmitter{
  constructor(){super();this.webContents=new Contents();this.contentView={addChildView(){}};window=this;}
  isDestroyed(){return false;}
  getContentSize(){return [1280,800];}
  loadURL(url){return this.webContents.loadURL(url);}
  show(){}
}
class View{
  constructor(){this.webContents=new Contents();remote=this;}
  setBounds(){}
  setVisible(){}
}
function makeSession(){
  const s=new EventEmitter();
  s.setPermissionRequestHandler=fn=>s.request=fn;
  s.setPermissionCheckHandler=fn=>s.check=fn;
  s.setDevicePermissionHandler=fn=>s.device=fn;
  s.setDisplayMediaRequestHandler=fn=>s.display=fn;
  s.webRequest={onBeforeRequest:fn=>s.before=fn};
  return s;
}
const defaultSession=makeSession(),isolated=makeSession();
const electron={app,BrowserWindow:Window,WebContentsView:View,ipcMain:{handle:(key,fn)=>handlers[key]=fn},session:{defaultSession,fromPartition:()=>isolated}};
const source=fs.readFileSync('tools/openrf-electron/main.js','utf8');
const processStub={env:{},argv:[],resourcesPath:'/tmp'};
const modules={'electron':electron,'./security':security,'./backend':{ensureBackend:async()=>({owned:false}),stopBackend(){},rootFor:()=>'/tmp'},'./runtime-metrics':{runtimeMetrics:()=>({ok:true})},'./local-auth':{credentialsFor:()=>null}};
vm.runInNewContext(source,{require:name=>modules[name]??require(name),process:processStub,__dirname:'/tmp',console,URL,Date});
(async()=>{
  await new Promise(resolve=>setImmediate(resolve));
  assert(window);
  const contents=window.webContents;
  const trusted={sender:contents,senderFrame:contents.mainFrame};
  const iframe={sender:contents,senderFrame:{url:local}};
  const external={sender:new Contents(),senderFrame:{url:local}};
  for(const event of [iframe,external,{sender:contents,senderFrame:null}]){
    await assert.rejects(handlers['openrf-browser:action'](event,{kind:'runtime'}),/Only OpenRF/);
    assert.equal(handlers['openrf-voice:arm'](event),false);
    assert.equal(handlers['openrf-voice:disarm'](event),false);
  }
  assert((await handlers['openrf-browser:action'](trusted,{kind:'runtime'})).ok);
  const audio={requestingUrl:local,isMainFrame:true,mediaTypes:['audio'],mediaType:'audio'};
  const request=(details,permission='media',sender=contents)=>{let value;defaultSession.request(sender,permission,v=>value=v,details);return value;};
  const check=(details,permission='media',sender=contents)=>defaultSession.check(sender,permission,origin,details);
  assert.equal(request(audio),false);assert.equal(check(audio),false);
  assert.equal(handlers['openrf-voice:arm'](trusted),true);
  assert.equal(request(audio),true);assert.equal(check(audio),true);
  for(const change of [{isMainFrame:false},{isMainFrame:undefined},{requestingUrl:local+'api/meta'},{requestingUrl:'https://example.org/'},{mediaTypes:['audio','video'],mediaType:'video'}]){
    assert.equal(request({...audio,...change}),false);assert.equal(check({...audio,...change}),false);
  }
  assert.equal(request(audio,'geolocation'),false);assert.equal(request(audio,'media',external.sender),false);
  assert.equal(handlers['openrf-voice:disarm'](iframe),false);assert.equal(request(audio),true);
  assert.equal(handlers['openrf-voice:disarm'](trusted),true);assert.equal(request(audio),false);
  handlers['openrf-voice:arm'](trusted);
  contents.emit('did-start-navigation',{isMainFrame:false,isSameDocument:false});assert.equal(request(audio),true);
  contents.emit('did-start-navigation',{isMainFrame:true,isSameDocument:false});assert.equal(request(audio),false);
  function blocked(target,event,url,isMainFrame=true){let denied=false;target.emit(event,{url,isMainFrame,preventDefault(){denied=true;}});return denied;}
  assert(blocked(contents,'will-navigate',local+'api/meta'));
  assert(blocked(contents,'will-redirect','https://example.org/'));
  assert(!blocked(contents,'will-redirect','http://127.0.0.1:9876/content',false),'Kiwix subframe navigation unchanged');
  assert(!blocked(contents,'will-navigate',local));
  assert.equal(defaultSession.device({}),false);defaultSession.display({},x=>assert.equal(x,null));
  await handlers['openrf-browser:action'](trusted,{kind:'open',tabId:1,url:'https://example.org/',bounds:{x:0,y:0,width:600,height:400}});
  assert(remote);
  assert(blocked(remote.webContents,'will-redirect','http://127.0.0.1:8765/'));
  assert(blocked(remote.webContents,'will-redirect','data:text/html,hello'));
  assert(!blocked(remote.webContents,'will-redirect','https://example.net/'));
  assert.equal(isolated.device({}),false);isolated.display({},x=>assert.equal(x,null));
  isolated.request(remote.webContents,'media',x=>assert.equal(x,false));
  assert.equal(isolated.check(),false);
  console.log('PASS actual native main-process handler wiring: frame identity, microphone scope, redirects and device denial (Electron doubles)');
})().catch(error=>{console.error(error);process.exitCode=1;});
