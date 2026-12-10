"""Candidate local smart-home lamp bridge; no native protocol or gateway client.

The bridge owns authorization, device configuration, and protocol-specific I/O.
No arbitrary endpoints, secrets, access devices, discovery or background commands.
"""
from . import wireless_remote

PROTOCOL = 'openrf.smart-home.lamp.v1'
TRANSPORTS = ('zigbee', 'zwave', 'matter', 'home_assistant')
OPERATIONS = wireless_remote.OPERATIONS
PROFILE_KEY = 'smart_home'


def listing(repo):
    return wireless_remote.listing(repo, profile_key=PROFILE_KEY, protocol=PROTOCOL)


def exchange(port, ports, operation, hardware_id, device_id, transport):
    return wireless_remote.exchange(port, ports, operation, hardware_id, device_id, transport,
                                    protocol=PROTOCOL, hello_command=b'OPENRF SMART HOME LAMP HELLO 1\n')


def operate(repo, server, body):
    return wireless_remote.operate(repo, server, body, profile_key=PROFILE_KEY,
                                   protocol=PROTOCOL, transports=TRANSPORTS, adapter=exchange)
