# Offline speech recognition (18E)

Experimental English transcription in Hardware → Radios → Field network → Offline speech recognition. No always-listening mode, automatic command execution, cloud speech API, guest access or automatic installation. In 18F an explicit [reviewed command workflow](VOICE_COMMANDS.md) was added. End voice/video calls before using this tool. Use only your own or authorized audio.

## Optional local setup

Install a trusted compatible [whisper.cpp](https://github.com/ggml-org/whisper.cpp) build on the Linux device following its upstream instructions. Obtain a compatible English model separately (e.g. tiny.en or base.en GGML); verify provenance, licensing and checksums as applicable. No binary/model is included or downloaded by OpenRF. Keep these external files outside managed source and Git. Start OpenRF from the same shell with absolute Linux paths, substituting the actual paths:

```bash
export OPENRF_WHISPER_CLI="$HOME/whisper.cpp/build/bin/whisper-cli"
export OPENRF_WHISPER_MODEL="$HOME/whisper.cpp/models/ggml-tiny.en.bin"
python3 -m openrf
```

The local administrator controls both paths. The configured executable is trusted native code, not sandboxed by OpenRF. Do not point it at untrusted programs; use OS network isolation if a separately installed executable requires enforceable network denial. Upstream [CLI options](https://github.com/ggml-org/whisper.cpp/tree/master/examples/cli) describe the supported interface. OpenRF requests CPU-only English processing with two threads, no timestamps and text output. Configuration detection does not validate the model or executable version. Test disconnected operation yourself before field use.

## Workflow and boundaries

Check local engine, authorize microphone access, start and stop a short recording (maximum 12 seconds), then select Transcribe sample. Compatible secure browser context, microphone and Web Audio support required. Capture uses a bounded ScriptProcessor buffer (deprecated browser API; AudioWorklet migration pending), mono PCM16 conversion at 16 kHz. No automatic sending or saving. The sample travels to the authenticated loopback backend as bounded base64 JSON. Review the returned text, then copy it manually if appropriate. Discard & clear or leave/hide the workspace to release capture and clear the displayed data; if inference has already been submitted it may continue until completion or 90-second subprocess timeout. One inference at a time, no queued jobs. Backend uses a private temporary directory for WAV and text files and cleans it on normal completion/failure; abnormal process termination can leave temporary files, and deletion is not secure erasure. Files may touch disk or swap. No transcript history or database changes. No model or audio information is exposed to hotspot guests. Local model may hallucinate, especially with noise/silence; do not treat results as commands or authoritative emergency messages.

Real inference, microphone hardware, disconnected operation, Raspberry Pi timing and memory use, and native speech output, physical command/TTS workflow and translation integration remain unvalidated. Test with a small model first. Browser capture and inference fixture tests are not accuracy benchmarks.
