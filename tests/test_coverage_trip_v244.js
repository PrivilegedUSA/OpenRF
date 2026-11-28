const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const nodes={};
function node(){return {disabled:false,textContent:'',children:[],handlers:{},addEventListener(t,f){this.handlers[t]=f;},replaceChildren(){this.children=[];},append(x){this.children.push(x);}};}
for(const prefix of ['trip-coverage-map','trip-coverage-library'])for(const suffix of ['check','review','status','results'])nodes[prefix+'-'+suffix]=node();
const ctx={window:{},document:{getElementById:id=>nodes[id],createElement:node}};
vm.runInNewContext(fs.readFileSync('openrf/static/coverage-trip.js','utf8'),ctx);
let route={type:'ROAD_ROUTE',coordinates:[[-121,38],[-119,39]]},calls=[],opened=[],resolve;
const result={states:[{state:'06',name:'California',status:'active'},{state:'32',name:'Nevada',status:'missing'}],active_count:1,missing_count:1,review_count:0,ready_count:0,download_bytes:0,read_only:true,external_requests:false,warning:'Approximate'};
const controller=ctx.window.OpenRFTripCoverage.init({getRoute:()=>route,api:(...args)=>{calls.push(args);return new Promise(r=>resolve=r);},openDownloads:s=>opened.push(Array.from(s))});
(async()=>{
 assert.equal(calls.length,0);
 let task=nodes['trip-coverage-map-check'].handlers.click();resolve(result);await task;
 assert.equal(calls[0][0],'/api/cellular/coverage/downloads/trip-plan');assert.equal(calls[0][2].points,route.coordinates);
 assert.match(nodes['trip-coverage-library-status'].textContent,/1 active · 1 missing/);
 nodes['trip-coverage-library-review'].handlers.click();assert.deepEqual(opened,[['06','32']]);
 task=nodes['trip-coverage-map-check'].handlers.click();controller.routeChanged();resolve(result);await task;
 assert.equal(nodes['trip-coverage-map-review'].disabled,true);nodes['trip-coverage-map-review'].handlers.click();assert.equal(opened.length,1);
 route=null;await nodes['trip-coverage-library-check'].handlers.click();assert.match(nodes['trip-coverage-library-status'].textContent,/Plan driving/);
 assert.equal(calls.length,2);console.log('Trip coverage route selection, shared views, and stale-route protection passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
