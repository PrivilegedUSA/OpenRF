"""H6 real pinned HTTPS RSVP receipts, conflict fencing and local uncertainty."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

from openrf import companion_rsvp as local, rsvp_sync as sync
from openrf.companion_trust import CompanionClient, CompanionError, CompanionHTTPError
from openrf.survival_tls import available
import test_companion_cache_v193 as fixture


@unittest.skipUnless(available(), 'OpenSSL required')
class RSVPSyncTests(unittest.TestCase):
    for name in ('setUp','start','request','invite','pair','joined','action','login','call','people',
                 'setup_people','owner','create','events','attach','prepared'):
        locals()[name] = getattr(fixture.CompanionCacheTests,name)
    api_base = fixture.CompanionCacheTests.api_base
    trail = fixture.CompanionCacheTests.trail

    def intent(self, choice='going', op=None, key=None, event=None):
        return self.client.prepare_rsvp(key or self.a,event or self.eid,choice,op or secrets.token_hex(16))

    def receipt(self, intent, key=None):
        return self.client.submit_rsvp(key or self.a,intent)

    def error(self,status,fn,*args):
        with self.assertRaises(CompanionHTTPError) as raised:
            fn(*args)
        self.assertEqual(raised.exception.status,status)

    def own(self):
        return self.events(self.a)[0]['my_rsvp']

    def ledger_count(self):
        with closing(self.session.store.connect()) as db:
            return db.execute('SELECT count(*) FROM community_rsvp_receipts').fetchone()[0]

    def test_identical_duplicate_and_conflicting_intents(self):
        self.prepared()
        intent = self.intent()
        alternate = self.intent('maybe',intent['operation_id'])
        self.assertIsNone(self.own())
        self.assertEqual(self.ledger_count(),0)
        a = self.receipt(intent)
        self.assertEqual(a,self.receipt(intent))
        self.assertEqual(a,self.client.lookup_rsvp(self.a,intent))
        self.assertEqual(self.own(),'going')
        self.assertEqual(self.ledger_count(),1)
        self.error(409,self.receipt,alternate)
        self.error(409,self.receipt,{**intent,'choice':'declined'})
        self.error(409,self.intent,'going',intent['operation_id'])
        self.assertEqual(self.own(),'going')
        # A different operation can change the RSVP; old receipt remains historical.
        b = self.intent('withdraw')
        second = self.receipt(b)
        self.assertNotEqual(a['revision'],second['revision'])
        self.assertIsNone(self.own())
        self.assertEqual(self.receipt(intent),a)
        self.assertIsNone(self.own())

    def test_concurrent_duplicate_only_one_commit(self):
        self.prepared()
        intent = self.intent()
        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(lambda _i:self.receipt(intent),range(4)))
        self.assertTrue(all(value==receipts[0] for value in receipts))
        self.assertEqual(self.ledger_count(),1)
        self.assertEqual(self.own(),'going')

    def test_current_legacy_change_and_aba_conflict(self):
        self.prepared()
        intent = self.intent()
        self.assertEqual(self.call('event_rsvp',self.a,{'id':self.eid,'choice':'maybe'})[0],200)
        self.assertEqual(self.call('event_rsvp',self.a,{'id':self.eid,'choice':'withdraw'})[0],200)
        self.assertIsNone(self.own())
        self.error(409,self.receipt,intent)
        self.assertEqual(self.ledger_count(),0)
        fresh = self.intent('going')
        self.assertNotEqual(fresh['expected_revision'],intent['expected_revision'])
        self.receipt(fresh)

    def test_auth_isolation_recovery_and_cancel(self):
        self.prepared()
        intent = self.intent()
        self.receipt(intent)
        self.error(409,self.receipt,intent,self.b)
        self.error(404,self.client.lookup_rsvp,self.b,intent)
        cookie = self.login(self.a)
        endpoint='/api/guest/v1/community/rsvp_receipt/'+intent['epoch']+'/'+intent['operation_id']
        self.assertEqual(self.request(endpoint,headers={'Cookie':cookie})[0],401)
        self.assertEqual(self.request(endpoint,headers={'Authorization':'Bearer '+self.a,'Origin':'https://evil.invalid'})[0],403)
        self.action('community_ungrant',self.aid)
        self.error(403,self.client.lookup_rsvp,self.a,intent)
        self.error(403,self.receipt,intent)
        self.action('community_grant',self.aid)
        self.action('pair_suspend',self.aid)
        self.error(401,self.client.lookup_rsvp,self.a,intent)
        self.action('pair_resume',self.aid)
        self.owner('community_event_cancel',self.eid)
        self.error(404,self.client.lookup_rsvp,self.a,intent)
        self.error(404,self.receipt,intent)
        other=self.create(title='Recovery hike')
        committed=self.intent(event=other)
        self.receipt(committed)
        uncommitted=self.intent('maybe',event=other)
        # Credential replacement fences prepared proof, even for same participant.
        code=self.action('pair_recover',self.aid)['invitation']['code']
        new=self.client.pair(code)['key']
        self.error(401,self.receipt,uncommitted)
        self.error(409,self.receipt,uncommitted,new)
        self.error(404,self.client.lookup_rsvp,new,committed)

    def test_transaction_rollback_and_capacity(self):
        self.prepared()
        intent=self.intent()
        with closing(self.session.store.connect()) as db,db:
            db.execute("""CREATE TRIGGER reject_receipt BEFORE INSERT ON community_rsvp_receipts
                          BEGIN SELECT RAISE(ABORT,'test fault'); END""")
        self.error(503,self.receipt,intent)
        self.assertIsNone(self.own())
        self.assertEqual(self.ledger_count(),0)
        with closing(self.session.store.connect()) as db,db:
            db.execute('DROP TRIGGER reject_receipt')
        with patch.object(sync,'MAX_RECEIPTS',1):
            a=self.receipt(intent)
            second=self.intent('maybe')
            self.error(503,self.receipt,second)
            self.assertEqual(self.own(),'going')
            self.assertEqual(self.client.lookup_rsvp(self.a,intent),a)
            self.assertEqual(self.receipt(intent),a)

    def test_expiry_and_restart_fence(self):
        self.prepared()
        intent=self.intent()
        applied=self.receipt(intent)
        pending=self.intent('maybe')
        service=self.session.rsvp_sync
        with patch.object(service,'clock',return_value=max(intent['expires_tick'],pending['expires_tick'])):
            self.error(409,self.receipt,intent)
            self.error(409,self.receipt,pending)
            self.assertEqual(self.client.lookup_rsvp(self.a,intent),applied)
        self.sharing.stop()
        self.start()
        self.action('community_enable',True)
        profile=self.status['companion_profile']
        self.client=CompanionClient(json.dumps(profile).encode(),profile['certificate_sha256'])
        self.error(409,self.receipt,pending)
        self.error(409,self.client.lookup_rsvp,self.a,intent)
        self.assertEqual(self.own(),'going')
        self.assertEqual(self.ledger_count(),0)
        self.assertNotEqual(self.intent()['epoch'],intent['epoch'])

    def test_database_restore_and_parallel_epoch_fence(self):
        self.prepared()
        original=self.intent()
        path=self.session.store.directory/'participants.sqlite3'
        backup=Path(self.base)/'private-test-copy.sqlite3'
        with closing(sqlite3.connect(path)) as source,closing(sqlite3.connect(backup)) as dest:
            source.backup(dest)
        self.receipt(original)
        self.sharing.stop()
        # Simulate a stopped-app rollback in a disposable fixture, not a supported
        # user recovery procedure for the private authorization store.
        backup.replace(path)
        path.chmod(0o600)
        self.start()
        self.action('community_enable',True)
        profile=self.status['companion_profile']
        self.client=CompanionClient(json.dumps(profile).encode(),profile['certificate_sha256'])
        self.error(409,self.receipt,original)
        self.error(409,self.client.lookup_rsvp,self.a,original)
        self.assertIsNone(self.own())
        prepared=self.intent()
        service=self.session.rsvp_sync
        # A second listener epoch atomically fences the older instance.
        sync.RSVPSync(self.session.events,self.session.clock,self.session.deadline)
        self.error(409,self.receipt,prepared)
        self.assertEqual(service.epoch,prepared['epoch'])
        self.assertIsNone(self.own())

    def test_invalid_framing_cross_scope_and_receipt_lookup(self):
        self.prepared()
        endpoint='/api/guest/v1/community/rsvp_prepare'
        auth={'Authorization':'Bearer '+self.a,'Content-Type':'application/json'}
        body=json.dumps({'event_id':self.eid,'operation_id':secrets.token_hex(16),'choice':'going'})
        self.assertEqual(self.request(endpoint,'POST',body,{'Content-Type':'application/json'})[0],401)
        self.assertEqual(self.request(endpoint,'POST',body,auth)[0],200)
        for bad in ('{"event_id":"x","event_id":"y"}',json.dumps({'event_id':self.eid,'operation_id':secrets.token_hex(16),'choice':'going','other':1}), 'x'*2049):
            self.assertEqual(self.request(endpoint,'POST',bad,auth)[0],400)
        self.assertEqual(self.request('/api/guest/v1/community/rsvp_submit?x=1','POST',body,auth)[0],404)
        self.assertEqual(self.request('/api/health',headers={'Authorization':'Bearer '+self.a})[0],404)
        intent=self.intent()
        self.error(404,self.client.lookup_rsvp,self.a,intent)
        self.assertEqual(self.ledger_count(),0)

    def test_local_unknown_reconciliation_and_scope(self):
        self.prepared()
        path=Path(self.base)/'rsvp-intent'
        with self.assertRaises(CompanionError):
            local.prepare(path,self.client,self.a,self.aid,self.eid,'going')
        ready=local.prepare(path,self.client,self.a,self.aid,self.eid,'going',consent=True)
        self.assertEqual(ready['state'],'READY')
        self.assertIsNone(self.own())
        self.assertNotIn('proof',ready)
        self.assertNotIn(self.a,(path/local.FILENAME).read_text())
        self.assertEqual((path/local.FILENAME).stat().st_mode & 0o777,0o600)
        with self.assertRaises(CompanionError):
            local.submit(path,self.client,self.a,self.aid)
        with self.assertRaises(CompanionError):
            local.submit(path,self.client,self.b,self.bid,confirm=True)
        submit=self.client.submit_rsvp
        def lost(key,intent):
            submit(key,intent)
            raise CompanionError('Simulated lost response after commit')
        with patch.object(self.client,'submit_rsvp',side_effect=lost):
            with self.assertRaises(CompanionError):
                local.submit(path,self.client,self.a,self.aid,confirm=True)
        self.assertEqual(local.status(path,self.client,self.aid)['state'],'UNKNOWN')
        self.assertEqual(self.own(),'going')
        with patch.object(self.client,'submit_rsvp',side_effect=AssertionError('unexpected resend')):
            with self.assertRaisesRegex(CompanionError,'already attempted'):
                local.submit(path,self.client,self.a,self.aid,confirm=True)
        result=local.lookup(path,self.client,self.a,self.aid)
        self.assertEqual(result['state'],'APPLIED')
        self.assertEqual(result['receipt']['operation_id'],ready['operation_id'])
        self.assertEqual(self.ledger_count(),1)
        with self.assertRaises(CompanionError):
            local.clear(path)
        local.clear(path,confirm=True)
        self.assertEqual(self.own(),'going')

    def test_cli_offline_status_and_confirmation(self):
        self.prepared()
        path=Path(self.base)/'rsvp-intent'
        local.prepare(path,self.client,self.a,self.aid,self.eid,'going',consent=True)
        profile=Path(self.base)/'base.json'
        profile.write_bytes(self.raw)
        tool=Path(__file__).resolve().parents[1]/'tools'/'companion_rsvp.py'
        args=['--intent-dir',str(path),'--profile',str(profile),'--fingerprint',
              self.profile['certificate_sha256'],'--participant',self.aid]
        self.sharing.stop()
        result=subprocess.run([sys.executable,str(tool),'status',*args],capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['state'],'READY')
        result=subprocess.run([sys.executable,str(tool),'submit',*args],capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,2)
        self.assertIn('--confirm-send',result.stderr)


if __name__=='__main__':
    unittest.main()
