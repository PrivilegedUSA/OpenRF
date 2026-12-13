/* Phase 18B/C/D: one explicitly authorized audio or audio/video WebRTC session, no signaling server. */
(() => {
  'use strict';
  const LIMIT = 32768;
  function localAddress(value) {
    if (/^[a-z0-9-]{1,63}\.local$/i.test(value)) return true;
    if (!/^\d{1,3}(\.\d{1,3}){3}$/.test(value)) return false;
    const [a,b,c,d] = value.split('.').map(Number);
    if ([a,b,c,d].some(x=>x>255) || value.split('.').some(x=>String(Number(x))!==x)) return false;
    return a===10 || (a===172 && b>=16 && b<=31) || (a===192 && b===168) || (a===169 && b===254) || a===127;
  }
  function candidate(line) {
    const p=line.slice(12).trim().split(/ +/);
    return p.length>=8 && p[1]==='1' && p[2].toLowerCase()==='udp' && /^\d+$/.test(p[3]) && localAddress(p[4]) && /^\d+$/.test(p[5]) && Number(p[5])>0 && Number(p[5])<=65535 && p[6]==='typ' && p[7]==='host' && !p.slice(8).some(x=>['raddr','rport','tcptype'].includes(x.toLowerCase()));
  }
  function validateDescription(value, expected, outgoing=false, video=false) {
    if (!value || typeof value!=='object' || value.type!==expected || typeof value.sdp!=='string' || value.sdp.length>LIMIT || /[^\x20-\x7e\r\n]/.test(value.sdp)) throw Error('Invalid or oversized call description.');
    const lines=value.sdp.split(/\r?\n/).filter(Boolean);
    if (lines[0]!=='v=0' || lines.some(l=>l.length>2048 || /\r/.test(l))) throw Error('Invalid session description.');
    const media=lines.filter(l=>l.startsWith('m='));
    const kinds=video?['audio','video']:['audio'];
    if(media.length!==kinds.length || media.some((line,i)=>{
      const m=/^m=(audio|video) ([1-9]\d{0,4}) UDP\/TLS\/RTP\/SAVPF (?:\d+ ?)+$/.exec(line);
      return !m || m[1]!==kinds[i] || Number(m[2])>65535;
    })) throw Error(video?'Expected one encrypted audio and one video section.':'Only one encrypted audio media section is supported.');
    const sections=[];let section=null;
    for(const line of lines){if(line.startsWith('m=')){section=[];sections.push(section);}if(section)section.push(line);}
    const fingerprint=l=>/^a=fingerprint:sha-256 (?:[0-9a-f]{2}:){31}[0-9a-f]{2}$/i.test(l);
    const session=lines.slice(0,lines.indexOf(media[0]));
    if(sections.some(sec=>!sec.includes('a=rtcp-mux') || !(sec.some(fingerprint)||session.some(fingerprint)))) throw Error('Missing DTLS fingerprint or RTCP multiplexing.');
    if(video){
      const mids=sections.map(sec=>sec.filter(l=>/^a=mid:[a-zA-Z0-9_-]{1,32}$/.test(l)));
      if(mids.some(m=>m.length!==1)||mids[0][0]===mids[1][0]||!session.includes('a=group:BUNDLE '+mids.map(m=>m[0].slice(6)).join(' '))) throw Error('Video requires two distinct bundled media sections.');
    }
    for (const line of lines) {
      if (line.startsWith('c=')) {
        const m=/^c=IN IP4 ([^ ]+)$/.exec(line);
        if(!m || (m[1]!=='0.0.0.0' && !localAddress(m[1]))) throw Error('Non-local connection address.');
      }
      if (/^a=(remote-candidates|ice-lite|crypto:)/i.test(line)) throw Error('Unsupported alternate transport.');
      if (line.startsWith('a=rtcp:')) {
        const m=/^a=rtcp:(\d{1,5}) IN IP4 ([^ ]+)$/.exec(line);
        if(!m || Number(m[1])<1 || Number(m[1])>65535 || (m[2]!=='0.0.0.0'&&!localAddress(m[2]))) throw Error('Unsupported alternate RTCP address.');
      }
    }
    const candidates=lines.filter(l=>l.startsWith('a=candidate:'));
    const eligible=candidates.filter(candidate);
    if (!eligible.length || (!outgoing && eligible.length!==candidates.length)) throw Error('No compatible private IPv4 or local mDNS UDP host candidates, or unsupported candidates present.');
    return {type:expected,sdp:lines.filter(l=>!l.startsWith('a=candidate:')||candidate(l)).join('\r\n')+'\r\n'};
  }
  function parse(raw, expected, video=false) {
    if(typeof raw!=='string'||raw.length>LIMIT*2)throw Error('Call description too large.');
    let obj;try{obj=JSON.parse(raw);}catch{throw Error('Paste a complete OpenRF call description.');}
    if (!obj || Object.keys(obj).sort().join(',')!=='sdp,type')throw Error('Unexpected call description fields.');
    return validateDescription(obj,expected,false,video);
  }
  if(typeof module!=='undefined'&&module.exports)module.exports={localAddress,validateDescription,parse};
  // Phase 18D: bounded three-slot full mesh, manually exchanged pair descriptions.
  const ROOM_CODE=/^[a-f0-9]{32}$/;
  const slotOK=n=>Number.isInteger(n)&&n>=1&&n<=3;
  function roomEnvelope(raw, room, self, peer, type, video, nonce=null){
    if(typeof raw!=='string'||raw.length>65536)throw Error('Room message too large.');
    let e;try{e=JSON.parse(raw);}catch{throw Error('Paste a complete room message.');}
    if(!e||Object.keys(e).sort().join(',')!=='description,from,nonce,room,to,v,video'||e.v!==1||!ROOM_CODE.test(room)||e.room!==room||!slotOK(self)||!slotOK(peer)||self===peer||e.from!==peer||e.to!==self||typeof video!=='boolean'||e.video!==video||typeof e.nonce!=='string'||!ROOM_CODE.test(e.nonce)||(nonce!==null&&e.nonce!==nonce))throw Error('Room, participant, mode or invitation mismatch.');
    if((type==='offer'&&peer>=self)||(type==='answer'&&peer<=self))throw Error('Lower-numbered participant must create the offer.');
    return {nonce:e.nonce,description:parse(JSON.stringify(e.description),type,video)};
  }
  if(typeof module!=='undefined'&&module.exports)module.exports.roomEnvelope=roomEnvelope;
  if(typeof document==='undefined')return;
  const $=id=>document.getElementById('local-voice-'+id), panel=$('panel');
  if(!panel)return;
  const status=$('status'), consent=$('consent'), input=$('input'), output=$('output'), audio=$('audio'), videoConsent=$('video-consent'), localVideo=$('preview'), remoteVideo=$('remote-video');
  let groupActive=false;
  let pc=null, stream=null, revision=0, phase='idle', deadline=null, observer=null, videoMode=false;
  const visible=()=>!document.hidden && panel.isConnected && !!panel.closest('.page.active') && !panel.closest('[hidden]');
  const supported=()=>window.isSecureContext && !!navigator.mediaDevices?.getUserMedia && typeof RTCPeerConnection==='function';
  function controls(){
    const idle=phase==='idle'&&!groupActive, connected=phase==='connected';
    $('offer').disabled=!idle||!consent.checked; $('answer').disabled=!idle||!consent.checked;
    $('apply').disabled=phase!=='waiting'; $('hangup').disabled=phase==='idle';
    $('mic').disabled=!connected; $('listen').disabled=!connected||!audio.srcObject;
    $('mic').textContent=stream?.getAudioTracks().some(t=>t.enabled)?'Mute microphone':'Enable microphone';
    const camera=stream?.getVideoTracks?.()[0];
    videoConsent.disabled=!idle; $('camera').disabled=!connected||!camera; $('view').disabled=!connected||!videoMode||!remoteVideo.srcObject;
    $('camera').textContent=camera?.enabled?'Stop sending video':'Send camera video';
    const roomJoin=document.getElementById('local-room-join'), roomConsent=document.getElementById('local-room-consent');
    if(roomJoin&&roomConsent)roomJoin.disabled=!idle||!roomConsent.checked;
    consent.disabled=!idle; input.disabled=!(idle||phase==='waiting');
  }
  function stop(message='Call ended. Microphone and camera released.'){
    revision++;clearTimeout(deadline);deadline=null;
    const old=pc;pc=null;phase='idle';
    if(old){old.onconnectionstatechange=null;old.ontrack=null;old.close();}
    stream?.getTracks().forEach(t=>t.stop());stream=null;
    audio.pause();audio.srcObject=null;for(const v of [localVideo,remoteVideo]){v.pause();v.srcObject=null;v.hidden=true;}
    input.value='';output.value='';consent.checked=false;videoConsent.checked=false;videoMode=false;
    status.textContent=message;controls();
  }
  const current=id=>id===revision && visible() && pc!==null;
  function ensure(id){if(!current(id))throw Error('Call canceled.');}
  function gather(peer,id){
    return new Promise((resolve,reject)=>{
      let timer; const done=()=>{clearTimeout(timer);peer.removeEventListener('icegatheringstatechange',check);resolve();};
      const check=()=>{if(peer.iceGatheringState==='complete')done();};
      timer=setTimeout(()=>{peer.removeEventListener('icegatheringstatechange',check);reject(Error('Local candidate gathering timed out.'));},12000);
      peer.addEventListener('icegatheringstatechange',check);check();
    }).then(()=>ensure(id));
  }
  async function start(kind){
    if(groupActive||phase!=='idle'||!consent.checked||!visible())return;
    let remote; const wantsVideo=videoConsent.checked;
    try{if(!supported())throw Error('A secure browser context and microphone/WebRTC support are required.');if(kind==='answer')remote=parse(input.value,'offer',wantsVideo);}
    catch(e){status.textContent=e.message;return;}
    const id=++revision;videoMode=wantsVideo;phase='preparing';controls();status.textContent=videoMode?'Requesting microphone and camera permission; sending starts disabled.':'Requesting microphone permission; microphone starts muted.';
    deadline=setTimeout(()=>{if(revision===id)stop('Call setup expired. Start again.');},180000);
    try{
      pc=new RTCPeerConnection({iceServers:[],iceTransportPolicy:'all',bundlePolicy:'max-bundle'});
      const peer=pc;
      const media=await navigator.mediaDevices.getUserMedia({audio:true,video:videoMode?{width:{ideal:480,max:640},height:{ideal:360,max:480},frameRate:{ideal:10,max:15}}:false});
      if(!current(id)){media.getTracks().forEach(t=>t.stop());return;}
      stream=media;const track=stream.getAudioTracks()[0];if(!track)throw Error('No microphone track available.');
      track.enabled=false;track.addEventListener('ended',()=>{if(current(id))stop('Microphone disconnected.');});
      const camera=videoMode?stream.getVideoTracks()[0]:null;
      if(videoMode&&!camera)throw Error('No camera track available.');
      if(camera){camera.enabled=false;camera.addEventListener('ended',()=>{if(current(id))stop('Camera disconnected.');});}
      peer.ontrack=event=>{if(!current(id))return;if(event.track.kind==='audio')audio.srcObject=new MediaStream([event.track]);else if(videoMode&&event.track.kind==='video')remoteVideo.srcObject=new MediaStream([event.track]);controls();};
      peer.onconnectionstatechange=()=>{
        if(!current(id))return;
        if(peer.connectionState==='connected'){phase='connected';clearTimeout(deadline);deadline=null;input.value='';output.value='';status.textContent='Connected (peer identity not verified). Enable microphone and listen explicitly; video requires separate sending and viewing actions.';controls();}
        else if(['failed','disconnected','closed'].includes(peer.connectionState))stop('Peer connection ended or failed. Start a new call if needed.');
      };
      if(remote){await peer.setRemoteDescription(remote);ensure(id);}
      peer.addTrack(track,media);if(camera)peer.addTrack(camera,media);
      const description=remote?await peer.createAnswer():await peer.createOffer();ensure(id);
      await peer.setLocalDescription(description);ensure(id);await gather(peer,id);
      output.value=JSON.stringify(validateDescription(peer.localDescription,kind,true,videoMode));input.value='';
      if(phase!=='connected'){phase=remote?'connecting':'waiting';status.textContent=remote?'Return this answer to the caller. Waiting for connection.':'Share this offer privately, then paste the returned answer.';}
      controls();
    }catch(e){if(revision===id)stop('Call setup failed: '+(e instanceof Error?e.message:'browser error'));}
  }
  async function apply(){
    if(phase!=='waiting'||!visible()||!pc)return;
    let answer;try{answer=parse(input.value,'answer',videoMode);}catch(e){status.textContent=e.message;return;}
    const id=revision;phase='connecting';controls();
    try{await pc.setRemoteDescription(answer);ensure(id);input.value='';output.value='';if(phase!=='connected')status.textContent='Connecting directly to peer…';}
    catch(e){if(revision===id)stop('Answer could not be applied. Start again.');}
  }
  consent.checked=false;videoConsent.checked=false;consent.addEventListener('change',controls);
  $('offer').addEventListener('click',()=>start('offer'));$('answer').addEventListener('click',()=>start('answer'));$('apply').addEventListener('click',apply);
  $('hangup').addEventListener('click',()=>stop());
  $('mic').addEventListener('click',()=>{if(phase!=='connected'||!visible())return;const track=stream?.getAudioTracks()[0];if(track){track.enabled=!track.enabled;controls();}});
  $('listen').addEventListener('click',async()=>{if(phase!=='connected'||!visible())return;try{await audio.play();}catch{if(phase==='connected')status.textContent='Audio playback blocked. Try Listen again.';}});
  $('camera').addEventListener('click',()=>{
    if(phase!=='connected'||!visible()||!videoMode)return;
    const track=stream?.getVideoTracks()[0];if(!track)return;
    track.enabled=!track.enabled;
    if(track.enabled){localVideo.srcObject=new MediaStream([track]);localVideo.hidden=false;localVideo.play().catch(()=>{});}
    else{localVideo.pause();localVideo.srcObject=null;localVideo.hidden=true;}
    controls();
  });
  $('view').addEventListener('click',async()=>{if(phase!=='connected'||!visible()||!videoMode||!remoteVideo.srcObject)return;remoteVideo.hidden=false;try{await remoteVideo.play();}catch{if(phase==='connected')status.textContent='Video playback blocked. Try View peer video again.';}});
  const guard=()=>{if(!visible()&&(phase!=='idle'||input.value||output.value||consent.checked||videoConsent.checked))stop('Call information cleared when leaving the workspace.');};
  observer=new MutationObserver(guard);observer.observe(document.getElementById('page-hardware'),{attributes:true,subtree:true,attributeFilter:['class','hidden'],childList:true});
  document.addEventListener('visibilitychange',guard);window.addEventListener('pagehide',()=>stop());
  controls();
  const r=id=>document.getElementById('local-room-'+id), roomPanel=r('panel');
  if(!roomPanel)return;
  const roomVisible=()=>!document.hidden&&roomPanel.isConnected&&!!roomPanel.closest('.page.active')&&!roomPanel.closest('[hidden]');
  const randomCode=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
  let room=null, roomStream=null, roomGeneration=0;
  const peers=new Map();
  const roomStatus=message=>{r('status').textContent=message;};
  const muteRoom=()=>roomStream?.getTracks().forEach(t=>{t.enabled=false;});
  function roomControls(){
    const active=!!room, ready=active&&!!roomStream, connected=ready&&[...peers.values()].some(p=>p.state==='connected'), pending=[...peers.values()].some(p=>p.state!=='idle'&&p.state!=='connected');
    for(const id of ['code','generate','self','consent','video'])r(id).disabled=active;
    r('join').disabled=active||!r('consent').checked; r('leave').disabled=!active;
    r('mic').disabled=!connected||pending; r('camera').disabled=!connected||pending||!room?.video;
    r('mic').textContent=roomStream?.getAudioTracks()[0]?.enabled?'Mute microphone':'Enable microphone';
    r('camera').textContent=roomStream?.getVideoTracks()[0]?.enabled?'Stop sending video':'Send camera video';
    for(const p of peers.values()){
      p.offer.disabled=!ready||p.state!=='idle'||room.self>p.slot;
      p.answer.disabled=!ready||p.state!=='idle'||room.self<p.slot;
      p.apply.disabled=p.state!=='waiting';p.remove.disabled=p.state==='idle';
      p.input.disabled=!ready||!['idle','waiting'].includes(p.state);
      p.listen.disabled=p.state!=='connected'||!p.audio.srcObject;
      p.view.disabled=p.state!=='connected'||!room?.video||!p.video.srcObject;
    }
    controls();
  }
  function removePeer(p,message='Peer disconnected. Pair again if needed.'){
    muteRoom();clearTimeout(p.timer);p.timer=null;
    const old=p.pc;p.pc=null;p.state='idle';p.nonce=null;
    if(old){old.ontrack=null;old.onconnectionstatechange=null;old.close();}
    for(const media of [p.audio,p.video]){media.pause();media.srcObject=null;media.hidden=true;}
    p.input.value='';p.output.value='';p.status.textContent=message;roomControls();
  }
  function leaveRoom(message='Room cleared. Microphone and camera released.'){
    roomGeneration++;muteRoom();for(const p of peers.values())removePeer(p);peers.clear();
    roomStream?.getTracks().forEach(t=>t.stop());roomStream=null;room=null;groupActive=false;
    r('peers').replaceChildren();r('code').value='';r('consent').checked=false;r('video').checked=false;roomStatus(message);roomControls();
  }
  function makePeer(slot){
    const section=document.createElement('section');section.className='field-hotspot-box';
    const heading=document.createElement('h4');heading.textContent='Participant '+slot;section.append(heading);
    const p={slot,state:'idle',pc:null,timer:null,nonce:null};
    function field(key,label,readOnly){const l=document.createElement('label'),el=document.createElement('textarea');el.id='local-room-'+slot+'-'+key;l.htmlFor=el.id;l.textContent=label;el.className='field';el.rows=3;el.maxLength=65536;el.readOnly=readOnly;el.autocomplete='off';el.spellcheck=false;section.append(l,el);p[key]=el;}
    field('input','Received private room message',false);field('output','Your private room message',true);
    const row=document.createElement('div');row.className='button-line';section.append(row);
    function button(key,label,fn){const el=document.createElement('button');el.id='local-room-'+slot+'-'+key;el.className='btn outline';el.type='button';el.textContent=label;el.addEventListener('click',fn);row.append(el);p[key]=el;}
    button('offer','Create offer',()=>pair(p,'offer'));button('answer','Create answer',()=>pair(p,'answer'));button('apply','Apply answer',()=>applyRoom(p));button('listen','Listen',()=>playPeer(p,false));button('view','View video',()=>playPeer(p,true));button('remove','Disconnect peer',()=>removePeer(p));
    p.status=document.createElement('p');p.status.className='small muted';p.status.setAttribute('role','status');p.status.textContent='Not paired.';section.append(p.status);
    for(const kind of ['audio','video']){const el=document.createElement(kind);el.hidden=true;el.id='local-room-'+slot+'-'+kind;el.setAttribute('aria-label','Participant '+slot+' '+kind);if(kind==='video'){el.muted=true;el.playsInline=true;el.style.maxWidth='100%';el.style.width='320px';}section.append(el);p[kind]=el;}
    r('peers').append(section);peers.set(slot,p);
  }
  async function joinRoom(){
    if(room||phase!=='idle'||!roomVisible()||!r('consent').checked)return;
    const code=r('code').value.trim(), self=Number(r('self').value), video=r('video').checked;
    if(!ROOM_CODE.test(code)||!slotOK(self)){roomStatus('Enter a valid room code and participant slot.');return;}
    if(!supported()){roomStatus('Secure browser context and WebRTC media support required.');return;}
    const generation=++roomGeneration;room={code,self,video};groupActive=true;roomControls();roomStatus('Requesting media permission. Sending starts disabled.');
    try{
      const media=await navigator.mediaDevices.getUserMedia({audio:true,video:video?{width:{ideal:320,max:480},height:{ideal:240,max:360},frameRate:{ideal:8,max:10}}:false});
      if(generation!==roomGeneration||!roomVisible()){media.getTracks().forEach(t=>t.stop());if(generation===roomGeneration)leaveRoom();return;}
      roomStream=media;muteRoom();if(!media.getAudioTracks().length||(video&&!media.getVideoTracks().length))throw Error('Required capture track unavailable.');
      for(const t of media.getTracks())t.addEventListener('ended',()=>{if(generation===roomGeneration)leaveRoom('Media disconnected; room cleared.');});
      for(let slot=1;slot<=3;slot++)if(slot!==self)makePeer(slot);
      roomStatus('Room prepared. Pair with intended participants individually.');roomControls();
    }catch{if(generation===roomGeneration)leaveRoom('Media setup failed; room cleared.');}
  }
  const pairCurrent=(p,pc)=>!!room&&roomVisible()&&peers.get(p.slot)===p&&p.pc===pc;
  function pairEnsure(p,pc){if(!pairCurrent(p,pc))throw Error('Pairing canceled.');}
  function gatherRoom(p,pc){return new Promise((resolve,reject)=>{let timer;const check=()=>{if(pc.iceGatheringState==='complete'){clearTimeout(timer);pc.removeEventListener('icegatheringstatechange',check);resolve();}};timer=setTimeout(()=>{pc.removeEventListener('icegatheringstatechange',check);reject(Error('Candidate gathering timed out.'));},12000);pc.addEventListener('icegatheringstatechange',check);check();}).then(()=>pairEnsure(p,pc));}
  async function pair(p,type){
    if(!roomStream||!room||!roomVisible()||p.state!=='idle'||peers.get(p.slot)!==p||(type==='offer'?room.self>=p.slot:room.self<=p.slot))return;
    let remote;try{if(type==='answer')remote=roomEnvelope(p.input.value,room.code,room.self,p.slot,'offer',room.video);}catch(e){p.status.textContent=e.message;return;}
    muteRoom();p.state='preparing';p.nonce=remote?.nonce||randomCode();roomControls();let pc;
    try{
      pc=new RTCPeerConnection({iceServers:[],iceTransportPolicy:'all',bundlePolicy:'max-bundle'});p.pc=pc;
      p.timer=setTimeout(()=>{if(p.pc===pc)removePeer(p,'Pairing expired.');},180000);
      pc.ontrack=e=>{if(!pairCurrent(p,pc))return;if(e.track.kind==='audio')p.audio.srcObject=new MediaStream([e.track]);else if(room.video&&e.track.kind==='video')p.video.srcObject=new MediaStream([e.track]);roomControls();};
      pc.onconnectionstatechange=()=>{if(!pairCurrent(p,pc))return;if(pc.connectionState==='connected'){p.state='connected';clearTimeout(p.timer);p.input.value='';p.output.value='';p.status.textContent='Connected; identity not verified.';roomControls();}else if(['failed','disconnected','closed'].includes(pc.connectionState))removePeer(p);};
      if(remote){await pc.setRemoteDescription(remote.description);pairEnsure(p,pc);}
      for(const track of roomStream.getTracks())pc.addTrack(track,roomStream);
      const d=remote?await pc.createAnswer():await pc.createOffer();pairEnsure(p,pc);await pc.setLocalDescription(d);pairEnsure(p,pc);await gatherRoom(p,pc);
      if(p.state!=='connected'){p.output.value=JSON.stringify({v:1,room:room.code,from:room.self,to:p.slot,video:room.video,nonce:p.nonce,description:validateDescription(pc.localDescription,type,true,room.video)});p.input.value='';p.state=remote?'connecting':'waiting';p.status.textContent=remote?'Return answer privately.':'Share offer privately and return answer.';}roomControls();
    }catch{if(p.pc===pc||(!pc&&p.state==='preparing'))removePeer(p,'Pair setup failed.');}
  }
  async function applyRoom(p){
    if(!room||!roomVisible()||p.state!=='waiting'||!p.pc)return;
    let e;try{e=roomEnvelope(p.input.value,room.code,room.self,p.slot,'answer',room.video,p.nonce);}catch(err){p.status.textContent=err.message;return;}
    const pc=p.pc;p.state='connecting';roomControls();try{await pc.setRemoteDescription(e.description);pairEnsure(p,pc);p.input.value='';p.output.value='';if(p.state!=='connected')p.status.textContent='Connecting…';}catch{if(p.pc===pc)removePeer(p,'Answer failed.');}
  }
  async function playPeer(p,video){if(!roomVisible()||p.state!=='connected'||!p.pc)return;const el=video?p.video:p.audio;if(!el.srcObject)return;if(video)el.hidden=false;try{await el.play();}catch{if(p.state==='connected')p.status.textContent='Playback blocked. Try again.';}}
  function toggleRoom(kind){if(!roomVisible()||!roomStream||![...peers.values()].some(p=>p.state==='connected')||[...peers.values()].some(p=>!['connected','idle'].includes(p.state)))return;const t=roomStream.getTracks().find(t=>t.kind===kind);if(t){t.enabled=!t.enabled;roomControls();}}
  r('generate').addEventListener('click',()=>{if(!room)r('code').value=randomCode();});r('consent').addEventListener('change',roomControls);r('join').addEventListener('click',joinRoom);r('leave').addEventListener('click',()=>leaveRoom());r('mic').addEventListener('click',()=>toggleRoom('audio'));r('camera').addEventListener('click',()=>toggleRoom('video'));
  const roomGuard=()=>{if(!roomVisible()&&(room||r('code').value||r('consent').checked||r('video').checked))leaveRoom('Room cleared when leaving workspace.');};
  const roomObserver=new MutationObserver(roomGuard);roomObserver.observe(document.getElementById('page-hardware'),{attributes:true,subtree:true,attributeFilter:['class','hidden'],childList:true});document.addEventListener('visibilitychange',roomGuard);window.addEventListener('pagehide',()=>leaveRoom());r('consent').checked=false;r('video').checked=false;roomControls();
})();
