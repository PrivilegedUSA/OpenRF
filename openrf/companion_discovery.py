"""H3: opt-in, same-address UDP port hints for remembered Companion bases.

Discovery is not trust or authentication. No multicast, subnet scanning,
credential, certificate, identity, content, or owner-API information is sent.
An equal-size, globally rate-limited reply contains only the current guest port.
"""
import ipaddress
import secrets
import socket
import threading
import time

from .request_errors import RequestValidationError

DISCOVERY_PORT = 43432
PACKET_SIZE = 32
QUERY = b'ORFDCV1Q'
REPLY = b'ORFDCV1R'
NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '127.0.0.0/8'))
REPLY_INTERVAL = .2  # At most five replies/s globally; no per-client allocations.


def local_address(value):
    if not isinstance(value, str):
        raise ValueError('Expected a private IPv4 address')
    address = ipaddress.IPv4Address(value)
    if not any(address in network for network in NETWORKS):
        raise ValueError('Expected a private IPv4 address')
    return address


def query_packet(nonce):
    if not isinstance(nonce, bytes) or len(nonce) != 16:
        raise ValueError('Invalid discovery nonce')
    return QUERY + nonce + bytes(8)


def answer_packet(query, port):
    if (not isinstance(query, bytes) or len(query) != PACKET_SIZE
            or not query.startswith(QUERY) or query[24:] != bytes(8)
            or type(port) is not int or not 1 <= port <= 65535):
        return None
    return REPLY + query[8:24] + port.to_bytes(2, 'big') + bytes(6)


def answer_port(response, nonce):
    if (not isinstance(response, bytes) or len(response) != PACKET_SIZE
            or not response.startswith(REPLY) or response[8:24] != nonce
            or response[26:] != bytes(6)):
        raise ValueError('Invalid discovery response')
    port = int.from_bytes(response[24:26], 'big')
    if not port:
        raise ValueError('Invalid discovery port')
    return port


def discover_port(host):
    """One explicit UDP query to an already selected private IPv4 address.

    Returns an untrusted port hint. The caller MUST verify TLS independently.
    No broadcasts, scanning, retries or DNS lookups.
    """
    address = str(local_address(host))
    nonce = secrets.token_bytes(16)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(2)
        # Connected datagrams accept replies only from this chosen peer and port.
        # A reflected/forged reply is nevertheless untrusted until TLS verifies.
        sock.connect((address, DISCOVERY_PORT))
        sock.send(query_packet(nonce))
        return answer_port(sock.recv(PACKET_SIZE+1), nonce)


class PortDiscovery:
    """Owned by one already-running pairing session, never started by default."""
    def __init__(self, address, https_port, alive):
        self.address = local_address(address)
        self.https_port = https_port
        self.alive = alive
        self._lock = threading.Lock()
        self._socket = None
        self._worker = None
        self._ended = None

    def status(self):
        with self._lock:
            running = (self._socket is not None and self._worker is not None
                       and self._worker.is_alive() and self.alive())
            stopping = (not running and self._worker is not None and self._worker.is_alive())
            return {'state': 'running' if running else 'stopping' if stopping else 'disabled',
                    'udp_port': DISCOVERY_PORT, 'scope': 'remembered_ipv4'}

    def enable(self):
        with self._lock:
            if not self.alive():
                raise RequestValidationError('Pairing session ended; refresh status')
            if self._worker is not None and self._worker.is_alive():
                if self._socket is not None and not self._ended.is_set():
                    return  # Explicit and idempotent.
                raise RequestValidationError('Discovery is still stopping; retry shortly')
            # Close a previous failed/dead worker socket before a fresh attempt.
            if self._socket is not None:
                self._socket.close()
                self._socket = None
            sock = None
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                # Bind only the address already approved for guest HTTPS.
                # No reuse, wildcard bind, broadcast or multicast membership.
                sock.bind((str(self.address), DISCOVERY_PORT))
                sock.settimeout(.2)
                stopped = threading.Event()
                worker = threading.Thread(target=self._serve, args=(sock, stopped),
                                          name='openrf-companion-discovery', daemon=True)
                if not self.alive():
                    raise RequestValidationError('Pairing session ended; refresh status')
                worker.start()
            except (OSError, RuntimeError):
                if sock is not None:
                    sock.close()
                raise RequestValidationError('Cannot start local discovery UDP port; enter the HTTPS URL manually') from None
            except BaseException:
                if sock is not None:
                    sock.close()
                raise
            self._socket = sock
            self._ended = stopped
            self._worker = worker

    def _serve(self, sock, stopped):
        next_reply = 0.0
        try:
            while not stopped.is_set() and self.alive():
                try:
                    request, peer = sock.recvfrom(PACKET_SIZE+1)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if stopped.is_set() or not self.alive():
                    break
                try:
                    source = local_address(peer[0])
                except ValueError:
                    continue
                # Never answer loopback from a LAN binding or vice versa.
                if source.is_loopback != self.address.is_loopback or not peer[1]:
                    continue
                response = answer_packet(request, self.https_port)
                now = time.monotonic()
                if response is None or now < next_reply:
                    continue
                next_reply = now + REPLY_INTERVAL
                try:
                    sock.sendto(response, peer)
                except OSError:
                    # Dropped response is not a verified/reachable client.
                    continue
        finally:
            sock.close()

    def stop(self, timeout=1):
        with self._lock:
            if self._ended is not None:
                self._ended.set()
            if self._socket is not None:
                self._socket.close()
                self._socket = None
            if self._worker is not None:
                self._worker.join(timeout)
                if self._worker.is_alive():
                    return False
                self._worker = None
                self._ended = None
            return True
