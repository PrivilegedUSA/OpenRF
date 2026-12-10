"""Private, read-only ecosystem inventory; never probes a remote device."""
from . import device_profile, device_peers, device_sync, device_sensors, device_messages
from .storage import now_iso


def snapshot(repo):
    # One SQLite read transaction gives a coherent view even during enrollment/import.
    with repo._connect() as db:
        db.execute('BEGIN')
        profile = device_profile._listing(db)
        registry = device_peers._listing(db)
        journal = {r['sender']: (r['n'], r['latest']) for r in db.execute(
            'SELECT sender, COUNT(*) AS n, MAX(imported_utc) AS latest FROM ecosystem_journal_imports GROUP BY sender')}
        sensors = {r['sender']: (r['n'], r['latest']) for r in db.execute(
            'SELECT sender, COUNT(*) AS n, MAX(imported_utc) AS latest FROM ecosystem_sensor_reports GROUP BY sender')}
        peers = []
        for p in registry['peers']:
            jc, jt = journal.pop(p['installation_id'], (0, None))
            sc, st = sensors.pop(p['installation_id'], (0, None))
            peers.append(dict(p, connection='unknown', journal_imports=jc, sensor_reports=sc,
                              last_journal_import_utc=jt, last_sensor_import_utc=st))
        other_j = sum(n for n, _ in journal.values())
        other_s = sum(n for n, _ in sensors.values())
        return dict(kind='OPENRF_ECOSYSTEM_DIAGNOSTICS', schema_version=1, captured_utc=now_iso(),
                    app_version=profile['app_version'], profile=profile['profile'], capabilities=profile['capabilities'],
                    peers=peers, local_only=True, network_probed=False, hardware_verified=False,
                    discovery_enabled=False, trusted_pairing_enabled=False, transport_enabled=False,
                    peer_capacity=device_peers.MAX_PEERS,
                    text_verification_capacity=device_messages.MAX_VERIFICATIONS,
                    text_verifications=db.execute('SELECT COUNT(*) FROM ecosystem_text_verifications').fetchone()[0],
                    journal_capacity=device_sync.MAX_IMPORTS, sensor_capacity=device_sensors.MAX_REPORTS,
                    journal_imports=other_j + sum(p['journal_imports'] for p in peers),
                    sensor_reports=other_s + sum(p['sensor_reports'] for p in peers),
                    unenrolled_journal_imports=other_j, unenrolled_sensor_reports=other_s)
