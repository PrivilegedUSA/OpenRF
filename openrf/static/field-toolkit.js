/* OpenRF Field Toolkit — local calculations and explicit local context reads. */
(()=>{'use strict';
const C=window.OpenRFFieldCalculations;if(!C)return;
const n=(key,label,value)=>({key,label,value,type:'number'}), s=(key,label,value,options)=>({key,label,value,options});
const out=(label,value,unit='')=>[label,value,unit];
const date=(key,label)=>({key,label,value:C.deviceTime().utcDate,type:'date'});
const clock=m=>{if(m===null)return "No event";const t=Math.round(m),day=Math.floor(t/1440),mins=((t%1440)+1440)%1440;return `${String(Math.floor(mins/60)).padStart(2,"0")}:${String(mins%60).padStart(2,"0")}${day?` (${day>0?"+":""}${day} day)`:""}`;};
const tools=[
{id:'antenna',title:'Antenna lengths',desc:'Estimate physical element lengths from frequency and a selected shortening factor.',fields:[n('f','Frequency (MHz)',146.52),n('k','Length factor (0–1)',0.95)],run:v=>{const r=C.antenna(v.f,v.k);return [out('Free-space wavelength',r.wave,'m'),out('Quarter-wave element',r.quarter,'m'),out('Half-wave total',r.half,'m'),out('Dipole leg (each)',r.leg,'m'),out('Full-wave estimate',r.full,'m'),out('Quarter-wave element',r.quarter*39.37007874,'in')]},note:'Approximate starting dimensions only. Actual resonance depends on antenna geometry, wire, surroundings and feed arrangement; trim and verify with suitable test equipment. The factor is not a measured cable velocity factor.'},
{id:'frequency',title:'Frequency & wavelength',desc:'Convert frequency units and find wavelength in free space.',fields:[n('f','Frequency',915),s('unit','Unit','MHz',['Hz','kHz','MHz','GHz'])],run:v=>{const r=C.frequency(v.f,v.unit);return [out('Hertz',r.Hz,'Hz'),out('Kilohertz',r.kHz,'kHz'),out('Megahertz',r.MHz,'MHz'),out('Gigahertz',r.GHz,'GHz'),out('Wavelength',r.wavelength,'m'),out('Wavelength',r.wavelength*100,'cm')]},note:'Uses the defined vacuum speed of light, 299,792,458 m/s. Wavelength differs in other media.'},
{id:'link',title:'Radio link budget',desc:'Estimate point-to-point signal power and margin under free-space conditions.',fields:[n('f','Frequency (MHz)',915),n('d','Distance (km)',5),n('tx','Transmit power (dBm)',20),n('g1','TX antenna gain (dBi)',2),n('g2','RX antenna gain (dBi)',2),n('l1','TX system loss (dB)',1),n('l2','RX system loss (dB)',1),n('s','Receiver sensitivity (dBm)',-120)],run:v=>{const r=C.link(v.f,v.d,v.tx,v.g1,v.g2,v.l1,v.l2,v.s);return [out('Free-space path loss',r.loss,'dB'),out('Estimated received power',r.received,'dBm'),out('Estimated margin',r.margin,'dB'),out('Estimated EIRP',r.eirp,'dBm')]},note:'Does not account for terrain, Fresnel obstruction, interference, fading or receiver-specific conditions. Positive margin is not proof of connectivity or lawful transmit power.'},
{id:'dbm',title:'RF power conversion',desc:'Convert between dBm, milliwatts and watts.',fields:[n('p','Power',20),s('mode','Unit','dBm',['dBm','mW','W'])],run:v=>{const r=C.dbm(v.p,v.mode);return [out('dBm',r.dbm,'dBm'),out('Milliwatts',r.mw,'mW'),out('Watts',r.watts,'W')]},note:'This converts absolute power, not antenna gain (dBi) or relative loss (dB).'},
{id:'battery',title:'Battery runtime',desc:'Estimate runtime from nominal pack voltage, capacity and average load.',fields:[n('v','Nominal pack voltage (V)',12),n('a','Pack capacity (Ah)',10),n('w','Average device load (W)',8),n('u','Usable capacity (%)',80),n('e','Conversion efficiency (%)',90)],run:v=>{const r=C.battery(v.v,v.a,v.w,v.u,v.e);return [out('Nominal energy',r.nominal,'Wh'),out('Usable delivered energy',r.delivered,'Wh'),out('Estimated runtime',r.hours,'hours'),out('Estimated runtime',r.hours/24,'days')]},note:'Use whole-pack rated capacity, not the sum of series cell capacities. Real runtime varies with temperature, load, battery condition, BMS limits and converter efficiency.'},
{id:'solar',title:'Solar charging',desc:'Estimate daily harvest and the time to replace energy while powering a daily load.',fields:[n('w','Panel rating (W)',30),n('s','Peak sun hours per day',4),n('e','Overall system efficiency (%)',75),n('l','Daily load (Wh)',30),n('c','Energy to replace (Wh)',100)],run:v=>{const r=C.solar(v.w,v.s,v.e,v.l,v.c);return [out('Estimated daily harvest',r.daily,'Wh'),out('Daily energy surplus',r.net,'Wh'),out('Days to replace energy',r.days===null?'No net charging':r.days,'')]},note:'Peak sun hours are equivalent full-power sunlight, not daylight duration. Weather, shading, battery charging limits and conversion losses affect actual output. Not a charger or battery safety design.'},
{id:'relay-power',title:'Relay node power planner',desc:'Model a continuous relay load plus additional active load, no-sun battery reserve and daily solar energy. Defaults are illustrative, not device readings.',fields:[n('base','Continuous load (W)',5),n('extra','Additional active load (W)',3),n('duty','Active time (%)',25),n('v','Nominal pack voltage (V)',12),n('ah','Pack capacity (Ah)',20),n('usable','Usable capacity (%)',80),n('conv','Battery-to-load efficiency (%)',90),n('panel','Solar panel rating (W; 0 = none)',60),n('sun','Peak sun hours per day',4),n('harvest','Solar-to-load overall efficiency (%)',75),n('days','Target no-sun reserve (days)',2)],run:v=>{const r=C.relayPower(v.base,v.extra,v.duty,v.v,v.ah,v.usable,v.conv,v.panel,v.sun,v.harvest,v.days);return [out('Average modeled load',r.average,'W'),out('Peak modeled load (both loads)',r.peak,'W'),out('Daily load energy',r.daily,'Wh'),out('Usable battery energy at load',r.delivered,'Wh'),out('Estimated no-sun runtime',r.noSunHours,'hours'),out('Estimated daily solar energy at load',r.dailySolar,'Wh'),out('Daily energy balance',r.balance,'Wh'),out('No-sun reserve target',r.reserveEnergy,'Wh'),out('Reserve assessment',r.reserveMet?'Meets modeled reserve':'Below modeled reserve'),out('Nominal battery for target reserve',r.requiredNominal,'Wh'),out('Nominal capacity for target reserve',r.requiredAh,'Ah'),out('Daily-energy break-even panel rating',r.breakEvenPanel===null?'Undefined — zero sun':r.breakEvenPanel,r.breakEvenPanel===null?'':'W')]},note:'Planning only — not battery telemetry, a charge controller, a wiring design or a deployment guarantee. Use measured load at the regulated device bus, including all radios and peripherals; solar efficiency includes the entire solar-to-load path. Average daily balance ignores storage timing, charging limits, weather, temperature, aging and startup peaks. Break-even is not a recommended panel size. No automatic power or network changes.'},
{id:'ohm',title:'Electrical / Ohm’s law',desc:'Solve voltage, current, resistance and power for a positive DC resistive load.',fields:[s('mode','Known quantities','VI',['VI','VR','IR','PV','PI','PR']),n('a','First value (see pair)',12),n('b','Second value (see pair)',2)],run:v=>{const r=C.ohm(v.a,v.b,v.mode);return [out('Voltage',r.v,'V'),out('Current',r.i,'A'),out('Resistance',r.r,'Ω'),out('Power',r.p,'W')]},note:'V = volts, I = amperes, R = ohms, P = watts. Example: VI means first value is voltage and second is current. Ideal resistive DC calculation, not a fuse, wiring or electrical safety rating.'},
{id:'coords',title:'Decimal to DMS',desc:'Convert decimal degrees to degrees, minutes and seconds.',fields:[n('lat','Latitude (−90 to 90)',38.35),n('lon','Longitude (−180 to 180)',-120.65)],run:v=>[out('Latitude',C.dms(v.lat,'lat')),out('Longitude',C.dms(v.lon,'lon'))],note:'Illustrative or manually entered coordinates unless you explicitly copy a fresh GPS snapshot. Datum is unchanged by format conversion.'},
{id:'decimal',title:'DMS to decimal',desc:'Convert a coordinate with hemisphere into signed decimal degrees.',fields:[n('d','Degrees',120),n('m','Minutes',39),n('s','Seconds',0),s('h','Hemisphere','W',['N','S','E','W'])],run:v=>[out('Decimal degrees',C.decimal(v.d,v.m,v.s,v.h),'°')],note:'South and west produce negative values. Convert latitude and longitude separately. Datum is unchanged.'},
{id:'distance',title:'Distance & bearing',desc:'Calculate great-circle distance and initial true bearing between two coordinates.',fields:[n('a','Start latitude',38.35),n('b','Start longitude',-120.65),n('c','End latitude',38.58),n('d','End longitude',-121.49)],run:v=>{const r=C.distance(v.a,v.b,v.c,v.d);return [out('Great-circle distance',r.km,'km'),out('Great-circle distance',r.miles,'mi'),out('Initial true bearing',r.bearing===null?'Undefined':r.bearing,r.bearing===null?'':'°')]},note:'Initial coordinates are illustrative. Spherical Earth approximation. Not road distance, magnetic compass bearing, elevation profile or a route safety assessment.'}
,
{id:'slope',title:'Elevation & slope',desc:'Calculate grade, slope angle and straight-line slope distance from manual measurements.',fields:[n('h','Horizontal distance (m)',100),n('r','Elevation change (m)',15)],run:v=>{const r=C.slope(v.h,v.r);return [out('Grade',r.grade,'%'),out('Slope angle',r.angle,'°'),out('Slope distance',r.distance,'m')]},note:'Manual measurements only. Not a terrain profile, trail grade or GPS reading.'},
{id:'terrain',title:'Local terrain elevation',desc:'Sample a locally installed HGT terrain grid at a selected coordinate.',fields:[n('lat','Latitude',38.35),n('lon','Longitude',-120.65)],note:'Modeled ground elevation from an operator-imported terrain file, not GNSS altitude or a surveyed height. Initial coordinates are illustrative. No online lookup, no saved query. Install HGT files using the offline terrain tools.'},
{id:'sun',title:'Sunrise & sunset',desc:'Approximate sunrise, sunset, solar noon and total daylight for a selected local date and coordinates.',fields:[{...date('date','Local calendar date'),value:C.deviceTime().localDate},n('lat','Latitude',38),n('lon','Longitude',-120),n('offset','Local UTC offset (hours, include DST)',C.deviceTime().offset)],run:v=>{const r=C.sun(v.date,v.lat,v.lon,v.offset);return [out('Condition',r.state),out('Sunrise (local offset)',clock(r.rise)),out('Sunset (local offset)',clock(r.set)),out('Solar noon',clock(r.noon)),out('Daylight',r.daylight/60,'h')]},note:'Approximate solar geometry at a level horizon; terrain, altitude, refraction and weather affect actual times. The device date/offset can be copied explicitly; confirm the offset for the intended location and date. No timezone lookup. Not for safety-critical timing.'},
{id:'moon',title:'Moon phase',desc:'Estimate lunar age, phase and illumination at 00:00 UTC on a selected date.',fields:[date('date','UTC date')],run:v=>{const r=C.moon(v.date);return [out('Approximate phase',r.phase),out('Lunar age',r.age,'days'),out('Approximate illumination',r.illumination,'%')]},note:'Mean synodic month approximation, not a high-precision ephemeris or a moonrise prediction.'},
{id:'compass',title:'Bearing reference',desc:'Convert a true bearing to magnetic bearing using manually entered magnetic declination.',fields:[n('bearing','True bearing (°)',90),n('declination','Declination (° east positive)',0)],run:v=>{const r=C.compass(v.bearing,v.declination);return [out('True bearing',r.trueBearing,'°'),out('Magnetic bearing',r.magnetic,'°'),out('Reciprocal true bearing',r.reciprocal,'°')]},note:'Not a live compass. Enter a trustworthy local declination. A future hardware driver must supply a calibrated heading.'} ,
{id:'camp-water',title:'Water planning',desc:'Enter your own group water-use assumptions, duration, extra reserve and available drinking-quality water. Defaults are examples, not recommendations.',fields:[n('people','People',2),n('days','Trip days',3),n('rate','Liters per person per day',4),n('reserve','Extra reserve (%)',25),n('stock','Available liters',20)],run:v=>{const r=C.campPlan(v.people,v.days,v.rate,v.reserve,v.stock);return [out('Group daily use',r.daily,'L'),out('Planned total with reserve',r.total,'L'),out('Planned total',C.convert(r.total,'volume','L','galUS'),'US gal'),out('Extra reserve',r.extra,'L'),out('Additional water needed',r.shortage,'L'),out('Surplus above plan',r.surplus,'L'),out('Stock duration at entered rate',r.daysAvailable,'days')]},note:'Arithmetic only, not a hydration prescription or a safe ration. Needs vary with heat, exertion, age and health; include cooking, hygiene and other uses where relevant. Do not ration drinking water to match a target duration. Water quality and availability are not verified.'},
{id:'camp-food',title:'Food planning',desc:'Estimate total food energy using your own daily target and available food energy. Defaults are illustrative only.',fields:[n('people','People',2),n('days','Trip days',3),n('rate','Food energy per person per day (kcal)',2500),n('reserve','Extra reserve (%)',25),n('stock','Available food energy (kcal)',12000)],run:v=>{const r=C.campPlan(v.people,v.days,v.rate,v.reserve,v.stock);return [out('Group daily food energy',r.daily,'kcal'),out('Planned total with reserve',r.total,'kcal'),out('Extra reserve',r.extra,'kcal'),out('Additional food energy needed',r.shortage,'kcal'),out('Surplus above plan',r.surplus,'kcal'),out('Stock duration at entered rate',r.daysAvailable,'days')]},note:'Not a nutrition recommendation or emergency ration. Enter targets appropriate to each person or a group average. Energy alone does not establish adequate nutrition, food safety, allergies or dietary suitability.'},
{id:'camp-endurance',title:'Supply endurance',desc:'Use any consistent supply unit: meals, liters, fuel mass, batteries or other consumables.',fields:[n('stock','Available quantity (your unit)',24),n('rate','Group daily use (same unit)',6),n('reserve','Stock held in reserve (%)',25)],run:v=>{const r=C.campEndurance(v.stock,v.rate,v.reserve);return [out('Usable quantity',r.usable),out('Reserved quantity',r.reserved),out('Estimated duration before reserve',r.days,'days'),out('Estimated duration before reserve',r.hours,'hours')]},note:'Assumes constant usage and no spoilage, leakage or replenishment. Reserve is a percentage of stock, unlike the extra-demand reserve in water and food planners. Do not use for medical dosing or life-support decisions.'},
{id:'camp-fuel',title:'Vehicle fuel planning',desc:'Estimate fuel for the entire route (including return/detours) from entered fuel economy.',fields:[s('mode','Unit system','US (mi, mpg, gal)',['US (mi, mpg, gal)','Metric (km, L/100 km, L)']),n('distance','Total route distance (mi or km)',150),n('efficiency','Fuel economy (mpg or L/100 km)',25),n('stock','Available fuel (US gal or L)',10),n('reserve','Extra reserve (%)',25)],run:v=>{const r=C.campFuel(v.distance,v.efficiency,v.stock,v.reserve,v.mode),u=v.mode.startsWith('US')?'US gal':'L';return [out('Modeled trip consumption',r.used,u),out('Planned total with reserve',r.total,u),out('Additional fuel needed',r.shortage,u),out('Theoretical range before empty (no reserve)',r.range,v.mode.startsWith('US')?'mi':'km')]},note:'When changing unit systems, re-enter all values; the form does not convert them. Range is not guaranteed. Terrain, towing, idling, weather and vehicle condition affect consumption. Never plan to run a tank empty.'},
{id:'camp-stove',title:'Camp stove fuel',desc:'Plan stove fuel by measured or manufacturer-rated burn rate and estimated operating time.',fields:[n('stock','Available fuel mass (g, excluding container)',230),n('burn','Fuel burn rate (g/hour)',100),n('hours','Total burn hours per day',0.5),n('days','Trip days',3),n('reserve','Extra reserve (%)',25)],run:v=>{const r=C.campStove(v.stock,v.burn,v.hours,v.days,v.reserve);return [out('Daily fuel use',r.daily,'g'),out('Planned total with reserve',r.total,'g'),out('Additional fuel needed',r.shortage,'g'),out('Stock duration at entered rate',r.daysAvailable,'days')]},note:'Illustrative arithmetic only; wind, altitude, temperature and stove setting change consumption. Use approved fuel and operate outdoors away from enclosed spaces; this is not a combustion or carbon monoxide safety assessment.'},
{id:'camp-travel',title:'Hiking & travel time',desc:'Estimate elapsed travel time from actual route distance, planned moving speed and total stops.',fields:[s('unit','Distance unit','mi',['mi','km']),n('distance','Route distance (selected unit)',8),n('speed','Moving speed (selected unit/hour)',2),n('stops','Total stop minutes',30)],run:v=>{const r=C.campTravel(v.distance,v.speed,v.stops);return [out('Moving time',r.moving,'hours'),out('Elapsed time including stops',r.total,'hours'),out('Moving pace',r.pace,'min/'+v.unit),out('Overall average speed',r.average,v.unit+'/h')]},note:'Re-enter values when changing units. Use route distance, not straight-line distance. No automatic terrain, elevation, weather, daylight or fatigue correction. Allow extra time and do not use as a rescue or arrival guarantee.'},
{id:'camp-pace',title:'Measured hiking pace',desc:'Compute average pace and speed from manually entered distance and elapsed time.',fields:[s('unit','Distance unit','mi',['mi','km']),n('distance','Distance traveled (selected unit)',5),n('minutes','Elapsed minutes (including any stops)',120)],run:v=>{const r=C.campPace(v.distance,v.minutes);return [out('Average pace',r.pace,'min/'+v.unit),out('Average speed',r.speed,v.unit+'/h')]},note:'Manual historical inputs; no GPS measurement. Re-enter distance when changing units. Previous pace does not establish future trail conditions or arrival time.'},
{id:'camp-energy',title:'Daily camp power budget',desc:'Estimate battery endurance and daily solar balance using active and idle device loads. Defaults are illustrative, not hardware readings.',fields:[n('active','Total active load (W)',10),n('idle','Total idle load (W)',2),n('hours','Active hours per day',2),n('volts','Pack voltage (V)',12),n('ah','Pack capacity (Ah)',10),n('usable','Usable capacity (%)',80),n('eff','Battery-to-load efficiency (%)',90),n('panel','Solar panel rating (W; 0 = none)',30),n('sun','Peak sun hours per day',4),n('harvest','Solar-to-load efficiency (%)',75)],run:v=>{const r=C.campEnergy(v.active,v.idle,v.hours,v.volts,v.ah,v.usable,v.eff,v.panel,v.sun,v.harvest);return [out('Daily energy use',r.daily,'Wh'),out('Average load',r.average,'W'),out('Usable delivered battery energy',r.delivered,'Wh'),out('Estimated battery endurance without sun',r.noSunDays,'days'),out('Daily solar harvest at load',r.dailySolar,'Wh'),out('Daily energy balance',r.balance,'Wh')]},note:'Reuses battery and solar models. Idle applies to the remaining hours; zero idle assumes no load. Positive daily balance does not prove continuous operation or charging feasibility. Weather, BMS, power peaks and conversion losses matter. Use measured loads and safe charging hardware.'},
{id:'camp-chill',title:'Wind chill',desc:'Estimate apparent cold from manually entered air temperature and wind speed using the NWS formula.',fields:[n('temp','Air temperature (°F; −50 to 50)',20),n('wind','Wind speed (mph; above 3 to 60)',15)],run:v=>{const t=C.windChill(v.temp,v.wind);return [out('Estimated wind chill',t,'°F'),out('Estimated wind chill',C.convert(t,'temperature','F','C'),'°C')]},note:'Restricted to a conservative chart range. Formula estimates exposed-skin cooling; not a forecast, safe exposure duration or frostbite diagnosis. Wet clothing, sun and individual factors affect risk.'},
{id:'camp-heat',title:'Heat index',desc:'Estimate apparent heat using manually entered temperature and relative humidity with the NOAA WPC formula.',fields:[n('temp','Air temperature (°F; 80 to 112)',90),n('humidity','Relative humidity (%)',60)],run:v=>{const t=C.heatIndex(v.temp,v.humidity);return [out('Estimated heat index',t,'°F'),out('Estimated heat index',C.convert(t,'temperature','F','C'),'°C')]},note:'Shade and light-wind estimate, not a live warning or safe exposure time. Direct sun, exertion and individual health can increase danger. Extreme combinations are not reliably modeled; this tool refuses estimates above 130°F. Do not use a low result as reassurance.'}

];

// All dimensions (including stock thickness, pitch spacing and product yields) are in the chosen base unit.
const buildingUnit=s('unit','Length unit for every dimension','ft',['ft','m']);
const wasteField=n('waste','Extra waste allowance (%)',10);
const length=n('length','Length (selected unit)',12), width=n('width','Width (selected unit)',10), height=n('height','Height (selected unit)',8);
const openings=n('openings','Total area of openings to subtract (selected unit²)',0);
const coverage=(label,value)=>n('coverage',label+' (selected unit²)',value);
const building=(id,title,desc,fields,note)=>({id:'build-'+id,title,desc,fields:[buildingUnit,...fields],run:v=>C.construction(id,v),note:'Illustrative defaults. Use the same length unit for ALL dimensions (ft or m; e.g. 4 inches ≈ 0.333333 ft). Area and volume use that unit squared or cubed. '+note+' Quantity planning only; no structural adequacy, loads, spans, code compliance or construction safety assessment.'});
const buildingTools=[
  building('room','Room & building dimensions','Rectangular floor, ceiling, perimeter, walls and interior volume.',[length,width,height,openings],'Enter total openings across all four walls. No irregular shapes or multiple rooms.'),
  building('triangle','Right triangle & slope','Find diagonal, angle, area, grade and rise/run.',[n('run','Horizontal run (selected unit)',4),n('rise','Vertical rise (selected unit)',3)],'A mathematical right triangle only; no rafter cuts or load calculations.'),
  building('square','Rectangle diagonal check','Compare measured diagonals with the ideal rectangular diagonal.',[length,width,n('diagonal1','First measured diagonal (selected unit)',15.62),n('diagonal2','Second measured diagonal (selected unit)',15.62)],'Equal diagonals alone do not prove a structure is square. Check side lengths, alignment and angles separately.'),
  building('roof','Roof pitch & roofing quantity','Model a simple symmetrical gable with uniform pitch.',[n('length','Total roof horizontal length incl. overhang (selected unit)',24),n('width','Total roof horizontal width incl. overhang (selected unit)',16),n('pitch','Pitch: rise per 12 horizontal units',6),coverage('Manufacturer net coverage per roofing package',33.3),wasteField],'Pitch is unitless. No hips, valleys, dormers, flashing, cuts or underlayment. Use installed coverage, not gross package area.'),
  building('concrete','Concrete slabs & rectangular footings','Volume and bags from identical rectangular sections.',[length,width,n('depth','Thickness / depth (selected unit)',4/12),n('sections','Number of identical sections',1),n('yield','Manufacturer wet yield per bag (selected unit³)',0.6),wasteField],'Confirm actual product yield. Do not double-count intersecting sections. No mix design, reinforcement or footing sizing.'),
  building('fill','Gravel & fill','Rectangular volume and extra material allowance.',[length,width,n('depth','Depth (selected unit)',0.5),wasteField],'No density, weight or compaction estimate; confirm loose vs compacted supply volume with supplier.'),
  building('lumber','Lumber & board feet','Estimate board feet and purchases for identical stock boards.',[n('length','Board length (selected unit)',8),n('width','Board width (selected unit)',6/12),n('depth','Board thickness (selected unit)',2/12),n('quantity','Number of identical boards',10),wasteField],'Use actual dimensions for volume or nominal dimensions if quoting nominal board feet. Not a cut list; no grade or span assessment.'),
  building('studs','Basic wall stud count','Evenly spaced positions along one straight wall, including both ends.',[length,n('spacing','Maximum planned on-center spacing (selected unit)',16/12),wasteField],'Spacing is user supplied, not a recommendation. Excludes corners, openings, blocking, extra studs, plates and structural design.'),
  building('sheets','Drywall & plywood','Area-only sheet purchase estimate for one rectangular surface.',[length,width,openings,coverage('Usable coverage per sheet',32),wasteField],'Use each wall separately if needed. No sheet layout, seam, orientation or cut optimization.'),
  building('tile','Flooring & tile','Area-only flooring or tile package estimate.',[length,width,openings,coverage('Installed coverage per tile or package',15),wasteField],'Coverage may include grout spacing depending on product; no pattern, cuts or layout optimization.'),
  building('masonry','Brick & block quantity','Area-based estimate for one rectangular wall face.',[length,height,openings,coverage('Installed face area per unit including joints',0.89),wasteField],'Use modular installed face area, including mortar joints. No mortar volume, corners, bond patterns, reinforcement or load-bearing design.'),
  building('paint','Paint & coatings','Estimate containers for one surface and multiple coats.',[length,height,openings,n('coats','Number of coats',2),coverage('Manufacturer coverage per container per coat',350),wasteField],'Use label coverage for actual substrate. Container size is user-selected (e.g. gallon or liter); no automatic conversion.'),
  building('deck','Decking board quantities','Rectangular deck with parallel board rows and no offcut reuse.',[length,width,n('boardWidth','Actual face width (selected unit)',5.5/12),n('gap','Planned gap (selected unit)',0.125/12),n('boardLength','Available stock board length (selected unit)',12),wasteField],'The length is along the boards. Counts are geometric stock estimates, not a safe joint or support layout. Verify manufacturer spacing and framing requirements.')
];
tools.push(...buildingTools);

// Natural-building guides and trial-based calculators: no assumed finished yield or universal recipe.
const earthBasis=s('basis','Ingredient measurement unit (one basis for all)','kg',['kg','lb','L','US gal']);
const earthIngredients=[n('soil','Clay-bearing soil / clay (dry)', ''),n('sand','Added sand / aggregate (dry; 0 if none)',''),n('fiber','Dry fiber / straw (0 if none)',''),n('water','Total added water including fiber wetting (0 if none)','')];
const earthUnit=s('unit','Finished dimensions / trial volume unit','ft',['ft','m']);
const earthWaste=n('waste','Extra material allowance (%)',10);
const earthCaution=' For small nonstructural trial samples only. Not a strength, moisture resistance or code assessment. Use clean suitable soil, control dust, protect drying samples from rain and frost, and obtain qualified testing/design before construction. No universal recipe or cure time.';
const earth=(id,title,desc,fields,note)=>({id:'earth-'+id,title,desc,fields,run:v=>C.naturalBuilding(id,v),note:note+earthCaution});
const earthBlocks=[earthBasis,...earthIngredients,n('blocks','Target number of finished blocks',''),n('yield','Measured usable dried blocks from one trial batch',''),earthWaste];
const earthSurface=[earthBasis,...earthIngredients,earthUnit,n('length','Finished surface length (selected unit)',''),n('height','Finished surface height (selected unit)',''),n('openings','Openings to subtract (selected unit²)',0),n('depth','Finished thickness (selected unit)',''),n('yield','Measured finished volume from one trial (selected unit³)',''),earthWaste];
const earthTools=[
  earth('ratio','Custom ingredient ratio & trial recipe','Scale your own dry ingredient proportions; enter water separately in the same unit.',[earthBasis,...earthIngredients,n('total','Target total dry ingredient amount','')],'Mass (kg/lb) and loose measured volume (L/US gal) are different bases; do not mix them. Example for arithmetic only: 2 parts soil, 3 sand, 0.1 fiber, 1 water. Not a tested formula. Loose ingredient volumes do not add up to finished volume.'),
  earth('adobe','Adobe brick batches','Scale quantities from the actual count of usable, dried bricks produced by a small trial.',earthBlocks,'Adobe: clay-bearing soil binds mineral grains; sand and optional straw may reduce cracking. Form small test bricks, let them dry evenly, inspect cracking and deformation, and count only usable trial specimens. Source: NPS, Pecos National Historical Park, Preservation (2020). Use the shrinkage tool to compare dimensions.'),
  earth('ceb','Compressed earth block batches','Scale measured output of a trial made using the intended press, soil and moisture conditions.',earthBlocks,'Compressed earth blocks need suitable soil grading, moisture and controlled compaction. Compare trial batches, measure dried dimensions and seek appropriate durability and strength tests. Source: GTZ, Compressed Earth Block, Vol. I, Manual of Production (1995). This tool does not calculate cement/lime stabilization, compaction pressure or press settings.'),
  earth('cob','Cob volume & trial batches','Estimate finished volume for a simple rectangular nonstructural sample panel using measured dry trial yield.',earthSurface,'Cob commonly uses earth and plant fiber; added sand depends on soil grading. One research example (Kabore & Ouellet-Plamondon, Materials 2024, DOI 10.3390/ma17030736) used 100 mass parts clay, 3 parts wheat fiber, 25 parts water for clay and 6.15 for fiber wetting (31.15 total added water). Specific tested materials for infill only; do not treat this as a general local-soil recipe. Measure actual yield and shrinkage.'),
  earth('plaster','Earthen plaster coverage','Estimate material batches for one rectangular surface from measured dried sample coverage and thickness.',earthSurface,'Earthen plaster can use clay-bearing earth with compatible aggregate and optional fiber. Test small patches on the actual substrate for adhesion, cracking and drying; keep thickness and preparation consistent. Source: NPS, Pecos National Historical Park, Preservation (2020). Do not assume water resistance or use this as a waterproofing specification.'),
  earth('shrink','Measured shrinkage & mold dimensions','Compare one fresh dimension with its dried measurement and estimate a fresh dimension for the desired dry size.',[s('unit','Length unit for all three dimensions','mm',['mm','in']),n('fresh','Measured fresh dimension',''),n('dry','Measured fully dried dimension',''),n('target','Desired dried dimension','')],'Repeat separately for each axis of a representative test brick or sample. Negative shrinkage means expansion. The estimate assumes the same linear change in the next batch; it does not predict cracking, strength, volume change or drying time.')
];
tools.push(...earthTools);

const groups={radio:['antenna','frequency','link','dbm'],power:['battery','solar','relay-power','ohm'],navigation:['coords','decimal','distance','slope','terrain'],outdoors:['sun','moon','compass'],camping:['camp-water','camp-food','camp-endurance','camp-fuel','camp-stove','camp-travel','camp-pace','camp-energy','battery','solar','camp-chill','camp-heat'],construction:buildingTools.map(t=>t.id),'natural-building':earthTools.map(t=>t.id),calculator:[],conversions:[],media:[],inventory:[],'trip-planner':[],schedule:[],'medical-id':[]};
const keys=Object.keys(groups), $=id=>document.getElementById('field-toolkit-'+id);
if(!$('form'))return;
let active=null,group=null,revision=0,gpsRequest=0,fix=null,expiryTimer=null;const remembered={},choice={};
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
function fmt(x){if(typeof x!=='number')return String(x);if(!Number.isFinite(x))throw Error('Result outside numeric range.');return x!==0&&(Math.abs(x)<0.0001||Math.abs(x)>=1e12)?x.toExponential(5):new Intl.NumberFormat('en-US',{maximumSignificantDigits:9}).format(x);}
const invalidate=()=>{revision++;$('results').replaceChildren(el('p','Inputs changed — select Calculate to update.','muted'));};
function render(rows){for(const [name,value,unit] of rows){const b=el('div',undefined,'field-toolkit-result');b.append(el('span',name,'muted small'),el('strong',fmt(value)+(unit?' '+unit:'')));$('results').append(b);}}
async function calculate(){const fields=$('form').querySelectorAll('input,select');const v={};const mine=++revision;$('results').replaceChildren();try{for(const f of fields){if(!f.value.trim()||!f.checkValidity())throw Error('Enter a valid value for '+f.parentElement.firstChild.textContent+'.');v[f.name]=f.type==='number'?Number(f.value):f.value;}remembered[active.id]=v;if(active.id!=='terrain'){render(active.run(v));return;}
    C.dms(v.lat,'lat');C.dms(v.lon,'lon');$('results').append(el('p','Reading installed terrain…','muted'));
    const r=await window.OpenRFCore.requestJSON('/api/field-toolkit/terrain',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({latitude:v.lat,longitude:v.lon})});
    if(mine!==revision)return;$('results').replaceChildren();
    if(r.status!=='local_terrain'||!Number.isFinite(r.elevation_m)){render([out('Terrain','Unavailable — no valid local HGT sample'),out('Tile',r.tile||'Outside supported tile bounds')]);return;}
    render([out('Modeled ground elevation',r.elevation_m,'m'),out('Modeled ground elevation',r.elevation_m*3.280839895,'ft'),out('Tile',r.tile),out('Source','Imported HGT — unverified provenance')]);
  }catch(e){if(mine===revision)$('results').replaceChildren(el('p',e.message,'field-toolkit-error'));}}
function button(label,fn){const b=el('button',label,'btn outline');b.type='button';b.addEventListener('click',fn);return b;}
function copyGps(pairs){if(!C.usableFix(fix)){$('gps-status').textContent='No fresh GPS fix with known accuracy — read local GPS again.';return;}for(const [name,key] of pairs)$('form').elements.namedItem(name).value=fix[key];invalidate();$('gps-status').textContent+= ' · Copied to calculator as editable snapshot inputs.';}
function copyTime(){const t=C.deviceTime();$('form').elements.namedItem('date').value=active.id==='sun'?t.localDate:t.utcDate;if(active.id==='sun')$('form').elements.namedItem('offset').value=t.offset;invalidate();showTime(t);}
function showTime(t=C.deviceTime()){$('time-status').textContent=`Device clock snapshot: ${t.localDate} · UTC offset ${t.offset>=0?'+':''}${t.offset} h · ${t.utc} (UTC). Clock and timezone not independently verified.`;}
function clearGps(message='GPS snapshot cleared.'){gpsRequest++;fix=null;clearTimeout(expiryTimer);$('read-gps').disabled=false;$('gps-status').textContent=message;}
async function readGps(){clearGps('Reading local gpsd…');const mine=gpsRequest;$('read-gps').disabled=true;try{
  const r=await window.OpenRFCore.requestJSON('/api/navigation/gnss',{cache:'no-store',headers:{'X-OpenRF-GNSS-Consent':'field-toolkit'}});
  if(mine!==gpsRequest)return;if(!C.usableFix(r)){$('gps-status').textContent=`GPS: ${r.status==='fix'?'stale or invalid':r.status||'unavailable'} — ${r.message||'No usable fresh fix with known accuracy.'}`;return;}
  fix=r;$('gps-status').textContent=`GPS snapshot: ${r.latitude}, ${r.longitude} · estimated horizontal error ${r.accuracy_m} m · ${r.utc_timestamp} · age at read ${Math.max(0,(Date.now()-Date.parse(r.utc_timestamp))/1000).toFixed(1)} s · ${r.source_device||'gpsd receiver'}`+(Number.isFinite(r.altitude_m)?` · GNSS altitude ${r.altitude_m} m (${r.altitude_reference||'unknown reference'})`:'')+(Number.isFinite(r.heading_degrees)?` · reported course ${r.heading_degrees}° (not compass heading)`:'');
  expiryTimer=setTimeout(()=>{if(mine===gpsRequest)clearGps('GPS snapshot expired — read again to copy a fresh fix. Previously copied inputs remain editable historical values.');},Math.max(0,15000-(Date.now()-Date.parse(r.utc_timestamp))));
}catch(e){if(mine===gpsRequest)$('gps-status').textContent='Local GPS unavailable — check gpsd and receiver connection.';}finally{if(mine===gpsRequest)$('read-gps').disabled=false;}}
$('read-gps').addEventListener('click',readGps);$('clear-gps').addEventListener('click',()=>clearGps());$('read-time').addEventListener('click',()=>showTime());
function selectTool(t){revision++;active=t;choice[group]=t.id;$('selector').value=t.id;$('heading').textContent=t.title;$('description').textContent=t.desc;$('note').textContent=t.note;$('form').replaceChildren();for(const f of t.fields){const l=el('label');l.append(el('span',f.label));const input=el(f.options?'select':'input',undefined,'field');input.name=f.key;if(f.options){for(const o of f.options){const opt=el('option',o);opt.value=o;input.append(opt);}}else{input.type=f.type||'number';if(input.type==='number')input.step='any';input.required=true;}input.value=remembered[t.id]?.[f.key]??f.value;l.append(input);$('form').append(l);}
  const actions=el('div',undefined,'field-context-actions');const latlon=[['lat','latitude'],['lon','longitude']];if(['coords','sun','terrain'].includes(t.id))actions.append(button('Use fresh GPS coordinates',()=>copyGps(latlon)));if(t.id==='distance')actions.append(button('GPS → start',()=>copyGps([['a','latitude'],['b','longitude']])),button('GPS → end',()=>copyGps([['c','latitude'],['d','longitude']])));if(['sun','moon'].includes(t.id))actions.append(button('Use device date / time',copyTime));if(actions.childNodes.length)$('form').append(actions);
  const go=el('button',t.id==='terrain'?'Look up local terrain':'Calculate','btn primary');go.type='submit';$('form').append(go);if(t.id==='terrain')$('results').replaceChildren(el('p','Enter coordinates and select Look up local terrain.','muted'));else calculate();}
function open(key,focus=false){if(!Object.hasOwn(groups,key))return;revision++;group=key;for(const k of keys){const tab=$('tab-'+k);tab.setAttribute('aria-selected',String(k===key));tab.tabIndex=k===key?0:-1;} $('panel').setAttribute('aria-labelledby','field-toolkit-tab-'+key);const standalone=key==='calculator'||key==='conversions'||key==='media'||key==='inventory'||key==='trip-planner'||key==='schedule'||key==='medical-id';$('context').hidden=standalone||key==='camping'||key==='construction'||key==='natural-building';$('specialized').hidden=standalone;$('calculator').hidden=key!=='calculator';$('conversions').hidden=key!=='conversions';$('media').hidden=key!=='media';$('inventory').hidden=key!=='inventory';$('trip-planner').hidden=key!=='trip-planner';$('schedule').hidden=key!=='schedule';$('medical-id').hidden=key!=='medical-id';const terrainPanel=document.getElementById('radio-terrain-panel');if(terrainPanel)terrainPanel.hidden=standalone||key==='camping'||key==='construction'||key==='natural-building';if(!standalone){$('selector').replaceChildren();for(const id of groups[key]){const t=tools.find(x=>x.id===id),opt=el('option',t.title);opt.value=id;$('selector').append(opt);}selectTool(tools.find(x=>x.id===(choice[key]||groups[key][0])));}window.OpenRFWorkspaceTabs?.remember('field-toolkit',key);if(focus)$('tab-'+key).focus({preventScroll:true});}
keys.forEach((key,i)=>{const tab=$('tab-'+key);tab.addEventListener('click',()=>open(key));tab.addEventListener('keydown',e=>{const j=e.key==='ArrowRight'?(i+1)%keys.length:e.key==='ArrowLeft'?(i+keys.length-1)%keys.length:e.key==='Home'?0:e.key==='End'?keys.length-1:-1;if(j>=0){e.preventDefault();open(keys[j],true);}});});
$('selector').addEventListener('change',()=>{if(group!=='calculator'&&group!=='conversions'&&group!=='media'&&group!=='inventory'&&group!=='trip-planner'&&group!=='schedule'&&group!=='medical-id')selectTool(tools.find(t=>t.id===$('selector').value));});
$('form').addEventListener('submit',e=>{e.preventDefault();if(group!=='calculator'&&group!=='conversions'&&group!=='media'&&group!=='inventory'&&group!=='trip-planner'&&group!=='schedule'&&group!=='medical-id')calculate();});$('form').addEventListener('input',invalidate);
// A unit-system switch must not silently reinterpret a previously entered quantity.
$('form').addEventListener('change',e=>{const name=e.target.name;let fields=[];
  if(active?.id==='camp-fuel'&&name==='mode')fields=['distance','efficiency','stock'];
  if(active?.id==='camp-travel'&&name==='unit')fields=['distance','speed'];
  if(active?.id==='camp-pace'&&name==='unit')fields=['distance'];
  if((group==='construction'&&name==='unit')||(group==='natural-building'&&['unit','basis'].includes(name)))fields=[...$('form').querySelectorAll('input[type=number]')].map(f=>f.name);
  if(fields.length){for(const field of fields)$('form').elements.namedItem(field).value='';remembered[active.id]={...Object.fromEntries([...$('form').querySelectorAll('input,select')].map(f=>[f.name,f.value]))};invalidate();$('results').replaceChildren(el('p','Units changed — re-enter the cleared quantities and select Calculate.','muted'));}
});
window.OpenRFInventoryCalculator=Object.freeze({copy(tool,stock,source){
  if(!['camp-water','camp-food','camp-endurance'].includes(tool)||!Number.isFinite(stock)||stock<0||typeof source!=='string')return;
  choice.camping=tool;open('camping');$('form').elements.namedItem('stock').value=String(stock);
  invalidate();$('results').append(el('p',`Copied saved quantity from ${source}. Verify actual stock and units, then select Calculate. For supply endurance, enter daily use in the same unit.`,'muted small'));
}});
open(window.OpenRFWorkspaceTabs?.restore('field-toolkit',keys,'radio')||'radio');
})();

/* Phase 6A–C: explicit local terrain sampling and modeled clearance. */
(()=>{'use strict';
const $=id=>document.getElementById('radio-terrain-'+id), form=$('form');
if(!form)return;
let revision=0, snapshot=null;
const review=$('review'), measurement=$('measurement');
const node=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n;};
function clear(message){revision++;snapshot=null;$('results').replaceChildren();$('status').textContent=message;
  if(review){review.hidden=true;measurement.reset();$('comparison').textContent='';$('export-status').textContent='';}
}
function showReview(body,result){
  if(!review)return;
  snapshot={format:'openrf-propagation-report',format_version:1,model_revision:'0.3.35',
    generated_at_utc:new Date().toISOString(),classification:'MODELED — not measured RF',request:body,result};
  review.hidden=false;measurement.hidden=!result.link_budget||result.kind==='modeled_coverage_samples';
}
function comparison(){
  if(!snapshot||measurement.hidden)return null;
  const f=key=>measurement.elements.namedItem(key), raw=f('received').value.trim(),
    time=f('observed').value.trim(), receiver=f('receiver').value.trim(),
    uncertainty=f('uncertainty').value.trim();
  const started=raw||time||receiver||uncertainty||f('matched').checked;
  if(!started)return null;
  const power=Number(raw), error=uncertainty===''?null:Number(uncertainty);
  if(!raw||!Number.isFinite(power)||power< -200||power>100||!receiver||receiver.length>160||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(time)||!Number.isFinite(Date.parse(time))||
      new Date(time).toISOString().replace('.000Z','Z')!==time||Date.parse(time)>Date.now()||
      (error!==null&&(!Number.isFinite(error)||error<0||error>100))||!f('matched').checked)
    throw Error('Enter reported received power, a valid past UTC timestamp, receiver/method, optional uncertainty and confirm matching link conditions.');
  const b=snapshot.result.link_budget;
  const residual=predicted=>Number.isFinite(predicted)?power-predicted:null;
  return {classification:'operator_reported_unverified',observed_at_utc:time,receiver_method:receiver,
    reported_received_dbm:power,reported_uncertainty_db:error,matching_conditions_attested:true,
    reference_residual_db:b.reference_status==='modeled_reference'?residual(b.reference_received_dbm):null,
    single_edge_residual_db:b.edge_status==='modeled_samples'?residual(b.single_edge_received_dbm):null};
}
function comparisonText(c){
  if(!c)return 'No measurement entered.';
  const fmt=v=>v===null?'Unavailable':`${v>=0?'+':''}${v.toFixed(2)} dB`;
  return `Operator-reported, unverified · observed minus modeled: free-space ${fmt(c.reference_residual_db)} · single-edge ${fmt(c.single_edge_residual_db)}. Not model calibration or connectivity verification.`;
}
if(review){
  measurement.addEventListener('input',()=>{$('comparison').textContent='Measurement changed — compare again.';$('export-status').textContent='';});
  measurement.addEventListener('submit',e=>{e.preventDefault();try{$('comparison').textContent=comparisonText(comparison());}catch(err){$('comparison').textContent=err.message;}});
  $('export').addEventListener('click',()=>{
    if(!snapshot)return;
    try{
      const c=comparison();
      if(!confirm('Export this private report? It contains exact link coordinates, model assumptions and any operator-reported measurement. Keep it out of Git and share only intentionally.'))return;
      const report={...snapshot,measurement:c};
      const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json;charset=utf-8'}));
      const a=document.createElement('a');a.href=url;a.download='openrf-propagation-report.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
      $('export-status').textContent='Private JSON download requested.';
    }catch(err){$('export-status').textContent=err.message||'Export unavailable.';}
  });
}
function drawCoverage(r){
  const result=$('results');result.replaceChildren();
  const labels={at_or_above_sensitivity:'At or above assumed sensitivity',below_sensitivity:'Below assumed sensitivity',unknown:'Unknown / outside model'};
  const colors={at_or_above_sensitivity:'#149e91',below_sensitivity:'#dc2626',unknown:'#64748b'};
  result.append(node('h3','Modeled coverage samples — not measured RF'),node('p',`${(r.radius_m/1000).toFixed(2)} km radius · ${r.points.length} independent receiver locations · ${r.source}.`));
  for(const [key,label] of Object.entries(labels))result.append(node('p',`${label}: ${r.counts[key]} points`));
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
  const add=(tag,a,text,parent=svg)=>{const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(a))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;parent.append(e);return e;};
  for(const [k,v] of Object.entries({viewBox:'0 0 360 360',width:'100%',role:'img','aria-label':'North-up radial diagram of discrete modeled receiver points, no continuous coverage'}))svg.setAttribute(k,v);
  for(let i=1;i<=r.rings;i++)add('circle',{cx:180,cy:180,r:140*i/r.rings,fill:'none',stroke:'currentColor',opacity:.25,'stroke-dasharray':'3 5'});
  for(const [label,x,y] of [['N',180,22],['E',338,184],['S',180,346],['W',22,184]])add('text',{x,y,fill:'currentColor','text-anchor':'middle','font-size':12},label);
  add('circle',{cx:180,cy:180,r:5,fill:'currentColor'});
  for(const p of r.points){const a=p.bearing_deg*Math.PI/180,rad=140*p.ring/r.rings,x=180+rad*Math.sin(a),y=180-rad*Math.cos(a),color=colors[p.status]||colors.unknown;
    const marker=p.status==='unknown'?add('rect',{x:x-4,y:y-4,width:8,height:8,fill:'none',stroke:color,'stroke-width':2}):p.status==='below_sensitivity'?add('path',{d:`M${x-4} ${y-4}L${x+4} ${y+4}M${x+4} ${y-4}L${x-4} ${y+4}`,stroke:color,'stroke-width':2}):add('circle',{cx:x,cy:y,r:4,fill:color});
    add('title',{},`${p.bearing_deg}° · ${(p.distance_m/1000).toFixed(2)} km · ${labels[p.status]} · ${Number.isFinite(p.margin_db)?p.margin_db.toFixed(2)+' dB':'unknown margin'}`,marker);
  }
  result.append(svg,node('p','Teal circles: at/above assumed sensitivity · red crosses: below · gray squares: unknown. Center: transmitter. Dashed circles mark distance only, not coverage boundaries.'));
  const details=node('details');details.append(node('summary','Receiver coordinates and modeled margins'));
  for(const p of r.points)details.append(node('p',`${p.bearing_deg}° · ${(p.distance_m/1000).toFixed(2)} km · ${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)} · ${labels[p.status]} · ${Number.isFinite(p.margin_db)?p.margin_db.toFixed(2)+' dB':'unknown margin'} · ${p.available_points}/${p.sample_count} terrain samples · ${p.edge_status}`));
  result.append(details,node('p','Independent single-edge estimates using entered assumptions. No interpolation, area percentage, basemap, actual measurements or connectivity guarantee. Buildings, vegetation, multiple obstacles and interference are not modeled.'));
}
function draw(r){
  const result=$('results');result.replaceChildren();
  result.append(node('p',`${(r.distance_m/1000).toFixed(3)} km · sample spacing ${r.spacing_m.toFixed(1)} m · ${r.available_points}/${r.sample_count} valid terrain samples.`));
  result.append(node('p',r.source+' — modeled ground elevation, not RF measurement.'));
  const los=r.line_of_sight;
  if(los){
    const verdict={clear_samples:'Clear at sampled interior points only',obstructed_samples:'Obstruction at sampled interior points',unknown:'Unknown — insufficient terrain'}[los.status]||'Unknown';
    result.append(node('p',`${verdict} · ${los.available_interior_samples}/${los.interior_sample_count} interior terrain samples · effective Earth radius k=${los.effective_earth_radius_factor.toFixed(3)}.`));
    if(los.minimum_interior_clearance){const m=los.minimum_interior_clearance;result.append(node('p',`Minimum known interior clearance: ${m.clearance_m.toFixed(3)} m at ${(m.distance_m/1000).toFixed(3)} km · ${los.obstructed_interior_samples} touching or blocked samples.`));}
    result.append(node('p','Approximate curvature model; assumed refraction is not measured. Missing samples, buildings, vegetation and variable refraction are not resolved. No connectivity guarantee.'));
  }
  const fresnel=r.fresnel;
  if(fresnel){
    const verdict={meets_target_samples:'60% clearance target met at sampled interior points only',below_target_samples:'Below 60% clearance target at sampled interior points',unknown:'Fresnel clearance unknown — insufficient terrain'}[fresnel.status]||'Unknown';
    result.append(node('p',`${verdict} · ${fresnel.frequency_mhz} MHz · midpoint first-zone radius ${fresnel.midpoint_radius_m.toFixed(2)} m · ${fresnel.available_interior_samples}/${fresnel.interior_sample_count} evaluated interior samples.`));
    if(fresnel.minimum_interior_margin){const m=fresnel.minimum_interior_margin;result.append(node('p',`Minimum known margin to 60% boundary: ${m.margin_m.toFixed(2)} m at ${(m.distance_m/1000).toFixed(3)} km · ${fresnel.below_target_interior_samples} samples below target.`));}
    result.append(node('p','First-zone approximation; 60% is a planning target, not a link guarantee. Fresnel clearance is not itself a loss calculation.'));
  }
  const budget=r.link_budget;
  if(budget){
    const fmt=n=>Number.isFinite(n)?n.toFixed(2):'Unknown';
    result.append(node('h3','Modeled link budget — not measured RF'));
    result.append(node('p',`EIRP ${fmt(budget.eirp_dbm)} dBm · free-space reference loss ${fmt(budget.free_space_path_loss_db)} dB · received ${fmt(budget.reference_received_dbm)} dBm · margin ${fmt(budget.reference_margin_db)} dB (includes entered additional losses).`));
    if(budget.reference_status==='outside_approximation')result.append(node('p','Free-space reference outside short-distance screening limit; numerical illustration only.'));
    if(budget.edge_status==='modeled_samples')result.append(node('p',`Illustrative dominant single-edge scenario: ${fmt(budget.single_edge_loss_db)} dB extra diffraction loss · path loss ${fmt(budget.single_edge_path_loss_db)} dB · received ${fmt(budget.single_edge_received_dbm)} dBm · margin ${fmt(budget.single_edge_margin_db)} dB · dominant sample at ${(budget.dominant_sample.distance_m/1000).toFixed(3)} km.`));
    else result.append(node('p',budget.edge_status==='unknown_terrain'?'Single-edge scenario unknown — incomplete terrain.':'Single-edge scenario unavailable — outside approximation screening limits.'));
    result.append(node('p','Sensitivity and losses are entered assumptions. No multi-edge, clutter, interference, fading, antenna pattern or actual radio measurement. Positive margin does not guarantee communication or lawful transmit power.'));
  }
  if(!r.available_points)return;
  const plot=r.samples.map(p=>({...p,elevation_m:los?p.adjusted_elevation_m:p.elevation_m}));
  const heights=plot.flatMap(p=>[p.elevation_m,p.ray_elevation_m,p.fresnel_target_lower_m]).filter(Number.isFinite);
  const low=Math.min(...heights), high=Math.max(...heights), pad=Math.max(1,(high-low)*0.05);
  const ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg');
  const attr=(e,a)=>{for(const [k,v] of Object.entries(a))e.setAttribute(k,String(v));return e;};
  attr(svg,{viewBox:'0 0 600 200',width:'100%',role:'img','aria-label':los?'Curvature-adjusted terrain and modeled antenna ray; missing terrain samples are gaps':'Modeled terrain profile; missing samples are gaps'});
  const x=p=>50+530*p.distance_m/r.distance_m, y=p=>165-140*(p.elevation_m-low+pad)/(high-low+2*pad);
  const add=(tag,a,text)=>{const e=attr(document.createElementNS(ns,tag),a);if(text!==undefined)e.textContent=text;svg.append(e);};
  add('path',{d:'M50 15V165H580',stroke:'currentColor',fill:'none',opacity:0.5});
  add('text',{x:48,y:y({elevation_m:high})+4,fill:'currentColor','font-size':10,'text-anchor':'end'},`${high}`);
  if(high!==low)add('text',{x:48,y:y({elevation_m:low})+4,fill:'currentColor','font-size':10,'text-anchor':'end'},`${low}`);
  add('text',{x:2,y:12,fill:'currentColor','font-size':10},'m');
  add('text',{x:50,y:187,fill:'currentColor','font-size':12},'0 km');
  add('text',{x:580,y:187,fill:'currentColor','font-size':12,'text-anchor':'end'},`${(r.distance_m/1000).toFixed(3)} km`);
  let d='',previous=false;
  for(const p of plot){if(!Number.isFinite(p.elevation_m)){previous=false;continue;}d+=`${previous?'L':'M'}${x(p).toFixed(2)} ${y(p).toFixed(2)} `;previous=true;add('circle',{cx:x(p),cy:y(p),r:1.7,fill:'#149e91'});}
  add('path',{d,stroke:'#149e91','stroke-width':2,fill:'none'});
  if(los&&Number.isFinite(los.start_antenna_elevation_m)&&Number.isFinite(los.end_antenna_elevation_m)){
    add('path',{d:`M50 ${y({elevation_m:los.start_antenna_elevation_m})} L580 ${y({elevation_m:los.end_antenna_elevation_m})}`,stroke:'#d97706','stroke-width':2,'stroke-dasharray':'6 4',fill:'none'});
    if(fresnel){
      let boundary='',previous=false;
      for(const p of plot){if(!Number.isFinite(p.fresnel_target_lower_m)){previous=false;continue;}boundary+=`${previous?'L':'M'}${x(p).toFixed(2)} ${y({elevation_m:p.fresnel_target_lower_m}).toFixed(2)} `;previous=true;}
      add('path',{d:boundary,stroke:'#8b5cf6','stroke-width':2,'stroke-dasharray':'3 3',fill:'none'});
      for(const p of plot)if(Number.isFinite(p.fresnel_margin_m)&&p.fresnel_margin_m<0&&p.distance_m>0&&p.distance_m<r.distance_m)add('circle',{cx:x(p),cy:y(p),r:4,stroke:'#8b5cf6',fill:'none'});
    }
    for(const p of plot)if(Number.isFinite(p.clearance_m)&&p.clearance_m<=0&&p.distance_m>0&&p.distance_m<r.distance_m)add('circle',{cx:x(p),cy:y(p),r:3,fill:'#dc2626'});
  }
  result.append(svg);
  if(los)result.append(node('p','Teal: curvature-adjusted terrain · dashed amber: modeled antenna ray (when endpoints known) · red: sampled interior obstruction.'));

  if(fresnel)result.append(node('p','Dashed purple: lower 60% first-zone boundary · purple rings: sampled terrain below clearance target.'));
  const ends=[r.samples[0],r.samples[r.samples.length-1]].map(p=>p.elevation_m===null?'Unavailable':`${p.elevation_m} m`);
  result.append(node('p',`Start ground: ${ends[0]} · End ground: ${ends[1]} · Sampled ground range: ${r.min_elevation_m}–${r.max_elevation_m} m.`));
}
form.addEventListener('input',()=>clear('Inputs changed — build a new profile.'));
const budgetFields={tx_power_dbm:'txPower',tx_gain_dbi:'txGain',rx_gain_dbi:'rxGain',tx_loss_db:'txLoss',rx_loss_db:'rxLoss',extra_loss_db:'extraLoss',sensitivity_dbm:'sensitivity'};
function toggleInputs(model){for(const name of ['startHeight','endHeight'])form.elements.namedItem(name).disabled=model==='terrain';form.elements.namedItem('frequency').disabled=!/^(fresnel|budget|coverage)_/.test(model);for(const name of Object.values(budgetFields))form.elements.namedItem(name).disabled=!/^(budget|coverage)_/.test(model);const fields=$('budget-fields');if(fields)fields.hidden=!/^(budget|coverage)_/.test(model);}
form.addEventListener('change',()=>toggleInputs(form.elements.namedItem('model').value));
form.addEventListener('reset',()=>{toggleInputs('terrain');clear('No profile requested.');});
form.addEventListener('submit',async e=>{
  e.preventDefault();clear('Reading local HGT terrain…');const mine=revision;
  try{
    const read=name=>{const f=form.elements.namedItem(name);if(!f.value.trim()||!f.checkValidity())throw Error('Enter valid coordinates, sample count, antenna heights, frequency and link budget inputs.');return Number(f.value);};
    const body={start:[read('startLon'),read('startLat')],end:[read('endLon'),read('endLat')],sample_count:read('count')};
    const model=form.elements.namedItem('model').value;
    if(model!=='terrain')body.line_of_sight={start_height_m:read('startHeight'),end_height_m:read('endHeight'),earth_model:model.replace(/^(fresnel|budget|coverage)_/,'')};
    if(/^(fresnel|budget|coverage)_/.test(model))body.line_of_sight.fresnel={frequency_mhz:read('frequency')};
    if(/^(budget|coverage)_/.test(model))body.line_of_sight.link_budget=Object.fromEntries(Object.entries(budgetFields).map(([key,name])=>[key,read(name)]));
    if(model.startsWith('coverage_'))body.coverage=true;
    const r=await window.OpenRFCore.requestJSON('/api/field-toolkit/radio-terrain-profile',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(mine!==revision)return;
    if(r.kind==='modeled_coverage_samples'){drawCoverage(r);showReview(body,r);$('status').textContent='Modeled receiver samples — not measured coverage.';return;}
    draw(r);showReview(body,r);$('status').textContent=r.status==='complete_samples'?'All requested sample points available — not a connectivity guarantee.':r.status==='partial'?'Partial terrain samples — gaps are unknown.':'No valid terrain samples. Import HGT tiles covering the path.';
  }catch(err){if(mine===revision){$('results').replaceChildren();$('status').textContent=err.message||'Local terrain unavailable.';}}
});
})();

/* Phase 16B: offline conversion controller, separate from the expression parser. */
(()=>{'use strict';
const C=window.OpenRFFieldCalculations,$=id=>document.getElementById('field-conversion-'+id),form=$('form');
if(!form||!C)return;
const category=$('category'),from=$('from'),to=$('to'),amount=$('value'),result=$('result'),note=$('note');
const options=(select,items)=>{select.replaceChildren(...items.map(({id,label})=>{const opt=document.createElement('option');opt.value=id;opt.textContent=label;return opt;}));};
const notes={volume:'US customary liquid, Imperial and metric volumes are distinct. Cup means US customary cup, not a metric or nutrition-label cup.',temperature:'Absolute temperatures only; negative Kelvin or values below absolute zero are rejected. Not temperature differences.',charge:'Amp-hours measure charge, not energy. Use voltage and the existing battery planner to estimate watt-hours.',pressure:'Mercury units use conventional reference factors. Gauge versus absolute pressure is unchanged.',mass:'Mass units, not force. Ounce and pound are avoirdupois.',power:'Horsepower means mechanical horsepower.',energy:'Calorie means thermochemical calorie; BTU means International Table BTU.',angle:'No wrapping or magnetic declination correction; angle conversion only.',time:'A day is 24 hours; no calendar, time zone or daylight-saving conversion.'};
const calculate=()=>{try{if(!amount.value.trim()||!amount.checkValidity())throw Error('Enter a valid amount.');const value=C.convert(Number(amount.value),category.value,from.value,to.value);const label=to.options[to.selectedIndex].textContent;result.textContent='Result: '+value.toPrecision(12).replace(/(\.\d*?[1-9])0+(?=e|$)|\.0+(?=e|$)/g,'$1')+' — '+label;}catch(e){result.textContent='Error: '+e.message;}};
const update=()=>{const units=C.conversionUnits(category.value);options(from,units);options(to,units);from.value=units[0].id;to.value=units[1].id;note.textContent=Object.hasOwn(notes,category.value)?notes[category.value]:'';calculate();};
options(category,C.conversionCategories());category.value='length';update();
category.addEventListener('change',update);for(const el of [from,to])el.addEventListener('change',calculate);amount.addEventListener('input',calculate);
form.addEventListener('submit',e=>{e.preventDefault();calculate();});
$('swap').addEventListener('click',()=>{const old=from.value;from.value=to.value;to.value=old;calculate();});
$('clear').addEventListener('click',()=>{amount.value='';result.textContent='Enter an amount.';amount.focus();});
})();

/* Phase 16A: private, session-only standard/scientific calculator. */
(()=>{'use strict';
const C=window.OpenRFFieldCalculations, $=id=>document.getElementById('field-calculator-'+id);
const form=$('form');if(!C||!form||!$('expression'))return;
const input=$('expression'), result=$('result'), angle=$('angle');
let answer=null, cursorStart=0,cursorEnd=0;
const rememberCursor=()=>{cursorStart=input.selectionStart??input.value.length;cursorEnd=input.selectionEnd??cursorStart;};
const changed=()=>{result.textContent='Expression changed — select = to calculate.';};
function key(value){
  if(value==='clear'){input.value='';answer=null;cursorStart=cursorEnd=0;result.textContent='Enter an expression.';return;}
  let start=Math.min(cursorStart,input.value.length),end=Math.min(cursorEnd,input.value.length);
  if(value==='delete'){if(start===end)start=Math.max(0,start-1);value='';}
  if(input.value.length-(end-start)+value.length>256){result.textContent='Expression limit: 256 characters.';return;}
  input.setRangeText(value,start,end,'end');cursorStart=cursorEnd=start+value.length;changed();
}
// Delegation avoids per-button state and keeps native keyboard/submit behavior.
form.addEventListener('click',event=>{const button=event.target.closest('[data-calculator-key]');if(button&&form.contains(button))key(button.dataset.calculatorKey);});
input.addEventListener('input',()=>{rememberCursor();changed();});
for(const event of ['click','keyup','select','focus'])input.addEventListener(event,()=>{if(document.activeElement===input)rememberCursor();});
angle.addEventListener('change',changed);
form.addEventListener('submit',event=>{
  event.preventDefault();
  try{const value=C.calculator(input.value,angle.value,answer),fraction=C.calculatorFraction(value);
    answer=value;const shown=String(Number(value.toPrecision(15)));
    result.textContent='Result: '+shown+(fraction&&fraction.includes('/')?' · Approximate fraction: '+fraction:'');
  }catch(error){result.textContent='Error: '+error.message;}
});
})();
