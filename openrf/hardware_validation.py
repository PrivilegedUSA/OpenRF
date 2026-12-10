"""Operator-entered validation evidence, never a hardware authorization source."""
from .request_errors import RequestValidationError
from .remote_profiles import _text
from .storage import now_iso

# Fixed checklist, deliberately no arbitrary driver commands or safety thresholds.
CHECKS = {
    'environment': ('Environmental sensors', 'Record sensor model, reference instrument, conditions and comparison results.'),
    'thermal': ('Thermal imaging', 'Record optics, emissivity, reference comparison and tested range.'),
    'lightning': ('Lightning detector', 'Document manufacturer-approved verification and noise behavior.'),
    'radiation': ('Radiation detector', 'Document qualified calibration or manufacturer service evidence; no source handling.'),
    'power_input': ('USB-C and solar input', 'Document protected controller ratings, negotiation and intermittent-input recovery.'),
    'power_output': ('USB power-bank output', 'Document protected output, off-state operation, current limits and reserve enforcement.'),
    'power_shutdown': ('Battery and shutdown safety', 'Document independent protection, thermal limits, brownout and safe shutdown validation.'),
    'ir': ('Infrared controls', 'Document authorized appliance, bridge firmware and observed single-command behavior.'),
    'subghz': ('Sub-GHz enrollment', 'Document manufacturer-authorized pairing and compatible controller.'),
    'garage': ('Garage and gate safety', 'Document manufacturer-compatible controller and qualified physical safety assessment.'),
    'wireless': ('Wi-Fi and BLE controls', 'Document compatible device, adapter and observed behavior.'),
    'smart_home': ('Smart-home integrations', 'Document actual protocol adapter and authorized device behavior.'),
    'external': ('External controller', 'Document firmware, authentication and downstream authorization evidence.'),
    'layouts': ('Remote layouts', 'Document real-device button mapping and operation; previews are not validation.'),
}
OUTCOMES = ('pending', 'blocked', 'failed', 'operator_reported_pass')


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS hardware_validation (
        check_key TEXT PRIMARY KEY, revision INTEGER NOT NULL,
        outcome TEXT NOT NULL, hardware TEXT NOT NULL, reference TEXT NOT NULL,
        notes TEXT NOT NULL, updated_at_utc TEXT NOT NULL)''')


def _listing(db):
    records = {r['check_key']: dict(r) for r in db.execute('SELECT * FROM hardware_validation')}
    rows = []
    for key, (title, guidance) in CHECKS.items():
        row = records.get(key, dict(check_key=key, revision=0, outcome='pending', hardware='',
                                    reference='', notes='', updated_at_utc=None))
        rows.append(dict(row, title=title, guidance=guidance))
    return dict(kind='OPENRF_HARDWARE_VALIDATION', schema_version=1, hardware_verified=False,
                control_authorized=False, performs_transmission=False, checks=rows)


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def change(repo, body):
    fields = {'confirm', 'check_key', 'revision', 'outcome', 'hardware', 'reference', 'notes'}
    if not isinstance(body, dict) or set(body) != fields or body['confirm'] is not True:
        raise RequestValidationError('Confirm a local validation record update.')
    key, revision, outcome = body['check_key'], body['revision'], body['outcome']
    if (not isinstance(key, str) or key not in CHECKS or type(revision) is not int
            or not 0 <= revision < 2**53-2 or outcome not in OUTCOMES):
        raise RequestValidationError('Invalid check, revision or outcome.')
    hardware = _text(body['hardware'], 120)
    reference = _text(body['reference'], 160)
    notes = _text(body['notes'], 500)
    if outcome == 'operator_reported_pass' and not all((hardware, reference, notes)):
        raise RequestValidationError('A reported pass requires hardware, evidence reference and notes.')
    if outcome in ('failed', 'blocked') and not notes:
        raise RequestValidationError('Explain the failure or blocker.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT revision FROM hardware_validation WHERE check_key=?', (key,)).fetchone()
        if revision != (row['revision'] if row else 0):
            raise RequestValidationError('Record changed; refresh and review before saving.')
        db.execute('''INSERT INTO hardware_validation VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(check_key) DO UPDATE SET revision=excluded.revision, outcome=excluded.outcome,
            hardware=excluded.hardware, reference=excluded.reference, notes=excluded.notes,
            updated_at_utc=excluded.updated_at_utc''', (key, revision+1, outcome, hardware, reference, notes, now_iso()))
        return _listing(db)
