const assert=require('node:assert/strict');
const {message}=require('../openrf/static/field-trip-planner.js');
const p={name:'Trip',destination:'Camp',expected_return:'2026-12-13T20:00:00+00:00',state:'armed',last_checkin:null,last_location:null};
assert.match(message(p),/Planned trip/);assert.match(message(p),/None/);assert.match(message({...p,checkin_overdue:true}),/Check-in overdue/);assert.match(message({...p,return_overdue:true}),/Expected return overdue/);assert.match(message({...p,state:'completed'}),/Return confirmed by operator/);assert.match(message({...p,state:'cancelled'}),/Monitoring cancelled by operator/);assert.match(message({...p,last_checkin:'test',last_location:'Manual camp'}),/Last operator-reported location: Manual camp/);assert.match(message(p),/verify before sending/);
console.log('Trip message drafts passed');
