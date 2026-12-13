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
  // Bounded arithmetic grammar; never evaluates JavaScript or accesses the DOM.
  const calculator=(expression,angle='deg',answer=null)=>{
    if(typeof expression!=='string'||expression.length>256)throw Error('Enter an expression of at most 256 characters.');
    if(!['deg','rad'].includes(angle))throw Error('Select degrees or radians.');
    const tokens=[];let pos=0;
    const source=expression.replace(/×/g,'*').replace(/÷/g,'/').replace(/−/g,'-').replace(/π/g,'pi');
    while(pos<source.length){
      const rest=source.slice(pos), match=/^(?:\s+|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?|[a-zA-Z]+|[+\-*/^()%])/.exec(rest);
      if(!match)throw Error('Unsupported character in expression.');
      if(!/^\s+$/.test(match[0]))tokens.push(match[0].toLowerCase());
      pos+=match[0].length;
    }
    let i=0;
    const take=t=>tokens[i]===t?(i++,true):false;
    const requireToken=t=>{if(!take(t))throw Error('Expected '+t+'.');};
    const checked=x=>{if(!Number.isFinite(x))throw Error('Undefined result or outside numeric range.');return Object.is(x,-0)?0:x;};
    const toRad=x=>angle==='deg'?(x%360)*Math.PI/180:x;
    const fromRad=x=>angle==='deg'?x*180/Math.PI:x;
    const functions=new Map([
      ['sqrt',Math.sqrt],['abs',Math.abs],['ln',Math.log],['log',Math.log10],['exp',Math.exp],
      ['sin',x=>Math.sin(toRad(x))],['cos',x=>Math.cos(toRad(x))],
      ['tan',x=>{const r=toRad(x);if(Math.abs(Math.cos(r))<1e-15)throw Error('Tangent undefined or too close to a pole.');return Math.tan(r);}],
      ['asin',x=>fromRad(Math.asin(x))],['acos',x=>fromRad(Math.acos(x))],['atan',x=>fromRad(Math.atan(x))]
    ]);
    function atom(){
      if(take('(')){const x=sum();requireToken(')');return x;}
      const t=tokens[i++];
      if(t===undefined)throw Error('Incomplete expression.');
      if(/^(?:\d|\.)/.test(t))return checked(Number(t));
      if(t==='pi')return Math.PI;if(t==='e')return Math.E;
      if(t==='ans'){if(!Number.isFinite(answer))throw Error('Calculate a result before using Ans.');return answer;}
      if(functions.has(t)){requireToken('(');const x=sum();requireToken(')');return checked(functions.get(t)(x));}
      throw Error('Expected a number, constant, function or parenthesis.');
    }
    function postfix(){let x=atom();while(take('%'))x=checked(x/100);return x;}
    function power(){const x=postfix();if(!take('^'))return x;const y=unary();if(x===0&&y===0)throw Error('Zero to the zero power is undefined here.');return checked(x**y);}
    function unary(){if(take('+'))return unary();if(take('-'))return checked(-unary());return power();}
    function product(){let x=unary();while(tokens[i]==='*'||tokens[i]==='/'){const op=tokens[i++],y=unary();if(op==='/'&&y===0)throw Error('Cannot divide by zero.');x=checked(op==='*'?x*y:x/y);}return x;}
    function sum(){let x=product();while(tokens[i]==='+'||tokens[i]==='-'){const op=tokens[i++],y=product();x=checked(op==='+'?x+y:x-y);}return x;}
    const result=checked(sum());if(i!==tokens.length)throw Error('Unexpected token; use explicit multiplication and parentheses.');return result;
  };
  // A simple fraction view, not symbolic arithmetic. Bound numerator and denominator.
  const calculatorFraction=x=>{
    if(!Number.isFinite(x)||Math.abs(x)>Number.MAX_SAFE_INTEGER/10000)return null;
    if(Number.isInteger(x))return String(x);
    const a=Math.abs(x), sign=x<0?'-':'';
    for(let d=1;d<=10000;d++){
      const n=Math.round(a*d);
      if(n&&Math.abs(n/d-a)<=1e-12*Math.min(1,a))return sign+n+'/'+d;
    }
    return null;
  };
  // Each linear unit is expressed in its category's common base unit (SI except volume L).
  // US customary liquid and Imperial units are deliberately distinct.
  const conversionTable = {
    length:['Distance / length',{mm:['Millimeter (mm)',.001],cm:['Centimeter (cm)',.01],m:['Meter (m)',1],km:['Kilometer (km)',1000],in:['Inch (in)',.0254],ft:['Foot (ft)',.3048],yd:['Yard (yd)',.9144],mi:['Mile (mi)',1609.344],nmi:['Nautical mile (nmi)',1852]}],
    temperature:['Temperature',{C:['Celsius (°C)',1],F:['Fahrenheit (°F)',1],K:['Kelvin (K)',1]}],
    mass:['Mass / weight',{mg:['Milligram (mg)',1e-6],g:['Gram (g)',.001],kg:['Kilogram (kg)',1],oz:['Ounce (oz)',.028349523125],lb:['Pound (lb)',.45359237],stone:['Stone (st)',6.35029318],tonUS:['US short ton',907.18474],tonne:['Metric tonne',1000]}],
    volume:['Liquid volume',{ml:['Milliliter (mL)',.001],L:['Liter (L)',1],m3:['Cubic meter (m³)',1000],tspUS:['US teaspoon',3.785411784/768],tbspUS:['US tablespoon',3.785411784/256],flozUS:['US fluid ounce',3.785411784/128],cupUS:['US customary cup',3.785411784/16],ptUS:['US liquid pint',3.785411784/8],qtUS:['US liquid quart',3.785411784/4],galUS:['US liquid gallon',3.785411784],flozImp:['Imperial fluid ounce',4.54609/160],ptImp:['Imperial pint',4.54609/8],qtImp:['Imperial quart',4.54609/4],galImp:['Imperial gallon',4.54609]}],
    speed:['Speed',{mps:['Meters per second (m/s)',1],kph:['Kilometers per hour (km/h)',1000/3600],mph:['Miles per hour (mph)',1609.344/3600],kn:['Knots (kn)',1852/3600],fps:['Feet per second (ft/s)',.3048]}],
    pressure:['Pressure',{Pa:['Pascal (Pa)',1],hPa:['Hectopascal (hPa)',100],kPa:['Kilopascal (kPa)',1000],bar:['Bar',100000],mbar:['Millibar',100],psi:['Pounds per square inch (psi)',.45359237*9.80665/.0254**2],atm:['Standard atmosphere (atm)',101325],mmHg:['Millimeters mercury (conventional)',133.322387415],inHg:['Inches mercury (conventional)',3386.388640341]}],
    energy:['Energy',{J:['Joule (J)',1],kJ:['Kilojoule (kJ)',1000],Wh:['Watt-hour (Wh)',3600],kWh:['Kilowatt-hour (kWh)',3600000],cal:['Thermochemical calorie (cal)',4.184],kcal:['Thermochemical kilocalorie (kcal)',4184],BTU:['International Table BTU',1055.05585262]}],
    power:['Power',{mW:['Milliwatt (mW)',.001],W:['Watt (W)',1],kW:['Kilowatt (kW)',1000],hp:['Mechanical horsepower (hp)',745.6998715822702]}],
    voltage:['Voltage',{uV:['Microvolt (µV)',1e-6],mV:['Millivolt (mV)',.001],V:['Volt (V)',1],kV:['Kilovolt (kV)',1000]}],
    current:['Current',{uA:['Microampere (µA)',1e-6],mA:['Milliampere (mA)',.001],A:['Ampere (A)',1],kA:['Kiloampere (kA)',1000]}],
    resistance:['Resistance',{mohm:['Milliohm (mΩ)',.001],ohm:['Ohm (Ω)',1],kohm:['Kilohm (kΩ)',1000],Mohm:['Megohm (MΩ)',1e6]}],
    charge:['Electric charge / capacity',{mAh:['Milliamp-hour (mAh)',3.6],Ah:['Amp-hour (Ah)',3600],C:['Coulomb (C)',1]}],
    area:['Area',{m2:['Square meter (m²)',1],km2:['Square kilometer (km²)',1e6],ft2:['Square foot (ft²)',.3048**2],mi2:['Square mile (mi²)',1609.344**2],acre:['International acre',4046.8564224],ha:['Hectare (ha)',10000]}],
    angle:['Angle',{deg:['Degree (°)',Math.PI/180],rad:['Radian (rad)',1],arcmin:['Arcminute',Math.PI/10800],arcsec:['Arcsecond',Math.PI/648000],turn:['Full turn',2*Math.PI]}],
    time:['Duration',{ms:['Millisecond (ms)',.001],s:['Second (s)',1],min:['Minute (min)',60],h:['Hour (h)',3600],day:['24-hour day',86400],week:['7-day week',604800]}],
    frequency:['Frequency',{Hz:['Hertz (Hz)',1],kHz:['Kilohertz (kHz)',1000],MHz:['Megahertz (MHz)',1e6],GHz:['Gigahertz (GHz)',1e9]}]
  };
  const conversionCategories=()=>Object.entries(conversionTable).map(([id,[label]])=>({id,label}));
  const conversionUnits=category=>{
    if(!Object.hasOwn(conversionTable,category))throw Error('Unknown conversion category.');
    return Object.entries(conversionTable[category][1]).map(([id,[label]])=>({id,label}));
  };
  const convert=(value,category,from,to)=>{
    finite(value,'Input');conversionUnits(category);
    const units=conversionTable[category][1];
    if(!Object.hasOwn(units,from)||!Object.hasOwn(units,to))throw Error('Choose units in the same category.');
    let result;
    if(category==='temperature'){
      const minimum={C:-273.15,F:-459.67,K:0};
      if(value<minimum[from])throw Error('Temperature cannot be below absolute zero.');
      if(from===to)return value;
      // Work directly between scales to avoid cancellation near zero Celsius/Fahrenheit.
      if(from==='C')result=to==='F'?value*1.8+32:value+273.15;
      if(from==='F')result=to==='C'?(value-32)/1.8:(value+459.67)/1.8;
      if(from==='K')result=to==='C'?value-273.15:value*1.8-459.67;
      if(value===minimum[from])result=minimum[to];
    }else result=value*(units[from][1]/units[to][1]);
    finite(result,'Result');
    if(category!=='temperature'&&value!==0&&result===0)throw Error('Result too small for numeric precision.');
    return result===0?0:result;
  };
  // Phase 16C: manual planning only; bounded inputs avoid misleading overflow.
  const campPeople=x=>{range(x,1,10000,'People');if(!Number.isInteger(x))throw Error('People must be a whole number.');return x;};
  const campPlan=(people,days,rate,reserve,stock)=>{
    campPeople(people);range(days,0.01,3650,'Days');range(rate,0.001,100000,'Daily amount per person');range(reserve,0,100,'Extra reserve (%)');range(stock,0,1e12,'Available amount');
    const daily=people*rate, base=daily*days, total=base*(1+reserve/100);
    return {daily,base,total,extra:total-base,shortage:Math.max(0,total-stock),surplus:Math.max(0,stock-total),daysAvailable:stock/daily};
  };
  const campEndurance=(stock,rate,reserve)=>{
    range(stock,0,1e12,'Stock');range(rate,0.001,1e9,'Daily use');range(reserve,0,100,'Stock held in reserve (%)');
    const usable=stock*(1-reserve/100);return {usable,reserved:stock-usable,days:usable/rate,hours:24*usable/rate};
  };
  const campFuel=(distance,efficiency,stock,reserve,mode)=>{
    range(distance,0,1e6,'Trip distance');range(efficiency,0.01,10000,'Fuel economy');range(stock,0,1e6,'Available fuel');range(reserve,0,100,'Extra reserve (%)');
    let used, rangePerUnit;
    if(mode==='US (mi, mpg, gal)'){rangePerUnit=efficiency;used=distance/efficiency;}
    else if(mode==='Metric (km, L/100 km, L)'){rangePerUnit=100/efficiency;used=distance*efficiency/100;}
    else throw Error('Select a fuel unit system.');
    const total=used*(1+reserve/100);return {used,total,shortage:Math.max(0,total-stock),range:stock*rangePerUnit};
  };
  const campStove=(stock,burn,hours,days,reserve)=>{
    range(stock,0,1e6,'Fuel mass (g)');range(burn,0.01,1e5,'Burn rate (g/h)');range(hours,0.01,24,'Burn hours per day');range(days,0.01,3650,'Days');range(reserve,0,100,'Extra reserve (%)');
    const daily=burn*hours,total=daily*days*(1+reserve/100);return {daily,total,shortage:Math.max(0,total-stock),daysAvailable:stock/daily};
  };
  const campTravel=(distance,speed,stops)=>{
    range(distance,0.001,100000,'Route distance');range(speed,0.01,500,'Moving speed');range(stops,0,100000,'Stop minutes');
    const moving=distance/speed,total=moving+stops/60;return {moving,total,pace:60/speed,average:distance/total};
  };
  const campPace=(distance,minutes)=>{
    range(distance,0.001,100000,'Distance');range(minutes,0.01,1e7,'Elapsed minutes');return {pace:minutes/distance,speed:60*distance/minutes};
  };
  const campEnergy=(active, idle, hours, volts, ah, usable, efficiency, panel, sun, harvest)=>{
    range(active,0,10000,'Active load');range(idle,0,10000,'Idle load');range(hours,0,24,'Active hours per day');
    range(volts,0.1,1000,'Pack voltage');range(ah,0.01,100000,'Pack capacity');range(panel,0,100000,'Panel rating');range(sun,0,24,'Peak sun hours');range(harvest,0.01,100,'Solar efficiency');
    const daily=active*hours+idle*(24-hours);positive(daily,'Daily energy use');
    const pack=battery(volts,ah,daily/24,usable,efficiency);
    const dailySolar=panel===0?0:solar(panel,sun,harvest,daily,pack.delivered).daily;
    return {daily,average:daily/24,delivered:pack.delivered,noSunDays:pack.hours/24,dailySolar,balance:dailySolar-daily};
  };
  // NWS wind chill; narrower supported chart range, no extrapolation.
  const windChill=(t,v)=>{range(t,-50,50,'Air temperature (°F)');range(v,3,60,'Wind speed (mph)');if(v<=3)throw Error('Wind chill requires wind above 3 mph.');const w=v**0.16;return 35.74+0.6215*t-35.75*w+0.4275*t*w;};
  // NOAA WPC screening formula and Rothfusz regression, including humidity adjustments.
  const heatIndex=(t,rh)=>{
    range(t,80,112,'Air temperature (°F)');range(rh,0,100,'Relative humidity (%)');
    let hi=(0.5*(t+61+(t-68)*1.2+rh*0.094)+t)/2;
    if(hi>=80){hi=-42.379+2.04901523*t+10.14333127*rh-0.22475541*t*rh-0.00683783*t*t-0.05481717*rh*rh+0.00122874*t*t*rh+0.00085282*t*rh*rh-0.00000199*t*t*rh*rh;
      if(rh<13&&t>=80&&t<=112)hi-=((13-rh)/4)*Math.sqrt((17-Math.abs(t-95))/17);
      else if(rh>85&&t>=80&&t<=87)hi+=((rh-85)/10)*((87-t)/5);
    }
    if(hi>130)throw Error('Above supported heat-index range — extreme heat conditions; do not rely on a numeric estimate.');
    return hi;
  };
  // 16M: dimensional arithmetic only. All dimensions within each tool use the selected unit.
  const construction=(tool,v)=>{
    if(!v||!['ft','m'].includes(v.unit))throw Error('Choose feet or meters.');
    const unit=v.unit, area=unit+'²', volume=unit+'³', rows=[];
    const dim=(key)=>range(v[key],0.000001,1000000,key);
    const zero=(key)=>range(v[key],0,1000000,key);
    const whole=(key)=>{const value=range(v[key],1,1000000,key);if(!Number.isInteger(value))throw Error(key+' must be a whole number.');return value;};
    const add=(name,value,u='')=>{if(!Number.isFinite(value))throw Error('Result outside numeric range.');rows.push([name,value,u]);};
    const purchase=(name,value)=>{const count=Math.ceil(value);if(!Number.isSafeInteger(count))throw Error('Purchase count outside numeric range.');rows.push([name,count.toLocaleString('en-US'),'']);};
    const waste=(value)=>value+value*range(v.waste,0,100,'Waste allowance')/100;
    const net=(gross)=>{const opening=zero('openings');if(opening>=gross)throw Error('Openings must be smaller than gross area.');return gross-opening;};
    const vol=(value)=>{add('Net volume',value,volume);add('Volume with waste',waste(value),volume);add('Volume with waste',unit==='ft'?waste(value)/27:waste(value)/0.764554857984,'yd³');add('Volume with waste',unit==='ft'?waste(value)*0.028316846592:waste(value),'m³');};
    const cover=(value,label='Purchase units (round up)')=>{add('Net coverage',value,area);add('Coverage with waste',waste(value),area);purchase(label,waste(value)/dim('coverage'));};
    switch(tool){
      case 'room':{const l=dim('length'),w=dim('width'),h=dim('height'),p=2*(l+w);add('Floor / ceiling area',l*w,area);add('Perimeter',p,unit);add('Gross wall area',p*h,area);add('Net wall area',net(p*h),area);add('Room volume',l*w*h,volume);add('Floor diagonal',Math.hypot(l,w),unit);break;}
      case 'triangle':{const r=dim('run'),h=zero('rise');add('Hypotenuse / diagonal',Math.hypot(r,h),unit);add('Triangle area',r*h/2,area);add('Slope angle',Math.atan2(h,r)*180/Math.PI,'°');add('Grade',100*h/r,'%');add('Rise per 12 run',12*h/r,':12');break;}
      case 'square':{const l=dim('length'),w=dim('width'),a=dim('diagonal1'),b=dim('diagonal2'),d=Math.hypot(l,w);add('Theoretical rectangle diagonal',d,unit);add('Measured diagonal difference',Math.abs(a-b),unit);add('First diagonal difference from ideal',Math.abs(a-d),unit);add('Second diagonal difference from ideal',Math.abs(b-d),unit);break;}
      case 'roof':{const l=dim('length'),w=dim('width'),p=range(v.pitch,0,48,'Rise per 12 run'),factor=Math.hypot(1,p/12);add('Roof slope angle',Math.atan(p/12)*180/Math.PI,'°');add('Roof grade',p/12*100,'%');add('Symmetric gable rise',w/2*p/12,unit);add('Symmetric gable slope length',w/2*factor,unit);cover(l*w*factor,'Roofing purchase units');break;}
      case 'concrete':{const value=dim('length')*dim('width')*dim('depth')*whole('sections');vol(value);purchase('Bags (round up)',waste(value)/dim('yield'));break;}
      case 'fill':vol(dim('length')*dim('width')*dim('depth'));break;
      case 'lumber':{const l=dim('length'),w=dim('width'),d=dim('depth'),q=whole('quantity'),count=Math.ceil(waste(q)),cubic=l*w*d*q;add('Net wood volume',cubic,volume);add('Board feet (entered dimensions)',cubic*(unit==='ft'?12:12/0.028316846592),'bd ft');purchase('Boards including waste',count);add('Board feet including rounded board count',l*w*d*count*(unit==='ft'?12:12/0.028316846592),'bd ft');break;}
      case 'studs':{const l=dim('length'),s=dim('spacing'),count=Math.ceil(l/s)+1;purchase('Basic stud positions, both ends included',count);purchase('Studs with waste',waste(count));break;}
      case 'sheets':cover(net(dim('length')*dim('width')),'Sheets (area-only estimate)');break;
      case 'tile':cover(net(dim('length')*dim('width')),'Tiles / packages (area-only estimate)');break;
      case 'masonry':cover(net(dim('length')*dim('height')),'Blocks / bricks (area-only estimate)');break;
      case 'paint':{const surface=net(dim('length')*dim('height')),coats=whole('coats'),amount=waste(surface*coats)/dim('coverage');add('Net surface',surface,area);add('Coverage including coats and waste',waste(surface*coats),area);add('Estimated paint amount',amount,'containers');purchase('Whole containers',amount);break;}
      case 'deck':{const l=dim('length'),w=dim('width'),bw=dim('boardWidth'),gap=zero('gap'),bl=dim('boardLength'),count=Math.ceil((w+gap)/(bw+gap)),segments=Math.ceil(l/bl);purchase('Board rows',count);purchase('Stock lengths per row (no offcut reuse)',segments);purchase('Stock boards including waste',waste(count*segments));break;}
      default:throw Error('Unknown construction calculator.');
    }
    return rows;
  };
  // 16N: scale actual trial inputs; ingredient volumes are never treated as finished yield.
  const naturalBuilding=(tool,v)=>{
    if(!v||typeof v!=='object')throw Error('Enter trial values.');
    const rows=[];
    const add=(name,value,unit='')=>{if(!Number.isFinite(value)||Math.abs(value)>1e15)throw Error('Result outside numeric range.');rows.push([name,value,unit]);};
    const pos=(key)=>range(v[key],0.000001,1000000,key);
    const qty=(key)=>range(v[key],0,1000000,key);
    const count=(key)=>{const x=pos(key);if(!Number.isSafeInteger(x))throw Error(key+' must be a whole number.');return x;};
    const extra=x=>x+x*range(v.waste,0,100,'Extra allowance')/100;
    if(tool==='shrink'){
      if(!['mm','in'].includes(v.unit))throw Error('Choose mm or inches.');
      const fresh=pos('fresh'),dry=pos('dry');
      add('Measured linear shrinkage',100*(fresh-dry)/fresh,'%');
      add('Modeled fresh dimension for target dry size',pos('target')*fresh/dry,v.unit);
      return rows;
    }
    if(!['kg','lb','L','US gal'].includes(v.basis))throw Error('Choose one ingredient unit.');
    const soil=pos('soil'),sand=qty('sand'),fiber=qty('fiber'),water=qty('water');
    const solids=soil+sand+fiber;
    const ingredients=[['Clay-bearing soil / clay',soil],['Added sand / aggregate',sand],['Dry fiber',fiber],['Added water (total)',water]];
    if(tool==='ratio'){
      const target=pos('total'),factor=target/solids;
      for(const [name,value] of ingredients)add(name,value*factor,v.basis);
      add('Water relative to dry ingredient amount',100*water/solids,'%');
      return rows;
    }
    let target,yieldAmount,unit;
    if(tool==='adobe'||tool==='ceb'){
      target=count('blocks');yieldAmount=count('yield');unit='blocks';
    }else if(tool==='cob'||tool==='plaster'){
      if(!['ft','m'].includes(v.unit))throw Error('Choose feet or meters.');
      const gross=pos('length')*pos('height'),openings=qty('openings');
      if(openings>=gross)throw Error('Openings must be smaller than gross area.');
      target=(gross-openings)*pos('depth');yieldAmount=pos('yield');unit=v.unit+'³';
      add('Net surface area',gross-openings,v.unit+'²');
    }else throw Error('Unknown natural-building calculator.');
    const required=tool==='adobe'||tool==='ceb'?Math.ceil(extra(target)):extra(target);
    const batches=Math.ceil(required/yieldAmount);
    if(!Number.isSafeInteger(batches)||batches>1000000)throw Error('Trial batch count outside supported range.');
    add('Target finished quantity',target,unit);add('Target with extra allowance',required,unit);
    add('Whole trial-size batches',batches);add('Modeled finished yield',batches*yieldAmount,unit);
    for(const [name,value] of ingredients)add(name,value*batches,v.basis);
    return rows;
  };
  return {naturalBuilding,construction,campPlan,campEndurance,campFuel,campStove,campTravel,campPace,campEnergy,windChill,heatIndex,conversionCategories,conversionUnits,convert,calculator,calculatorFraction,frequency,antenna,link,battery,solar,relayPower,ohm,dms,decimal,distance,dbm,slope,sun,moon,compass,deviceTime,usableFix};
})();
if(typeof module!=='undefined')module.exports=C;


if(typeof window!=='undefined')window.OpenRFFieldCalculations=Object.freeze(C);

})();
