'use strict';
const assert=require('node:assert/strict');
const C=require('../openrf/static/field-calculations.js');
const base={basis:'kg',soil:2,sand:3,fiber:.1,water:1,waste:10};
let checks=0;
const run=(tool,v={})=>Object.fromEntries(C.naturalBuilding(tool,{...base,...v}).map(([k,x,u])=>[k+' '+u,x]));
const near=(r,k,x)=>{assert.ok(Math.abs(r[k]-x)<=Math.max(1e-9,Math.abs(x)*1e-12),`${k}: ${r[k]} != ${x}`);checks++;};
const fail=(tool,v)=>{assert.throws(()=>run(tool,v));checks++;};
let r=run('ratio',{total:51});near(r,'Clay-bearing soil / clay kg',20);near(r,'Added sand / aggregate kg',30);near(r,'Dry fiber kg',1);near(r,'Added water (total) kg',10);near(r,'Water relative to dry ingredient amount %',100/5.1);
r=run('ratio',{basis:'L',total:12,soil:2,sand:1,fiber:0,water:0});near(r,'Clay-bearing soil / clay L',8);near(r,'Added sand / aggregate L',4);near(r,'Dry fiber L',0);near(r,'Added water (total) L',0);
r=run('ratio',{total:103,soil:100,sand:0,fiber:3,water:31.15});near(r,'Added water (total) kg',31.15);
for(const tool of ['adobe','ceb']){r=run(tool,{blocks:100,yield:12});near(r,'Target finished quantity blocks',100);near(r,'Target with extra allowance blocks',110);
near(r,'Whole trial-size batches ',10);near(r,'Modeled finished yield blocks',120);near(r,'Clay-bearing soil / clay kg',20);near(r,'Added water (total) kg',10);}
for(const tool of ['cob','plaster']){r=run(tool,{unit:'m',length:4,height:2,openings:2,depth:.1,yield:.1,waste:0});near(r,'Net surface area m²',6);near(r,'Target finished quantity m³',.6);near(r,'Whole trial-size batches ',7);near(r,'Modeled finished yield m³',.7);near(r,'Clay-bearing soil / clay kg',14);}
r=run('plaster',{basis:'US gal',unit:'ft',length:10,height:8,openings:0,depth:.125,yield:2,waste:0});near(r,'Target finished quantity ft³',10);near(r,'Whole trial-size batches ',5);near(r,'Added sand / aggregate US gal',15);
r=run('shrink',{unit:'mm',fresh:100,dry:90,target:180});near(r,'Measured linear shrinkage %',10);near(r,'Modeled fresh dimension for target dry size mm',200);
r=run('shrink',{unit:'in',fresh:4,dry:5,target:10});near(r,'Measured linear shrinkage %',-25);near(r,'Modeled fresh dimension for target dry size in',8);
for(const v of [{soil:0},{soil:'2'},{sand:-1},{fiber:NaN},{water:Infinity},{basis:'g'},{total:0},{total:1e7}])fail('ratio',{total:10,...v});
for(const v of [{blocks:1.5},{yield:0},{yield:1.5},{waste:-1},{waste:101},{blocks:1e6,yield:1}])fail('adobe',{blocks:100,yield:5,...v});
for(const v of [{unit:'mm'},{openings:8},{openings:-1},{depth:0},{yield:0},{yield:1e-6,length:1e6}])fail('cob',{unit:'m',length:4,height:2,depth:.1,openings:0,yield:.1,...v});
for(const v of [{unit:'ft'},{dry:0},{fresh:0},{target:0}])fail('shrink',{unit:'mm',fresh:100,dry:90,target:200,...v});
fail('unknown',{});
console.log(`PASS ${checks} natural-building calculator assertions`);
