'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
const css=fs.readFileSync('openrf/static/app.css','utf8');
const network=fs.readFileSync('openrf/static/field_network.js','utf8');
const offline=fs.readFileSync('openrf/static/offline_readiness.js','utf8');
const server=fs.readFileSync('openrf/server.py','utf8')+fs.readFileSync('openrf/routes/hardware.py','utf8')+fs.readFileSync('openrf/routes/navigation.py','utf8');
for(const id of ['field-network-panel','field-network-refresh','field-network-mode',
  'field-network-status','field-network-mode-detail','field-network-interfaces',
  'map-offline-readiness','map-offline-check','map-offline-status','map-offline-results'])
  assert(html.includes(`id="${id}"`),id);
assert(html.includes(`/static/field_network.js?v=${require('./release_version.cjs')}`));
assert(html.includes(`/static/offline_readiness.js?v=${require('./release_version.cjs')}`));
assert(css.includes('.field-network-row')&&css.includes('.map-offline-row'));
assert(server.includes("'/api/network/field-readiness'"));
assert(server.includes("'/api/navigation/offline-readiness'"));
for(const file of [network,offline]){
  assert(!file.includes('innerHTML'));
  // Original topology and offline readiness remain read-only. Phase 3D may save an explicitly selected inventory.
  assert(!file.split('/* Phase 3A:')[0].includes("'POST'"));
  assert(!file.includes('geolocation')&&!file.includes('getCurrentPosition'));
}
function node(tag){return {tag,children:[],className:'',textContent:'',disabled:false,value:'',listeners:{},
  replaceChildren(...kids){this.children=kids;},append(...kids){this.children.push(...kids);},
  addEventListener(type,fn){this.listeners[type]=fn;}};}
const names=['field-network-panel','field-network-refresh','field-network-mode',
  'field-network-status','field-network-mode-detail','field-network-interfaces',
  'map-offline-readiness','map-offline-check','map-offline-status','map-offline-results'];
const nodes=Object.fromEntries(names.map(name=>[name,node('div')]));
nodes['field-network-mode'].value='two_radio_gateway';
const requests=[];
const field={kind:'PASSIVE_FIELD_NETWORK_FOUNDATION',read_only:true,
  activation_available:false,radio_actions_performed:false,observed_at_utc:'2026-11-17T22:00:00Z',
  mode_candidates:{two_radio_gateway:true,local_wifi_hotspot:true,wifi_relay:true,wifi_mesh:true},
  halow_backhaul_readiness:{interfaces:[{interface:'halow0',phy:'phy3',driver_hint:'morse',os_operstate:'up',os_carrier_reported:true,ipv6_link_local_present:null,configured_role:'station',os_association:'os_reports_associated',distinct_phy_access_candidates:1}],inspection_limited:true,pair_inventory_limited:true},
  wifi_mesh_readiness:{interfaces:[{interface:'mesh0',phy:'phy2',peer_status:'reported',established_peer_links:2,peer_entries:2,unknown_peer_states:0},{interface:'mesh1',phy:'phy3',peer_status:'unavailable',established_peer_links:null,peer_entries:null}],inspection_limited:true},
  relay_readiness:{pairs:[{access_interface:"wlan0",access_phy:"phy0",upstream_interface:"wlan1",upstream_phy:"phy1",upstream_kind:"ordinary_wifi_candidate",access_configured_role:"ap",upstream_configured_role:"station",configured_roles_match:true}]},
  proposed_roles:[{id:'two_radio_gateway',label:'Two-radio field gateway',description:'Local Wi-Fi plus HaLow'},
    {id:'local_wifi_hotspot',label:'Phone Wi-Fi hotspot',description:'Ordinary Wi-Fi'}],
  interfaces:[{name:'wlan0',classification:'ordinary_wifi_candidate',phy:'phy0',os_operstate:'up',
    os_reports_ap_mode:true,os_reports_station_mode:true}],tool_presence:{iw:true}};
const route={kind:'OFFLINE_NAVIGATION_PREFLIGHT',read_only:true,
  gps_fix_checked:false,external_requests:false,observed_at_utc:'2026-11-17T22:00:00Z',
  routing_service_reachable:false,routing_service_detail:'Local Valhalla not started',
  local_vector_basemap_ready:true,local_raster_package_count:1};
const context={document:{getElementById:id=>nodes[id],createElement:node},
  fetch:async(path,options)=>{
    requests.push([path,options]);return {ok:true,json:async()=>path.includes('field-readiness')?field:route};
  }};
vm.runInNewContext(require('node:fs').readFileSync('openrf/static/frontend-core.js','utf8')+'\n'+network,context);
vm.runInNewContext(require('node:fs').readFileSync('openrf/static/frontend-core.js','utf8')+'\n'+offline,context);
const flatten=id=>nodes[id].children.map(x=>(x.children||[]).map(c=>c.textContent).join(' ')).join('\n');
(async()=>{
  assert.equal(requests.length,0,'No background network check, hotspot or GPS request');
  await nodes['field-network-refresh'].listeners.click();
  assert.deepEqual(requests.map(([url])=>url),['/api/network/field-readiness']);
  assert.match(flatten('field-network-mode-detail'),/Configuration, security, hardware operation/);
  assert.match(flatten('field-network-interfaces'),/simultaneous roles: unverified/);
  assert.match(flatten('field-network-mode-detail'),/OS reports associated/);
  assert.match(flatten('field-network-mode-detail'),/not proof of RF, IP reachability/);
  assert.match(flatten('field-network-mode-detail'),/IPv6 link-local: not established/);
  assert.match(flatten('field-network-mode-detail'),/pair counts may be incomplete/);
  nodes['field-network-mode'].value='halow_station';
  nodes['field-network-mode'].listeners.change();
  assert.match(flatten('field-network-mode-detail'),/HaLow backhaul inspection/);
  assert.match(flatten('field-network-mode-detail'),/first four HaLow/);
  nodes['field-network-mode'].value='wifi_relay';
  nodes['field-network-mode'].listeners.change();
  assert.match(flatten('field-network-mode-detail'),/wlan0 \(phy0\) → wlan1 \(phy1\)/);
  assert.match(flatten('field-network-mode-detail'),/forwarding and connectivity UNVERIFIED/);
  nodes['field-network-mode'].value='wifi_mesh';
  nodes['field-network-mode'].listeners.change();
  assert.match(flatten('field-network-mode-detail'),/2 established peer link/);
  assert.match(flatten('field-network-mode-detail'),/Peer inspection unavailable/);
  assert.match(flatten('field-network-mode-detail'),/not proof of independent routes/);
  assert.match(flatten('field-network-mode-detail'),/first four/);
  nodes['field-network-mode'].value='local_wifi_hotspot';
  nodes['field-network-mode'].listeners.change();
  assert.match(flatten('field-network-mode-detail'),/Phone Wi-Fi hotspot/);
  assert.equal(requests.length,1,'Changing planned role does not configure anything');
  await nodes['map-offline-check'].listeners.click();
  assert.deepEqual(requests.map(([url])=>url),
    ['/api/network/field-readiness','/api/navigation/offline-readiness']);
  assert.match(flatten('map-offline-results'),/Local Valhalla is unavailable/);
  assert.match(flatten('map-offline-results'),/No GPS fix or chosen road route tested/);
  assert(requests.every(([,opts])=>opts.cache==='no-store'&&!opts.method));
  console.log('PASS v0.2.104 offline-navigation preflight and field network planning');
})().catch(err=>{console.error(err);process.exitCode=1;});
