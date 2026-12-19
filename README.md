# Lintel E4 trial 18 evidence

This repository publishes one narrow, reproducible Lintel finding and an AER-1 receipt for its offline verification. The receipt ID is `58d7feed-2894-4b65-a7b5-d23e5abb31f8`.

Two client-visible PATCH intervals overlapped in a **scripted local** Vikunja 2.8.0 / SQLite trial. Both returned HTTP 200. The final API read and recorded SQLite field hashes agreed: client A's intended title was absent, while client B's description was present. This does not prove simultaneous backend execution, general defect prevalence, or any AI-agent interaction.

## Check the finding

From the repository root, run:

```sh
python3 scripts/e4_public_evidence.py verify
python3 scripts/e4_public_evidence.py self-test
shasum -a 256 receipts/58d7feed-2894-4b65-a7b5-d23e5abb31f8.json docs/evidence/e4-trial18.json scripts/e4_public_evidence.py
```

The expected SHA-256 digests, in that order, are:

```text
b314d5c30786d8b9af8e2091574265eee2a9365ff96dcf942cb617a0cdcae8d1
6eae78de10fa38a8266509ec909c000ad5e79e5060324ab5bf19791b9dd85743
41da15fedeef9add59591c4686cd5b3f7dd2d6ae7623964a0196431984fccd4b
```

The verifier recomputes the narrow finding from the redacted evidence and rejects four altered examples. The [AER-1 receipt](receipts/58d7feed-2894-4b65-a7b5-d23e5abb31f8.json) commits to the exact redacted evidence digest and records the offline check. Its `EXECUTED BY LINTEL` provenance refers to that check, **not** to the original scripted trial. AER-1's public [v1.6.2 kit](https://zambo.dev/aer1/corpus/v1.6.2/) checks receipt format and commitments. A verifier must also fetch the public receipt by the externally supplied ID to establish ID binding.

The raw history and SQLite truth snapshot remain private. Their SHA-256 values in the evidence are producer attestations; readers cannot establish from this release alone that the redacted observations match those source files or that the source files reflect the real world. A valid receipt binds published bytes, not the truth of an unobserved event.

## Publication check

The [commit-pinned public receipt](https://raw.githubusercontent.com/NaitikRishu/lintel-evidence/02ac118bec38d90dd0a9a42386096e80a5a9c123/receipts/58d7feed-2894-4b65-a7b5-d23e5abb31f8.json) was fetched without a credential. Its SHA-256 was `b314d5c30786d8b9af8e2091574265eee2a9365ff96dcf942cb617a0cdcae8d1`, byte-identical to this repository's receipt. On 2026-12-19, the pinned AER-1 v1.6.2 kit checked its full corpus: 144 vectors, 147 checks, evaluated-set digest `sha256:90adb2fa49d6c5552c3884b18b34f66d1a00ec31414e551c5b7357276903b05d`. Its core receipt check and version check found no failures. With the receipt ID supplied from the URL and the public record resolved, the kit's ID-binding check returned `verified-resolved` with no failures. These were producer-run checks, not an independent review of the original trial or a claim to have implemented a separate AER-1 verifier.
