# Offline translation (18G)

Hardware → Radios → Field network → Offline translation. Sixteen English–Spanish reference phrases are built in and usable without installing a model. Choose a phrase to show both languages. These original reference phrases are not a professionally reviewed emergency phrasebook; seek qualified interpretation for high-stakes communication.

## Optional translation engine

Use a separately installed, trusted Argos Translate CLI. Consult the [Argos offline preparation guide](https://argos-translate.readthedocs.io/en/latest/source/troubleshooting.html) and [CLI documentation](https://argos-translate.readthedocs.io/en/latest/source/cli.html). Example setup, performed manually while connected, using a compatible Python 3.11 environment and supported native dependencies:

```sh
python3 -m venv "$HOME/.local/share/openrf/argos-venv"
. "$HOME/.local/share/openrf/argos-venv/bin/activate"
python -m pip install argostranslate
argospm update
argospm install translate-en_es
argospm install translate-es_en
export ARGOS_MODEL_PROVIDER=OPENNMT ARGOS_CHUNK_TYPE=NONE ARGOS_DEVICE_TYPE=cpu
printf 'Hello' | argos-translate --from-lang en --to-lang es
export OPENRF_ARGOS_CLI="$HOME/.local/share/openrf/argos-venv/bin/argos-translate"
```

Install each language direction explicitly; availability depends on upstream packages and the installed engine version. The engine and models are not bundled, downloaded or installed by OpenRF. Use trusted packages; keep the environment and model cache outside the source tree. Repeat the test disconnected under the same account/environment before translating private text. Start OpenRF from a shell with the configured executable path. The engine check confirms only that an executable exists, not model availability, inference quality or disconnected behavior. The UI offers twelve language codes, not twelve guaranteed installed languages or all possible directions.

Choose source and target, enter or paste text (up to 2,000 characters), or explicitly copy a reviewed English transcription from the adjacent speech panel. Review the text and authorize local processing before pressing Translate locally. Changes invalidate consent and prior results. Machine output is for review only, with optional large-text display and manual selection/copy. There is no direct integration with message delivery or two-way spoken conversation. Non-English speech recognition and translated text-to-speech remain outstanding.

OpenRF passes text on stdin to the configured executable without a shell or text in command-line arguments; it requests the local OPENNMT provider, no sentence splitting, CPU and limited threads. No cloud fallback, model package management, or network client is invoked by OpenRF. A trusted native executable and its dependencies are not sandboxed; actual offline inference and resource use must be checked on the target. One translation runs at a time, with a 60-second subprocess timeout and a 24,000-byte output read limit (trusted subprocess may write more to private temporary storage before exit). Results and input are not persisted by OpenRF; temporary output is discarded after processing. Engine logs or OS swap are outside this guarantee. Leaving the workspace/hiding the page or Clear discards displayed text; it does not cancel a submitted backend job. Normal authenticated loopback API restrictions apply. Guest services unchanged. Never rely on unvalidated translations for medical, emergency, legal or navigation decisions.
