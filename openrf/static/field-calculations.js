(()=>{
'use strict';
const C = (() => {
  const finite=(x,name)=>{if(typeof x!=='number'||!Number.isFinite(x))throw Error(name+' must be a finite number.');return x;};
  const range=(x,min,max,name)=>{finite(x,name);if(x<min||x>max)throw Error(name+' must be between '+min+' and '+max+'.');return x;};
  const positive=(x,name)=>{finite(x,name);if(x<=0)throw Error(name+' must be greater than zero.');return x;};
  const nonneg=(x,name)=>{finite(x,name);if(x<0)throw Error(name+' cannot be negative.');return x;};
  const rad=x=>x*Math.PI/180, deg=x=>x*180/Math.PI;
  const frequency=(value,unit)=>{positive(value,'Frequency');const factor={Hz:1,kHz:1e3,MHz:1e6,GHz:1e9}[unit];if(!factor)throw Error('Unknown frequency unit.');const hz=positive(value*factor,'Frequency in Hz');return {Hz:hz,kHz:hz/1e3,MHz:hz/1e6,GHz:hz/1e9,wavelength:299792458/hz};};
  const antenna=(mhz,factor)=>{const w=frequency(mhz,'MHz').wavelength;range(factor,0.01,1,'Length factor');return {wave:w,quarter:w*factor/4,half:w*factor/2,leg:w*factor/4,full:w*factor};};
  const link=(mhz,km,tx,g1,g2,l1,l2,sensitivity)=>{positive(mhz,'Frequency');positive(km,'Distance');[tx,g1,g2,sensitivity].forEach((x)=>finite(x,'Power or gain'));nonneg(l1,'Transmit loss');nonneg(l2,'Receive loss');const loss=20*Math.log10(4*Math.PI*km*1000*mhz*1e6/299792458), received=tx+g1+g2-l1-l2-loss;return {loss,received,margin:received-sensitivity,eirp:tx+g1-l1};};
  const battery=(volts,ah,watts,usable,eff)=>{positive(volts,'Voltage');positive(ah,'Capacity');positive(watts,'Load');range(usable,0.01,100,'Usable capacity');range(eff,0.01,100,'Efficiency');const nominal=volts*ah, delivered=nominal*usable/100*eff/100;return {nominal,delivered,hours:delivered/watts};};
  const solar=(watts,sun,eff,load,capacity)=>{positive(watts,'Panel rating');range(sun,0,24,'Peak sun hours');range(eff,0.01,100,'System efficiency');nonneg(load,'Daily load');positive(capacity,'Energy to replace');const daily=watts*sun*eff/100,net=daily-load;return {daily,net,days:net>0?capacity/net:null};};
  // Planning at the regulated load bus; not a battery management or charging controller.
  const relayPower=(base,extra,duty,volts,ah,usable,conversion,panel,sun,harvest,reserveDays)=>{
    range(base,0.01,10000,'Continuous load (W)');range(extra,0,10000,'Additional active load (W)');range(duty,0,100,'Active time (%)');
    range(volts,0.1,1000,'Pack voltage');range(ah,0.01,100000,'Pack capacity');range(usable,0.01,100,'Usable capacity');range(conversion,0.01,100,'Battery conversion efficiency');
    range(panel,0,100000,'Panel rating');range(sun,0,24,'Peak sun hours');range(harvest,0.01,100,'Solar-to-load efficiency');range(reserveDays,0.1,30,'No-sun reserve days');
    const average=base+extra*duty/100, daily=24*average;
    const pack=battery(volts,ah,average,usable,conversion);
    const dailySolar=panel*sun*harvest/100, balance=dailySolar-daily;
    const reserveEnergy=daily*reserveDays, requiredNominal=reserveEnergy/(usable/100*conversion/100);
    return {average,daily,peak:base+extra,nominal:pack.nominal,delivered:pack.delivered,noSunHours:pack.hours,
      dailySolar,balance,reserveEnergy,requiredNominal,requiredAh:requiredNominal/volts,
      reserveMet:pack.delivered>=reserveEnergy,breakEvenPanel:sun>0?daily/(sun*harvest/100):null};
  };
  const ohm=(a,b,mode)=>{positive(a,'First value');positive(b,'Second value');let v,i,r,p;switch(mode){case 'VI':v=a;i=b;r=v/i;break;case 'VR':v=a;r=b;i=v/r;break;case 'IR':i=a;r=b;v=i*r;break;case 'PV':p=a;v=b;i=p/v;r=v/i;break;case 'PI':p=a;i=b;v=p/i;r=v/i;break;case 'PR':p=a;r=b;i=Math.sqrt(p/r);v=i*r;break;default:throw Error('Select an electrical input pair.');}return {v,i,r,p:v*i};};
  const latlon=(lat,lon)=>{range(lat,-90,90,'Latitude');range(lon,-180,180,'Longitude');};
  const dms=(n,axis)=>{const max=axis==='lat'?90:180;range(n,-max,max,'Coordinate');const ticks=Math.round(Math.abs(n)*3600*100);const d=Math.floor(ticks/360000),m=Math.floor(ticks%360000/6000),s=ticks%6000/100;return `${d}° ${m}′ ${s.toFixed(2)}″ ${axis==='lat'?(n<0?'S':'N'):(n<0?'W':'E')}`;};
  const decimal=(d,m,s,h)=>{if(!['N','S','E','W'].includes(h))throw Error('Invalid hemisphere.');const max=['N','S'].includes(h)?90:180;range(d,0,max,'Degrees');if(!Number.isInteger(d))throw Error('Degrees must be a whole number.');range(m,0,59,'Minutes');if(!Number.isInteger(m))throw Error('Minutes must be a whole number.');nonneg(s,'Seconds');if(s>=60)throw Error('Seconds must be below 60.');return range(d+m/60+s/3600,0,max,'Coordinate')*(['S','W'].includes(h)?-1:1);};
  const distance=(a,b,c,d)=>{latlon(a,b);latlon(c,d);const p=rad(a),q=rad(c),dl=rad(d-b);const h=Math.min(1,Math.max(0,Math.sin((q-p)/2)**2+Math.cos(p)*Math.cos(q)*Math.sin(dl/2)**2));const angle=2*Math.atan2(Math.sqrt(h),Math.sqrt(1-h));const km=6371.0088*angle;const bearing=angle<1e-12||Math.abs(Math.PI-angle)<1e-8||Math.abs(a)===90?null:(deg(Math.atan2(Math.sin(dl)*Math.cos(q),Math.cos(p)*Math.sin(q)-Math.sin(p)*Math.cos(q)*Math.cos(dl)))+360)%360;return {km,miles:km/1.609344,bearing};};
  const dbm=(x,mode)=>{if(mode==='dBm'){finite(x,'Power');const mw=10**(x/10);positive(mw,'Converted power');return {dbm:x,mw,watts:mw/1000};}const mw=positive(x,'Power')*(mode==='W'?1000:1);positive(mw,'Converted power');return {dbm:10*Math.log10(mw),mw,watts:mw/1000};};
  const slope=(horizontal,rise)=>{positive(horizontal,'Horizontal distance');finite(rise,'Elevation change');return {grade:100*rise/horizontal,angle:deg(Math.atan2(rise,horizontal)),distance:Math.hypot(horizontal,rise)};};
  const dateValue=(date)=>{if(typeof date!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(date))throw Error('Enter a valid date.');const d=new Date(date+'T00:00:00Z');if(!Number.isFinite(d.getTime())||d.toISOString().slice(0,10)!==date||d.getUTCFullYear()<1900||d.getUTCFullYear()>2100)throw Error('Use a valid date from 1900 through 2100.');return d;};
  const sun=(date,lat,lon,offset)=>{latlon(lat,lon);range(offset,-12,14,'UTC offset');const d=dateValue(date);const year=d.getUTCFullYear(),day=1+(d-Date.UTC(year,0,1))/86400000;const days=(Date.UTC(year+1,0,1)-Date.UTC(year,0,1))/86400000;const g=2*Math.PI/days*(day-1);const e=229.18*(.000075+.001868*Math.cos(g)-.032077*Math.sin(g)-.014615*Math.cos(2*g)-.040849*Math.sin(2*g));const dec=.006918-.399912*Math.cos(g)+.070257*Math.sin(g)-.006758*Math.cos(2*g)+.000907*Math.sin(2*g)-.002697*Math.cos(3*g)+.00148*Math.sin(3*g);const a=Math.sin(rad(lat))*Math.sin(dec),b=Math.cos(rad(lat))*Math.cos(dec),threshold=Math.cos(rad(90.833));const noon=720-4*lon-e+60*offset; if(a-b>=threshold)return {state:'Sun above horizon all day',rise:null,set:null,daylight:1440,noon};if(a+b<=threshold)return {state:'Sun below horizon all day',rise:null,set:null,daylight:0,noon};const h=deg(Math.acos(Math.max(-1,Math.min(1,(threshold-a)/b))));return {state:'Normal',rise:noon-4*h,set:noon+4*h,daylight:8*h,noon};};
  const moon=(date)=>{const d=dateValue(date);const period=29.530588853;const age=(( (d-Date.UTC(2000,0,6,18,14))/86400000%period)+period)%period;const fraction=age/period;const names=['New moon','Waxing crescent','First quarter','Waxing gibbous','Full moon','Waning gibbous','Last quarter','Waning crescent'];return {age,phase:names[Math.round(fraction*8)%8],illumination:50*(1-Math.cos(2*Math.PI*fraction))};};
  const compass=(bearing,declination)=>{range(bearing,0,360,'True bearing');range(declination,-180,180,'Magnetic declination');const norm=x=>(x%360+360)%360;return {trueBearing:norm(bearing),magnetic:norm(bearing-declination),reciprocal:norm(bearing+180)};};
  // Device clock only; no location-to-timezone inference or network time lookup.
  const deviceTime=(now=new Date())=>{
    if(!Number.isFinite(now.getTime()))throw Error('Device clock unavailable.');
    const pad=x=>String(x).padStart(2,'0');
    return {localDate:`${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())}`,utcDate:now.toISOString().slice(0,10),utc:now.toISOString(),offset:-now.getTimezoneOffset()/60};
  };
  const usableFix=(fix,now=Date.now())=>{
    if(!fix||fix.status!=='fix'||fix.source!=='gpsd'||typeof fix.utc_timestamp!=='string')return false;
    const age=(now-Date.parse(fix.utc_timestamp))/1000;
    return Number.isFinite(age)&&age>=-3&&age<=15&&Number.isFinite(fix.latitude)&&Math.abs(fix.latitude)<=90&&Number.isFinite(fix.longitude)&&Math.abs(fix.longitude)<=180&&Number.isFinite(fix.accuracy_m)&&fix.accuracy_m>=0;
  };
  return {frequency,antenna,link,battery,solar,relayPower,ohm,dms,decimal,distance,dbm,slope,sun,moon,compass,deviceTime,usableFix};
})();
if(typeof module!=='undefined')module.exports=C;


if(typeof window!=='undefined')window.OpenRFFieldCalculations=Object.freeze(C);

})();
