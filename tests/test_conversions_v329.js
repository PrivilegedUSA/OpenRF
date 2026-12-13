'use strict';
const assert=require('node:assert/strict'),C=require('../openrf/static/field-calculations.js');
const near=(category,from,to,value,want)=>{const got=C.convert(value,category,from,to);assert.ok(Math.abs(got-want)<=1e-11*Math.max(1,Math.abs(want)),`${category} ${from} ${to}: ${got} != ${want}`);};
for(const a of [
 ['length','mi','km',1,1.609344],['length','nmi','m',1,1852],['length','ft','in',1,12],
 ['temperature','F','C',32,0],['temperature','C','F',100,212],['temperature','C','F',-40,-40],['temperature','K','C',273.15,0],['temperature','F','K',-459.67,0],['temperature','K','F',0,-459.67],['temperature','C','K',-273.15,0],
 ['mass','lb','kg',1,.45359237],['mass','lb','oz',1,16],['mass','tonUS','lb',1,2000],
 ['volume','galUS','L',1,3.785411784],['volume','galImp','L',1,4.54609],['volume','cupUS','flozUS',1,8],['volume','tbspUS','tspUS',1,3],['volume','galImp','ptImp',1,8],['volume','m3','L',1,1000],
 ['speed','mph','kph',60,96.56064],['speed','kn','kph',1,1.852],['pressure','atm','Pa',1,101325],['pressure','psi','kPa',1,6.894757293168361],['pressure','mbar','hPa',1,1],['pressure','inHg','mmHg',1,25.4],
 ['energy','kWh','J',1,3600000],['energy','kcal','J',1,4184],['energy','BTU','J',1,1055.05585262],['power','hp','W',1,745.6998715822702],['voltage','kV','V',1,1000],['current','mA','A',1000,1],['resistance','Mohm','kohm',1,1000],['charge','Ah','C',1,3600],['area','acre','m2',1,4046.8564224],['angle','turn','deg',1,360],['angle','arcsec','deg',3600,1],['time','day','h',1,24],['frequency','GHz','MHz',1,1000],['length','m','cm',-1,-100]
])near(...a);
let pairs=0,units=0;
const categories=C.conversionCategories();assert.equal(categories.length,16);
for(const {id} of categories){const list=C.conversionUnits(id);units+=list.length;for(const a of list)for(const b of list){const v=123.456;near(id,b.id,a.id,C.convert(v,id,a.id,b.id),v);pairs++;}}
for(const args of [[NaN,'length','m','ft'],[Infinity,'length','m','ft'],['1','length','m','ft'],[1,'constructor','m','ft'],[1,'length','constructor','ft'],[1,'length','m','kg'],[-273.15001,'temperature','C','K'],[-459.67001,'temperature','F','C'],[-.001,'temperature','K','C'],[Number.MAX_VALUE,'length','km','mm'],[Number.MIN_VALUE,'length','mm','km']])assert.throws(()=>C.convert(...args));
assert.equal(C.convert(Number.MAX_VALUE,'length','m','m'),Number.MAX_VALUE);assert.equal(C.convert(0,'length','km','mm'),0);
console.log(`PASS 16 categories, ${units} units, ${pairs} ordered pair round trips, reference factors and invalid inputs`);
