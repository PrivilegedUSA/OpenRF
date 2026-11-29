# Coverage distribution (Phase 6)

No public hosting is configured by this release. Only public provider-modeled FCC BDC H3 coverage is in scope; not the licensed Broadband Serviceable Location Fabric, private logs or credentials. FCC instructions: https://help.bdc.fcc.gov/hc/en-us/articles/43909220634651-How-to-Download-Mobile-Broadband-Coverage-Data-from-the-FCC-s-National-Broadband-Map-Step-by-Step-Instructions . 47 CFR 1.7006(e) calls for public release of provider-specific mobile deployment data. Public access does not itself establish redistribution terms for all provider-submitted materials. Confirm the applicable FCC API/download terms and written permission if needed before public distribution. Do not represent modeled data as actual reception or FCC endorsement.

## 1. Prepare locally

After the current nationwide compilation finishes (or using a separate checkout), run in Ubuntu:

```bash
cd /mnt/c/projects/OpenRF && mountpoint -q /mnt/e && /usr/bin/python3 -m openrf.coverage_distribution prepare --folder /mnt/e/OpenRF-data/fcc-coverage --output /mnt/e/OpenRF-data/fcc-distribution-pilot --state 32
```

Repeat `--state` to select multiple states, or omit it to package all active standalone packs. Use a fresh output directory for each release. Active packs only; an absent/inactive state is skipped and the actual catalog count is printed. Packaging reads and checks the database, creates a deterministic gzip object (no original filename or timestamp in gzip header), records compressed and installed byte counts and SHA-256 hashes, and writes a local draft. Source packs and compiler journals are not modified. California's original-backed standalone pack can be packaged; original metadata remains embedded in the database, so inspect provenance before release. Do not share the entire local data directory. Packaging can compete for disk I/O; waiting for compilation is recommended. Rerunning can reuse identical immutable objects but currently recompresses each selected state. No automatic publication.

## 2. Approve after rights review

Only after confirming distribution rights, review the draft and check that it contains the expected states, providers and dates. Approve it locally:

```bash
python3 -m openrf.coverage_distribution approve --output /mnt/e/OpenRF-data/fcc-distribution-pilot --rights-confirmed
```

This checks the compressed artifacts and produces `catalog.json`. It does not upload anything. The flag is an operator attestation, not independent legal verification. Do not use it to bypass unresolved permissions.

## 3. Upload to R2

Create a dedicated **private** R2 bucket (suggested name `openrf-coverage`); do not make unrelated backups or credentials public. Configure AWS CLI with a bucket-scoped object read/write token using `aws configure --profile openrf-coverage`, region `auto`. Never put secrets in source or in the catalog. Official documentation: https://developers.cloudflare.com/r2/get-started/cli/ and https://developers.cloudflare.com/r2/buckets/public-buckets/ .

Use the following command (replace the account ID with your actual 32-character account ID). It defaults to dry run; add `--execute` only when ready and authorized. It validates each object, uploads only referenced objects (not other local files), then uploads the catalog last. No deletion. Interrupted uploads can be retried; AWS CLI manages multipart transfers. Keep immutable objects referenced by older catalogs available while those catalogs are in use.

```bash
python3 -m openrf.coverage_distribution upload --output /mnt/e/OpenRF-data/fcc-distribution-pilot --account YOUR_ACCOUNT_ID --bucket openrf-coverage --profile openrf-coverage
```

After rights approval, upload and verification, configure a production public custom domain (proposed `coverage.openrf.app`, not provisioned by OpenRF). Object paths under `/coverage/objects/<compressed-sha256>/fcc-XX-shared.sqlite3.gz`; catalog under `/coverage/catalog.json`. Serve gzip files as `application/gzip`, **without** Content-Encoding gzip or transparent decompression, and support byte ranges. Objects are immutable and cacheable; catalog should revalidate (configure cache bypass if necessary). Test actual HTTPS range requests and integrity before advertising the catalog. R2 may incur storage and request charges. No automatic bucket creation, DNS changes or public publishing.

## 4. Configure the client explicitly

After verifying the hosted catalog, fetch it from the trusted HTTPS base (replace the example domain with the actual configured one):

```bash
mkdir -p "$HOME/.local/share/openrf"
python3 -m openrf.coverage_distribution fetch-catalog --base-url https://coverage.openrf.app/coverage --output "$HOME/.local/share/openrf/coverage-catalog.json"
export OPENRF_COVERAGE_CATALOG="$HOME/.local/share/openrf/coverage-catalog.json"
export OPENRF_COVERAGE_BASE_URL=https://coverage.openrf.app/coverage/objects
python3 -m openrf
```

The catalog fetch is explicit, validates the schema and saves atomically. It uses normal HTTPS trust, no redirects; it is not signed and should only be fetched from an operator-trusted domain. No remote default bundled yet. Rerun fetch to refresh. Existing raw transport catalogs remain compatible. The coverage manager shows installed and transfer sizes separately; gzip staging needs space for both the compressed and unpacked database. Partial downloads are retained; unpacking restarts after an interruption. Both hashes, exact unpacked size, state metadata and SQLite validation are checked before installation. No existing database format or compiler change. Test on an isolated coverage folder before enabling the production endpoint. No live R2 or full-sized pack tests performed in this release.

## 5. Signed catalogs and endpoint audit (v0.2.248)

OpenSSL is required for signing and verifying signed catalogs. Generate keys once outside the repository, compiler workspace, R2 and application bundles. Distribute the public key independently through a trusted channel. Example commands from the installable project directory (WSL/Linux):

```bash
umask 077
mkdir -p "$HOME/.config/openrf/coverage-keys"
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out "$HOME/.config/openrf/coverage-keys/private.pem"
openssl pkey -in "$HOME/.config/openrf/coverage-keys/private.pem" -pubout -out "$HOME/.config/openrf/coverage-keys/public.pem"
python3 -m openrf.coverage_distribution sign --output /path/to/distribution --private-key "$HOME/.config/openrf/coverage-keys/private.pem" --public-key "$HOME/.config/openrf/coverage-keys/public.pem"
export OPENRF_COVERAGE_PUBLIC_KEY="$HOME/.config/openrf/coverage-keys/public.pem"
```

After `approve`, `sign` wraps the exact catalog bytes and SHA-256 OpenSSL signature in one atomic JSON envelope. It verifies the signature against the specified public key before replacing the approved catalog. The existing `upload` command accepts the signed envelope with the pinned key environment variable set; objects are uploaded before the catalog. No signing key is uploaded. Signed catalog fetch and every client catalog read verify the signature before using offers. A pinned key rejects unsigned published catalogs; local compiler drafts remain informational. Without a pin, legacy unsigned catalogs remain supported and are labeled unsigned. Signed catalogs without a pin are rejected. Do not use unsigned legacy mode for a public release. There is no bundled production key or endpoint, automatic refresh, key rotation, expiration or cryptographic rollback protection yet.

After publishing, fetch the public catalog as above, then verify the exact advertised object paths (replace host and local path):

```bash
python3 -m openrf.coverage_distribution audit --base-url https://coverage.openrf.app/coverage --catalog "$HOME/.local/share/openrf/coverage-catalog.json"
```

This tests first and last byte range responses and object lengths. Add `--full` to stream and hash every complete wire object; this consumes the full transfer bandwidth but requires no local artifact storage. It verifies transport only; the downloader separately validates expanded database hashes, SQLite integrity and metadata before installation. No live R2 endpoint or nationwide pack is required for fixture tests.
