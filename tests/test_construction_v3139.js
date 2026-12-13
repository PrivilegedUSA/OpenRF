'use strict';
const assert=require('node:assert/strict');
const C=require('../openrf/static/field-calculations.js');
let checks=0;
const run=(id,values)=>Object.fromEntries(C.construction(id,{unit:'ft',waste:0,openings:0,...values}).map(([k,v,u])=>[k+' '+u,v]));
const near=(r,k,v)=>{assert.ok(Math.abs(r[k]-v)<=Math.max(1e-9,Math.abs(v)*1e-12),`${k}: ${r[k]} != ${v}`);checks++;};
const eq=(r,k,v)=>{assert.equal(r[k],v);checks++;};
const fail=(id,v)=>{assert.throws(()=>run(id,v));checks++;};
let r=run('room',{length:12,width:10,height:8,openings:20});near(r,'Floor / ceiling area ft²',120);near(r,'Perimeter ft',44);near(r,'Gross wall area ft²',352);near(r,'Net wall area ft²',332);near(r,'Room volume ft³',960);near(r,'Floor diagonal ft',Math.sqrt(244));
r=run('triangle',{run:4,rise:3});near(r,'Hypotenuse / diagonal ft',5);near(r,'Triangle area ft²',6);near(r,'Grade %',75);near(r,'Rise per 12 run :12',9);near(r,'Slope angle °',36.869897645844);near(run('triangle',{run:4,rise:0}),'Slope angle °',0);
r=run('square',{length:4,width:3,diagonal1:5,diagonal2:5.1});near(r,'Theoretical rectangle diagonal ft',5);near(r,'Measured diagonal difference ft',.1);near(r,'Second diagonal difference from ideal ft',.1);
r=run('roof',{length:24,width:16,pitch:6,coverage:33.3,waste:10});near(r,'Roof slope angle °',26.565051177);near(r,'Roof grade %',50);near(r,'Symmetric gable rise ft',4);near(r,'Net coverage ft²',384*Math.sqrt(1.25));eq(r,'Roofing purchase units ','15');
r=run('concrete',{length:12,width:10,depth:1/3,sections:1,yield:.6,waste:10});near(r,'Net volume ft³',40);near(r,'Volume with waste yd³',44/27);near(r,'Volume with waste m³',44*.028316846592);eq(r,'Bags (round up) ','74');
r=run('concrete',{unit:'m',length:3,width:4,depth:.1,sections:2,yield:.02,waste:5});near(r,'Net volume m³',2.4);near(r,'Volume with waste yd³',2.52/.764554857984);eq(r,'Bags (round up) ','127'); // conservative binary rounding at boundary; no tolerance-based undercount
r=run('fill',{length:9,width:6,depth:.5,waste:0});near(r,'Volume with waste yd³',1);
r=run('lumber',{length:8,width:.5,depth:1/6,quantity:10,waste:11});near(r,'Board feet (entered dimensions) bd ft',80);eq(r,'Boards including waste ','12');near(r,'Board feet including rounded board count bd ft',96);
r=run('lumber',{unit:'m',length:2.4384,width:.1524,depth:.0508,quantity:10});near(r,'Board feet (entered dimensions) bd ft',80);
r=run('studs',{length:12,spacing:16/12,waste:10});eq(r,'Basic stud positions, both ends included ','10');eq(r,'Studs with waste ','11');eq(run('studs',{length:12.1,spacing:16/12}),'Basic stud positions, both ends included ','11');
r=run('sheets',{length:12,width:10,openings:24,coverage:32});eq(r,'Sheets (area-only estimate) ','3');
r=run('tile',{length:12,width:10,coverage:15,waste:10});eq(r,'Tiles / packages (area-only estimate) ','9');
r=run('masonry',{length:12,height:8,openings:6,coverage:.75,waste:10});eq(r,'Blocks / bricks (area-only estimate) ','132');
r=run('paint',{length:12,height:8,openings:6,coats:2,coverage:100,waste:10});near(r,'Estimated paint amount containers',1.98);eq(r,'Whole containers ','2');
r=run('deck',{length:10,width:4,boardWidth:.5,gap:0,boardLength:6,waste:10});eq(r,'Board rows ','8');eq(r,'Stock lengths per row (no offcut reuse) ','2');eq(r,'Stock boards including waste ','18');
eq(run('deck',{length:8,width:4,boardWidth:.5,gap:.05,boardLength:8}),'Board rows ','8');
for(const values of [{length:0},{length:-1},{length:Infinity},{length:NaN},{length:'12'},{length:1000001},{openings:96},{openings:-1},{unit:'in'}])fail('room',{length:4,width:4,height:6,...values}); // gross wall area = 96
for(const values of [{yield:0},{sections:1.5},{waste:-1},{waste:101},{depth:0},{yield:1e-6,length:1e6,width:1e6,depth:1e6}])fail('concrete',{length:1,width:1,depth:1,sections:1,yield:1,...values});
fail('roof',{length:10,width:10,pitch:49,coverage:10});fail('paint',{length:10,height:10,coats:1.5,coverage:10});fail('deck',{length:10,width:10,boardWidth:1,gap:-1,boardLength:10});fail('unknown',{});
console.log(`PASS ${checks} construction calculator assertions`);
