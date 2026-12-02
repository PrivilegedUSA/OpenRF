# Phase 4: native analog FM radio bench driver

Reference hardware: NiceRF SA818S, separate VHF and UHF versions (not one dual-band module). This is a prototype choice, not a finalized production BOM. A dedicated controller with independent hardware TX inhibit and watchdog is still required for actual transmission. No transmitter control, audio output, or browser mutation API is included. Existing external-radio receive and bench paths are unchanged.

References: [NiceRF SA818S product and downloads](https://www.nicerf.com/walkie-talkie-module/1w-embedded-walkie-talkie-module-sa818s.html), [SA818S protocol Rev 1.7](https://www.nicerf.com/upload/20250814/d374728c4b5426c63631449da8745cc6.pdf), [programming reference](https://github.com/0x9900/SA818/blob/main/sa818.py). The implementation is original, with no third-party code vendored.

## Safe bench workflow

Use a qualified electronics bench and verify the exact module revision and logic levels. Use a regulated supply rated for the module, suitable decoupling, and a correctly rated 50-ohm dummy load. Hardwire and independently verify receive-only PTT state according to the datasheet; no software-controlled PTT, DTR or RTS wires may be connected to the module. Leave microphone path disconnected. Verify no RF output during startup, reset and UART connection using suitable instruments. Software cannot verify this physical inhibit. Do not connect the radio to an antenna for this test. Never use a USB adapter meant for another radio without checking voltage and pinout. Do not connect a bare module directly to Raspberry Pi power or GPIO without a reviewed interface design.

From the OpenRF source directory:

```
python3 -m openrf.ham_native list
python3 -m openrf.ham_native tune --port /dev/ttyUSB0 --profile sa818s-vhf --frequency-hz 146525000
```

The second command is a dry run. No port opens. The frequency is an example on the 12.5 kHz grid, not a detected signal or transmission authorization. Supported prototype ranges deliberately restrict configuration to US amateur bands (144–148 MHz or 420–450 MHz, upper endpoint excluded); local band plans and operator privileges still matter. Both RX and TX frequency fields are set identically because the module protocol requires both; physical TX inhibit remains mandatory. No repeater offset or tone control yet.

For hardware bench use only, install optional `sudo apt install python3-serial`. After physically verifying the above conditions, use `probe` with the explicitly selected UART, `--execute --confirm-physical-rx-inhibit`. The `tune` command uses the same flags. A successful response is an acknowledgement, not proof of frequency accuracy, RF reception, module identity or safe PTT. No automatic retries, raw commands or GPIO control. Opening a UART may toggle modem-control lines despite software configuration; never wire them to PTT. WSL may require USB passthrough. Stop on timeout, rejection or disconnection; settings may have changed if the reply was lost.

## Production follow-up

Design the controller, TX hardware lock and independent time-out, conditioned microphone/codec, speaker amplifier, RF filters and shielding, dedicated antenna path, power and thermal design. Validate against the module variant and US amateur emission rules with test instruments. Native audio is not wired to the existing USB capture path yet. A single-band reference is not a final dual-band selection. Keep the external Baofeng/AIOC/DigiRig path separate.
