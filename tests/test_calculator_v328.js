'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const C=require('../openrf/static/field-calculations.js');
const eq=(expr,want,angle='deg',ans=null)=>assert.equal(C.calculator(expr,angle,ans),want,expr);
const near=(expr,want,angle='deg')=>assert.ok(Math.abs(C.calculator(expr,angle)-want)<1e-12,expr);
for(const [expr,want] of [['2+3*4',14],['(2+3)*4',20],['2^3^2',512],['-2^2',-4],['(-2)^2',4],['2^-3',.125],['1/2+1/4',.75],['1/2 / (3/4)',2/3],['200*10%',20],['200+10%',200.1],['200*(1+10%)',220.00000000000003],['1e-3+2e-3',.003],['.5+1.',1.5],['3×4−8÷2',8],['abs(-4)',4],['sqrt(81)',9],['log(1000)',3],['ln(e)',1],['exp(0)',1],['π',Math.PI],['2--3',5]])eq(expr,want);
near('sin(30)',.5);near('cos(60)',.5);near('tan(45)',1);near('asin(0.5)',30);near('acos(0.5)',60);near('atan(1)',45);near('sin(pi/2)',1,'rad');near('atan(1)',Math.PI/4,'rad');eq('ans*2',6,'deg',3);
for(const expr of ['', '1/0','0/0','0^0','sqrt(-1)','ln(0)','asin(2)','tan(90)','1e309','1e308*10','2(3)','2pi','3+','1..2','2**3','alert(1)','constructor(1)','window.location','1;2','2,3','[1]','0x10','ans','('.repeat(129)+')'.repeat(129),'1'.repeat(257)])assert.throws(()=>C.calculator(expr),undefined,expr);
assert.throws(()=>C.calculator('tan(pi/2)','rad'));assert.throws(()=>C.calculator('1','invalid'));assert.throws(()=>C.calculator(null));
for(const [n,f] of [[.75,'3/4'],[-.5,'-1/2'],[1/3,'1/3'],[2,'2'],[0,'0'],[Math.PI,null],[1e-20,null],[1e100,null],[Infinity,null]])assert.equal(C.calculatorFraction(n),f);
// Exercise actual calculator controller; no fetch, persistence or DOM HTML injection.
const src=fs.readFileSync('openrf/static/field-toolkit.js','utf8').split('/* Phase 16A:')[1].split('*/')[1];
function element(){return {value:'',textContent:'',selectionStart:0,selectionEnd:0,events:{},addEventListener(k,fn){this.events[k]=fn;},setRangeText(v,a,b){this.value=this.value.slice(0,a)+v+this.value.slice(b);this.selectionStart=this.selectionEnd=a+v.length;},contains(){return true;}};}
const els=Object.fromEntries(['form','expression','result','angle'].map(k=>['field-calculator-'+k,element()]));
const $=k=>els['field-calculator-'+k],input=$('expression'),result=$('result');$('angle').value='deg';
vm.runInNewContext(src,{window:{OpenRFFieldCalculations:C},document:{getElementById:id=>els[id]}});
function key(v){$('form').events.click({target:{closest:()=>({dataset:{calculatorKey:v}})}});}
function calculate(){$('form').events.submit({preventDefault(){}});}
for(const k of ['1','/','2','+','1','/','4'])key(k);calculate();assert.equal(result.textContent,'Result: 0.75 · Approximate fraction: 3/4');
input.selectionStart=0;input.selectionEnd=input.value.length;input.events.input();key('ans');key('*');key('2');calculate();assert.match(result.textContent,/Result: 1.5/);
input.selectionStart=0;input.selectionEnd=input.value.length;input.events.input();key('1');key('/');key('0');calculate();assert.match(result.textContent,/Error: Cannot divide by zero/);key('delete');assert.equal(input.value,'1/');assert.match(result.textContent,/changed/);
key('clear');assert.equal(input.value,'');key('ans');calculate();assert.match(result.textContent,/Calculate a result/);
key('clear');key('sin(');key('3');key('0');key(')');calculate();assert.match(result.textContent,/Result: 0.5/);$('angle').value='rad';$('angle').events.change();assert.match(result.textContent,/changed/);calculate();assert.doesNotMatch(result.textContent,/Result: 0.5/);
console.log('PASS Phase 16A parser, numeric limits, fractions, percentages, angle modes and keypad controller');
