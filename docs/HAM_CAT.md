# Ham Radio Phase 7A — external CAT and Bluetooth readiness

OpenRF does not open a serial port or start a daemon. The Interfaces tab inspects installed Hamlib and BlueZ commands, enumerates Linux Bluetooth controller names (not nearby devices), and checks optional Benlink package metadata. The latter is only a readiness check, not Bluetooth radio support. Candidate families include BTECH UV-PRO, Vero VR-N76 and Radioddity GA-5WB; standard UV-5R/BF-F8HP do not gain Bluetooth/CAT from this feature.

## Safe local test

Install optional Hamlib tools on Ubuntu/Raspberry Pi OS: `sudo apt install libhamlib-utils`. `rigctl -l` lists the installed version's model IDs without opening a radio. For a no-hardware simulation, start `rigctld -m 1 -T 127.0.0.1 -t 4532` (verify model 1 is Dummy using the model list). Keep the daemon bound only to loopback: it has no authentication and supports writes even though OpenRF does not. Do not expose port 4532 to the LAN. Do not use VFO mode for this implementation. Open Ham Radio > Interfaces, inspect readiness, confirm the simulated or physically TX-inhibited setup, then request a snapshot. Dummy values are simulated; the application cannot independently identify the daemon backend or verify whether it is real or simulated. Stop the daemon with Ctrl+C when done.

Physical setup requires a radio-specific interface, correct manufacturer/Hamlib configuration, disabling VOX and an independent physical transmit inhibit. Do not attach an unknown serial cable or use generic settings. OpenRF only sends the three fixed extended-protocol getters for frequency, mode and PTT. It does not send raw CAT, set commands, PTT, audio or tuning. PTT is reported by the backend and may be cached; it is not a physical safety measurement. A snapshot is momentary, not continuous polling; frequency is the daemon's current-VFO report, not necessarily an RX or TX frequency. Unsupported getters are shown individually, and malformed/timeout responses discard partial values. No snapshots are written to disk.

Bluetooth: `bluetoothctl` and `benlink` are optional readiness indicators. No scan, pairing, radio commands, audio routing or Bluetooth TX implementation yet. WSL may not expose the adapter; native Linux is preferred. No third-party code bundled in this increment.

References: https://hamlib.sourceforge.net/html/rigctld.1.html and https://github.com/khusmann/benlink.
