# Ham exam and Morse study (17G)

Open **Ham Radio → Exam & Morse**. Everything here runs in the browser offline; no transmitter, microphone, account or network connection is used. The three classes each include six original examples (not official questions). Start practice, answer each question and review the correct answer. Counters combine all practice sources; export JSON to save them and restore explicitly later. Counters and imported questions are in memory until reload; only counters are exported, not the question text. Exported files are unencrypted and outside automatic database backups.

## Optional public-domain question pools

NCVEC Question Pool Committee publishes the official pools and errata. Current known dates (checked December 2026):

- Technician: July 1, 2026 – June 30, 2030 ([NCVEC](https://www.ncvec.org/index.php/2026-2030-technician-question-pool)).
- General: July 1, 2023 – June 30, 2027 ([NCVEC](https://ncvec.org/index.php/2023-2027-general-question-pool-release)).
- Amateur Extra: July 1, 2024 – June 30, 2028 ([NCVEC](https://www.ncvec.org/index.php/2024-2028-extra-class-question-pool-release)).
- Check the [ARRL pool index](https://www.arrl.org/question-pools) and [withdrawn questions](https://www.arrl.org/withdrawn-questions) before importing.

The release does not redistribute the full official pools: direct source file retrieval was unavailable in the build environment. Download the appropriate official document separately when online. Copy only the question section as plain text, retaining each header, answer key, options and separator. Select the corresponding class and paste into Import official pool text. The importer accepts bounded text, with headers such as `T1A01 (A) [97.1]`, option lines `A. …` through `D. …`, and `~~` separators. It rejects malformed recognized questions, duplicate IDs and mixed classes. It skips detected diagram questions and deleted entries; other figure references may need manual exclusion. Check that imported counts and wording match your source; this is not an authenticated or comprehensive NCVEC document parser. Imported practice selects one question from each available group, up to the exam length, but does not certify official blueprint, coverage, current errata or exam readiness. Actual Technician and General exams have 35 questions; Extra has 50. The app does not administer a licensing exam.

## Morse

Choose 5–30 WPM, enter up to 40 letters/digits/spaces, or use a five-character random listening challenge. The tone is a local 600 Hz oscillator with standard 1/3/7-unit timing, not RF. Audio is explicitly started, bounded to two minutes, and canceled on workspace departure. A reference alphabet is available. Actual speaker volume/latency and system-level emergency audio priority need physical validation. This is listening practice, not microphone/keyer decoding.

## Offline fundamentals

Ohm's law: V = I × R. Power for a resistive load: P = V × I = V²/R. Approximate free-space wavelength in meters is 300 divided by frequency in MHz. Power ratio in dB is 10 × log10(P2/P1). SWR and matching do not establish safe or lawful operation. Review the correct current license privileges and band plan before any transmission; the app does not authorize transmission. See [operating console](HAM_OPERATING.md) and [Field Toolkit](FIELD_TOOLKIT.md).
