'use strict';
const assert=require('node:assert/strict');
const {acceptSample,TTL}=require('../openrf/static/drone-remote-id.js');
const now=Date.now(), row={latitude:12.3,longitude:-23.4,geodetic_altitude_m:200,barometric_altitude_m:null,ground_track_deg:220,ground_speed_mps:12,seconds_into_hour:123.4,serial:'discard'};
const base={schema:1,source:'BLUEZ_REMOTE_ID_SAMPLE',freshness:'UNVERIFIED_CACHED_PROPERTIES_POSSIBLE',retrieved_at_utc:new Date(now).toISOString(),aircraft_location_reports:[row]};
const sample=acceptSample(base,now);assert.equal(sample.expires,now+TTL);assert.equal(sample.rows.length,1);assert(!('serial' in sample.rows[0]));
for(const bad of [{...base,source:'fake'},{...base,retrieved_at_utc:new Date(now-TTL).toISOString()},{...base,retrieved_at_utc:new Date(now+6000).toISOString()},{...base,aircraft_location_reports:Array(33).fill(row)},{...base,aircraft_location_reports:[{...row,latitude:91}]},{...base,aircraft_location_reports:[{...row,latitude:0,longitude:0}]},{...base,aircraft_location_reports:[{...row,ground_track_deg:361}]},{...base,aircraft_location_reports:[{...row,ground_speed_mps:'12'}]}])assert.throws(()=>acceptSample(bad,now));
assert.equal(acceptSample({...base,aircraft_location_reports:[]},now).rows.length,0);
console.log('Remote ID sample validation passed');
