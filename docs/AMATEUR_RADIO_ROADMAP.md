# OpenRF: receive-only radio and future amateur transceiver integration

**Status in v0.2.253: ISOLATED AIOC BENCH TOOL + LIVE USB RX + LOCAL PTT REHEARSAL; HARDWARE TX LOCKED.** Radio has frequency/mode controls and short, user-triggered RTL-SDR audio samples via `rtl_fm`, playable after capture; the RTL-SDR receiver still has no continuous stream, receiver verification, transmitter, PTT or CAT integration. The Ham Radio page additionally supports short USB capture samples from explicitly selected inputs. The Spectrum workspace separately supports `rtl_power` sweeps. A Raspberry Pi by itself is not an RF receiver or a legal amateur transceiver. A capture containing PCM does not establish that an intelligible transmission was received.

## Transceiver phase 3B bench foundation (v0.2.253)

**No radio connected.** Shut down OpenRF and other radio tools before bench testing. Physically unplug every radio-side connector from the AIOC; leave only the USB connection. Use an appropriate meter/test fixture and the verified firmware documentation. Do not connect a radio for these tests. A software timeout cannot protect against a hung kernel, hard kill, USB firmware fault or power loss. Do not treat a successful USB write as evidence of physical PTT release.

- `python3 -m openrf.ham_bench list` enumerates exact descriptor candidates and their current USB connection, HID and PCM endpoints. It opens no hardware nodes.
- `python3 -m openrf.ham_bench ptt --help` lists the isolated pulse options. Select the current connection and explicitly documented GPIO for your specific firmware configuration; do not guess from the descriptor. Default is dry run. Actual execution additionally requires `--execute --isolated-adapter` and an interactive typed confirmation. The tool opens only the selected AIOC HID, checks its descriptor and issues a 0.25–1 second pulse followed by a release report, including on ordinary exceptions. Multiple HID endpoints may exist; verify the CM108-compatible one using firmware documentation. No serial port is opened. Stop immediately on errors and physically disconnect USB if output is uncertain.
- `python3 -m openrf.ham_bench audio --help` lists isolated playback options. Select the enumerated AIOC playback card and PCM, not default speakers. It uses a one-second low-amplitude tone or optional mono 48 kHz 16-bit PCM WAV of at most five seconds (amplitude capped). This is a separate test; no PTT commands are issued. `alsa-utils` is optional. Audio is not saved or sent over the network.
- No permissions are modified automatically; use distribution-appropriate least-privilege USB access. No generic DigiRig serial or GPIO control is attempted.

Before real RF operation: verify idle and asserted electrical levels, release on normal stop and process failure, independent hardware cutoff on forced kill/hang/disconnect, safe audio gain, correct cable and disabled VOX. Validate on a suitable dummy load with a licensed operator only after those isolated tests and a separate interlock implementation. Browser PTT and mic routing remain locked; no actual RF or physical fail-safe testing in this release. AIOC firmware varies: https://github.com/skuep/AIOC/wiki/Getting-Started ; CM108 report format reference: https://sources.debian.org/src/direwolf/1.6%2Bdfsg-1/src/cm108.c/ . No external code or binaries bundled.

## Transceiver phase 3A (v0.2.252)

Use Ham Radio → Inspect radio interfaces → Live external radio reception. Physically inhibit TX or use receive-only wiring, disable VOX, and select computer speakers/headphones (never radio audio playback) in the browser/OS. Choose the USB capture input, confirm, and start listening. ALSA `arecord` supplies 16 kHz mono PCM, held in a 3-second memory ring; the browser polls for 250 ms chunks and uses Web Audio for near-live listening. There is no recording, automatic reconnect or radio output opened by the backend. One live session or short test at a time. The live session expires after 6 seconds without valid polls or 5 minutes total, stops on capture stalls or a changed USB endpoint, and clears buffered audio on stop. Browser navigation/visibility changes also request stop; a failed stop request is covered by the server lease. Playback latency depends on browser, ALSA and hardware; missed frames are dropped. Browser/OS audio routing cannot be guaranteed by the application.

Microphone & PTT rehearsal uses browser microphone permission and a local level meter, with no server upload, no audio output or recording. The simulated hold button releases on pointer/key release, cancellation, focus loss or 30 seconds. Navigation closes the microphone. This is NOT a hardware watchdog or a real PTT signal. Phase 3B requires verified interface-specific firmware, GPIO/serial control, independent hardware transmit cutoff, safe audio routing and bench tests with a dummy load before enabling physical transmission. AIOC PTT configuration varies by firmware (https://github.com/skuep/AIOC/wiki/Getting-Started). No hardware PTT endpoint is shipped. Actual RF reception, microphone permissions, WSL passthrough and physical fail-safe operation are not validated by simulated tests.

## Transceiver phase 2 (v0.2.251)

Install `sudo apt install alsa-utils` on Raspberry Pi OS or Ubuntu. Attach an AIOC with the correct radio connector or a DigiRig with a model-specific cable. WSL may require USB passthrough (USB/IP) and a Linux kernel with USB audio support; native Raspberry Pi OS is the preferred hardware validation environment. The programming cable alone does not carry voice audio. Do not attach or open the PTT serial/HID path for this test. Disable VOX, physically inhibit transmission or use a receive-only cable; stop other software that controls the radio. OpenRF's software lock does not verify or guarantee physical TX inhibition, and plugging in an interface can itself affect PTT depending on hardware.

1. Set the desired receive frequency on the radio itself.
2. In Ham Radio, click Inspect radio interfaces, then select the capture input under External radio audio test. AIOC descriptor matches are candidates; the generic CM108-compatible audio descriptor is not proof of DigiRig identity. No serial/audio automatic pairing occurs. Only eligible enumerated endpoints are listed; no arbitrary/default input fallback. Hardware using a different USB descriptor may not yet appear.
3. Confirm the selected input and safe receive-only setup; select 5, 10 or 15 seconds, then click Capture RX sample. The backend runs `arecord` with a fixed explicitly selected ALSA capture PCM (16 kHz, mono, signed 16-bit). No radio audio output is opened. USB bus/device identity and PCM are checked immediately before and after capture, not a cryptographic device identity or an atomic OS-level binding. Unplug/replug requires reinspection.
4. After capture, choose your computer's speakers/headphones as the system/browser output, never the radio interface; click Play manually. The application does not control the browser's output device. The short WAV is retained only in server process memory, replaced by a new capture or removed with Discard sample. Browser/OS may hold temporary playback buffers. Stop discards incomplete capture. No automatic recording, playback or upload. Silence/noise does not establish intelligible reception or actual connected radio identity.

No serial/HID/PTT commands, transmit audio, CAT tuning, live streaming or physical safety verification. Synthetic fixtures and process stubs only; test actual AIOC and DigiRig audio on a bench with transmit physically inhibited. Next phase: live RX path and hardware-specific PTT bench testing with independent inhibit/timeout and explicit operator control, before enabling transmission. No bundled third-party binaries; `arecord` is provided by separately installed alsa-utils.

References: https://github.com/skuep/AIOC ; https://digirig.net/troubleshooting-digital-modes/ ; `man arecord`.

## Transceiver phase 1 (v0.2.250)

Open Ham Radio → Radio interface → Inspect radio interfaces. The driver registry distinguishes existing RTL-SDR samples, AIOC/Baofeng, DigiRig, native VHF/UHF and Hamlib. USB sysfs descriptors, serial/HID endpoint names and USB ALSA capture/playback PCM numbers are read passively; no nodes are opened. AIOC VID/PID 1209:7388 is a descriptor match, not proof of a connected radio or usable PTT. CM108 and CP210x descriptors are generic candidates only, never automatically paired or assumed to be DigiRig. WSL needs appropriate USB passthrough. Native radio and Hamlib controls are planned, not available. No transmit endpoint exists. CHIRP CSV profiles and short RTL-SDR audio are unchanged.

Original next steps: explicit AIOC device selection, receive audio routing (without keying), then hardware-specific PTT testing with a dummy load, independent timeout/inhibit, authenticated local operator session and verified deassertion on failure. Do not open serial ports merely to detect them because modem-control lines may key a connected transmitter. Native module selection and antenna/filter isolation require bench measurements. Licensed operation and band limits remain required.

References for interface identification: https://pid.codes/1209/7388/ ; https://github.com/skuep/AIOC/wiki/Getting-Started ; https://digirig.net/getting-started-with-digirig-mobile/ . No third-party code or firmware bundled.

## Staged approach

1. **Receive-only tuning and audio**: **PARTIAL in v0.2.53.** Radio UI supports MHz tuning, NFM/AM/WFM, optional presets, user-started short capture, stop and recorded-sample playback. A compatible Linux-visible USB RTL-SDR receiver and separately installed `rtl_fm` are necessary. **Still planned:** genuine streaming, gain/squelch, tunable hardware selection, device-identity verification, real receiver testing and additional demodulators; no hardware range is guaranteed by the software limits. Silence/noise is not evidence of a transmission. HF, sideband and other modes depend on actual tuner support and analog front-end.
2. **Channel presets and evidence labeling**: locally saved frequency/mode presets, optional operator labels and UTC-aware observations. Do not auto-record calls or upload audio. Keep any consent-sensitive recordings and local station data outside Git. Do not identify a person/transmitter from RSSI or unverified audio.
3. **External ham transceiver (read-only first)**: optional USB/serial CAT connection, ideally via locally bound Hamlib `rigctld` to query frequency, operating mode, signal-meter values where supported. A CAT connection is not a guarantee of transmitter RF capability or signal quality. Restrict to selected, user-owned gear; no network-wide exposed CAT port.
4. **Opt-in transmit integration (far later)**: design separate authenticated, licensed operator-controlled features for supported transceivers only. Require explicit human PTT action, regulatory checks appropriate to location/operator/band, hardware safety/interlocks, and emergency stop. No automatic transmissions, jamming, broad-band IQ transmission, replaying captured access controls or remote unattended transmit feature. No transmit capability in current patch.

## Choices & limitations

- An ordinary RTL-SDR dongle is **receive-only**. `rtl_fm` can demodulate narrowband FM and broadcast-wideband FM, with experimental AM/sideband modes; not all hardware covers every amateur band. It does not enable transmitting.
- External ham rigs may have USB CAT control and audio interfaces; control support and legal usage depend on specific model and radio service. Hamlib `rigctld` is a well-documented open-source interface but its TCP socket should remain **localhost-only**.
- USB access from Windows via Ubuntu WSL is not automatic. Native Raspberry Pi OS and verified supported USB drivers are preferred for real RF audio reception. Antenna position and device calibration affect reception.
- Radio monitoring and recording rules vary by jurisdiction and service. US amateur **transmission** requires operator privileges and complying with 47 CFR Part 97. OpenRF must not infer that permission exists from the presence of a receiver.

## References / license review

- Osmocom RTL-SDR `rtl_fm` manual: https://github.com/osmocom/rtl-sdr/blob/master/debian/rtl_fm.1
- Hamlib `rigctld` manual: https://hamlib.sourceforge.net/html/rigctld.1.html
- US Amateur Radio Service regulations: https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-97
- When integrating `rtl_fm`/Hamlib binaries or code, document separately installed tools and comply with their licenses; do not silently vendor third-party binaries.

## Phase 4 — native SA818S bench foundation
See [HAM_NATIVE_BENCH.md](HAM_NATIVE_BENCH.md) for single-band reference profiles, local UART acknowledgement and receive configuration. Native audio and physical TX safety remain pending.
