"""H2: public-only base profiles and a strict, local guest v1 reference client.

A downloaded profile is not proof of identity. The operator must obtain the
expected certificate fingerprint independently from the owner's trusted display.
No credential storage, CA installation, redirects, or mutation retry.
H3 adds explicit same-address discovery of an untrusted HTTPS port hint.
"""
from dataclasses import dataclass
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import hmac
import ipaddress
import json
import re
import ssl

from .companion_discovery import discover_port

PROFILE_FORMAT = 'openrf-companion-base'
PROFILE_LIMIT = 8192
RESPONSE_LIMIT = 65536
EVENT_RESPONSE_LIMIT = 512 * 1024
ROUTE_RESPONSE_LIMIT = 256 * 1024
EVENT_ROUTE_PATH = re.compile(r'/api/guest/v1/community/event_route/[0-9a-f]{32}')
RSVP_RECEIPT_PATH = re.compile(r'/api/guest/v1/community/rsvp_receipt/[0-9a-f]{32}/[0-9a-f]{32}')
RSVP_POST_PATHS = {'/api/guest/v1/community/rsvp_prepare','/api/guest/v1/community/rsvp_submit'}
FINGERPRINT = re.compile(r'(?:[0-9a-fA-F]{2}:){31}[0-9a-fA-F]{2}|[0-9a-fA-F]{64}')
PEM = re.compile(r'-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+-----END CERTIFICATE-----\n?')
ORIGIN = re.compile(r'https://([0-9.]{7,15}):([1-9][0-9]{0,4})/')
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}')
INVITE = re.compile(r'[A-Za-z0-9_-]{32}')
NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '127.0.0.0/8'))
FIELDS = {'format', 'version', 'origin', 'certificate_sha256', 'certificate_pem'}
FEATURES = {'feed', 'comments', 'reactions', 'messages', 'photos', 'albums',
            'polls', 'game_invitations', 'events', 'event_routes', 'event_checkins', 'photo_upload'}


class CompanionError(ValueError):
    """Safe diagnostic, never contains request credentials or response bodies."""


class CompanionHTTPError(CompanionError):
    """Status from the verified local guest endpoint, with no response body."""
    def __init__(self, status):
        self.status = status
        super().__init__(f'Guest service returned HTTP {status}; no automatic retry')


def fingerprint(value):
    if not isinstance(value, str) or not FINGERPRINT.fullmatch(value):
        raise CompanionError('A complete SHA-256 fingerprint is required')
    return value.replace(':', '').lower()


def public_profile(origin, certificate_sha256, certificate_pem):
    """The owner exports exactly these public fields; never the session status."""
    return {'format': PROFILE_FORMAT, 'version': 1, 'origin': origin,
            'certificate_sha256': certificate_sha256, 'certificate_pem': certificate_pem}


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise CompanionError('Duplicate JSON field')
    return result


def _json(raw, limit):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= limit:
        raise CompanionError('Invalid document size')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_unique,
                          parse_constant=lambda _value: _reject_constant())
    except (ValueError, UnicodeError, RecursionError):
        raise CompanionError('Invalid JSON document') from None


def _reject_constant():
    raise CompanionError('Non-finite JSON value')


@dataclass(frozen=True)
class _Base:
    host: str
    port: int
    pin: str
    pem: str

    @property
    def origin(self):
        return f'https://{self.host}:{self.port}/'


def _parse(raw):
    item = _json(raw, PROFILE_LIMIT)
    if (not isinstance(item, dict) or set(item) != FIELDS
            or item['format'] != PROFILE_FORMAT or type(item['version']) is not int
            or item['version'] != 1):
        raise CompanionError('Unsupported base profile format')
    origin = item['origin']
    match = ORIGIN.fullmatch(origin) if isinstance(origin, str) else None
    if not match:
        raise CompanionError('Expected an explicit private IPv4 HTTPS origin')
    host, port = match[1], int(match[2])
    try:
        address = ipaddress.IPv4Address(host)
    except ValueError:
        raise CompanionError('Invalid base IPv4 address') from None
    if not any(address in network for network in NETWORKS) or not 1 <= port <= 65535:
        raise CompanionError('Base address or port outside the supported local range')
    pem = item['certificate_pem']
    if not isinstance(pem, str) or len(pem) > 4096 or not PEM.fullmatch(pem):
        raise CompanionError('Profile must contain exactly one public certificate')
    try:
        der = ssl.PEM_cert_to_DER_cert(pem)
    except (ValueError, UnicodeError):
        raise CompanionError('Malformed public certificate') from None
    pin = fingerprint(item['certificate_sha256'])
    if not hmac.compare_digest(sha256(der).hexdigest(), pin):
        raise CompanionError('Public certificate does not match profile fingerprint')
    return _Base(host, port, pin, pem)


class _PinnedConnection(HTTPSConnection):
    def __init__(self, base, context):
        super().__init__(base.host, base.port, context=context, timeout=5)
        self.pin = base.pin

    def connect(self):
        super().connect()
        actual = self.sock.getpeercert(binary_form=True) if self.sock else None
        if not actual or not hmac.compare_digest(sha256(actual).hexdigest(), self.pin):
            self.close()
            raise CompanionError('TLS peer differs from the independently verified certificate')


def _participant(value):
    if (not isinstance(value, dict) or set(value) != {'id', 'name', 'permissions', 'revoked', 'enabled', 'recovery_required'}
            or not isinstance(value['id'], str) or not re.fullmatch(r'[0-9a-f]{32}', value['id'])
            or not isinstance(value['name'], str) or not 1 <= len(value['name']) <= 48
            or not value['name'].isprintable()
            or not isinstance(value['permissions'], list)
            or any(not isinstance(p, str) for p in value['permissions'])
            or 'profile:read:self' not in value['permissions']
            or any(p not in ('profile:read:self', 'community:feed') for p in value['permissions'])
            or value['revoked'] is not False or value['enabled'] is not True
            or value['recovery_required'] is not False):
        raise CompanionError('Unexpected participant profile')
    return value


def _capabilities(value):
    if (not isinstance(value, dict)
            or set(value) != {'api_version', 'participant_profile', 'community_available', 'features', 'offline_action_queue'}
            or type(value['api_version']) is not int or value['api_version'] != 1
            or value['participant_profile'] is not True or value['offline_action_queue'] is not False
            or type(value['community_available']) is not bool
            or not isinstance(value['features'], dict) or set(value['features']) != FEATURES
            or any(type(v) is not bool for v in value['features'].values())
            or (not value['community_available'] and any(value['features'].values()))):
        raise CompanionError('Unexpected guest capability response')
    return value


class CompanionClient:
    """Reference protocol only; keys belong to the caller, not this client."""
    def __init__(self, profile, expected_fingerprint, *, previous_profile=None):
        self._base = _parse(profile)
        if not hmac.compare_digest(self._base.pin, fingerprint(expected_fingerprint)):
            raise CompanionError('Profile differs from independently verified fingerprint')
        if previous_profile is not None:
            old = _parse(previous_profile)
            if old.host != self._base.host or not hmac.compare_digest(old.pin, self._base.pin):
                raise CompanionError('Base identity changed; explicitly enroll a new verified profile')
        # Start with an empty application-specific trust store, not OS roots.
        # The existing persistent self-signed leaf is the only trust anchor.
        self._context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self._context.minimum_version = ssl.TLSVersion.TLSv1_2
        try:
            self._context.load_verify_locations(cadata=self._base.pem)
        except (ssl.SSLError, ValueError):
            raise CompanionError('Cannot load the public base certificate') from None

    @property
    def origin(self):
        return self._base.origin

    @property
    def identity(self):
        """Remembered base identity, independent of its current HTTPS port."""
        return self._base.host, self._base.pin

    def verify(self):
        """Verify actual TLS identity without sending any HTTP request or secret."""
        conn = _PinnedConnection(self._base, self._context)
        try:
            conn.connect()
        except (OSError, HTTPException):
            raise CompanionError('Cannot verify base HTTPS connection; check address, trust and device time') from None
        finally:
            conn.close()

    def reconnect(self):
        """Query only this verified base's address; return a new TLS-verified client.

        The UDP port hint cannot change the remembered IP, certificate or pin.
        The old object is unchanged on success or failure; no HTTP or key is sent.
        """
        try:
            port = discover_port(self._base.host)
        except (OSError, ValueError):
            raise CompanionError('No valid local discovery hint; get the current HTTPS URL from the owner') from None
        updated = public_profile(f'https://{self._base.host}:{port}/',
                                 self._base.pin, self._base.pem)
        candidate = CompanionClient(json.dumps(updated).encode(), self._base.pin)
        candidate.verify()
        return candidate

    def _call(self, method, path, *, key=None, data=None, status=200):
        # Fixed, local guest API paths only. No proxy, redirect, arbitrary path,
        # automatic retries, owner endpoint or ambient credential forwarding.
        route_read = method == 'GET' and EVENT_ROUTE_PATH.fullmatch(path) is not None
        receipt_read = method == 'GET' and RSVP_RECEIPT_PATH.fullmatch(path) is not None
        rsvp_post = method == 'POST' and path in RSVP_POST_PATHS
        if not (route_read or receipt_read or rsvp_post) and (method, path) not in {('POST', '/api/guest/v1/pair'),
                                  ('GET', '/api/guest/v1/me'),
                                  ('GET', '/api/guest/v1/capabilities'),
                                  ('GET', '/api/guest/v1/community/events')}:
            raise CompanionError('Unsupported guest reference client operation')
        if method == 'GET' and (key is None or data is not None):
            raise CompanionError('Authenticated guest read requires a participant key')
        if rsvp_post and (key is None or data is None):
            raise CompanionError('Authenticated RSVP operation requires participant key and intent')
        if method == 'POST' and not rsvp_post and (key is not None or data is None):
            raise CompanionError('Pairing requires only an invitation')
        limit = (ROUTE_RESPONSE_LIMIT if route_read else EVENT_RESPONSE_LIMIT
                 if path == '/api/guest/v1/community/events' else RESPONSE_LIMIT)
        headers = {'Accept': 'application/json'}
        body = None
        if key is not None:
            if not isinstance(key, str) or not TOKEN.fullmatch(key):
                raise CompanionError('Invalid participant key format')
            headers['Authorization'] = 'Bearer '+key
        if data is not None:
            body = json.dumps(data, separators=(',', ':'))
            headers['Content-Type'] = 'application/json'
        conn = _PinnedConnection(self._base, self._context)
        try:
            conn.connect()  # Certificate and exact DER pin checked before any HTTP bytes.
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            if response.status != status:
                raise CompanionHTTPError(response.status)
            types = [v for k,v in response.getheaders() if k.lower() == 'content-type']
            if types != ['application/json']:
                # The reference API deliberately uses exact application/json.
                raise CompanionError('Unexpected guest response type')
            lengths = [v for k,v in response.getheaders() if k.lower() == 'content-length']
            length_pattern = r'[0-9]{1,6}' if limit > RESPONSE_LIMIT else r'[0-9]{1,5}'
            if len(lengths) != 1 or not re.fullmatch(length_pattern, lengths[0]):
                raise CompanionError('Invalid guest response length')
            size = int(lengths[0])
            if not 0 < size <= limit or response.getheader('Transfer-Encoding') is not None:
                raise CompanionError('Guest response exceeds allowed framing')
            raw = response.read(size+1)
            if len(raw) != size:
                raise CompanionError('Incomplete guest response; do not automatically retry')
            return _json(raw, limit)
        except (OSError, HTTPException):
            raise CompanionError('Guest connection failed or response lost; do not automatically retry') from None
        finally:
            conn.close()

    def pair(self, code):
        if not isinstance(code, str) or not INVITE.fullmatch(code):
            raise CompanionError('Invalid invitation format')
        response = self._call('POST', '/api/guest/v1/pair', data={'code': code}, status=201)
        if (not isinstance(response, dict) or set(response) != {'participant', 'key'}
                or not isinstance(response['key'], str) or not TOKEN.fullmatch(response['key'])):
            raise CompanionError('Unexpected pairing response; contact host before retrying')
        _participant(response['participant'])
        return response

    def me(self, key):
        return _participant(self._call('GET', '/api/guest/v1/me', key=key))

    def capabilities(self, key):
        return _capabilities(self._call('GET', '/api/guest/v1/capabilities', key=key))

    def events(self, key):
        """Authenticated event listing; the cache projects only approved fields."""
        return self._call('GET', '/api/guest/v1/community/events', key=key)

    def event_route(self, key, event_id):
        """Read exactly one selected hike's shared route, never an arbitrary path."""
        if not isinstance(event_id, str) or not re.fullmatch(r'[0-9a-f]{32}', event_id):
            raise CompanionError('Invalid shared hike event identifier')
        return self._call('GET', '/api/guest/v1/community/event_route/'+event_id, key=key)

    def prepare_rsvp(self, key, event_id, choice, operation_id):
        """Authorize a specific proposed RSVP, without applying it."""
        from .rsvp_sync import validate_prepare, validate_intent
        request = {'event_id':event_id,'choice':choice,'operation_id':operation_id}
        try:
            validate_prepare(request)
        except ValueError:
            raise CompanionError('Invalid RSVP prepare request') from None
        response = self._call('POST','/api/guest/v1/community/rsvp_prepare',key=key,data=request)
        try:
            if not isinstance(response,dict) or set(response)!={'intent'}:
                raise ValueError
            intent = validate_intent(response['intent'])
            if any(intent[k]!=v for k,v in request.items()):
                raise ValueError
            return intent
        except ValueError:
            raise CompanionError('Unexpected RSVP intent response') from None

    def submit_rsvp(self, key, intent):
        """One explicit submit; callers must record uncertainty before sending."""
        from .rsvp_sync import validate_intent
        try:
            validate_intent(intent)
        except ValueError:
            raise CompanionError('Invalid RSVP intent') from None
        response = self._call('POST','/api/guest/v1/community/rsvp_submit',key=key,data=intent)
        return self._rsvp_receipt(response,intent)

    def lookup_rsvp(self, key, intent):
        """Read a single receipt using the original epoch and operation ID."""
        from .rsvp_sync import validate_intent
        try:
            validate_intent(intent)
        except ValueError:
            raise CompanionError('Invalid RSVP intent') from None
        path = '/api/guest/v1/community/rsvp_receipt/'+intent['epoch']+'/'+intent['operation_id']
        return self._rsvp_receipt(self._call('GET',path,key=key),intent)

    @staticmethod
    def _rsvp_receipt(response,intent):
        from .rsvp_sync import validate_receipt
        try:
            if not isinstance(response,dict) or set(response)!={'receipt'}:
                raise ValueError
            return validate_receipt(response['receipt'],intent)
        except ValueError:
            raise CompanionError('Unexpected or unmatched RSVP receipt; outcome not confirmed') from None
