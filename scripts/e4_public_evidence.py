#!/usr/bin/env python3
"""Export and check a redacted E4 trial; construct a local AER-1 candidate."""

import argparse
import base64
import copy
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

PUBLIC = Path("docs/evidence/e4-trial18.json")
PRIVATE = Path("data/tierA/e4/m1sixv1e4c")
STEPS = ("read_a", "read_b", "patch_a", "patch_b", "final_read")
FIELDS = ("id", "title", "description")
SOURCE_HASHES = {
    "history_sha256": "b06f7288c23e44de7e1a34101126689697c5dd7ec86e075ae9df5a2e046a9d7c",
    "truth_sha256": "bf4b639bc771444d9b6e9414637778e98ea6eb614c8c31a004094c230c136edd",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def export():
    from e4_report import audit

    row = json.loads((PRIVATE / "summary.json").read_text())[17]
    require(row["index"] == 18 and row["lost_field"] and row["overlap"], "trial summary")
    events, truth = audit(row, "m1sixv1e4c")
    marker = row["marker"]
    folder = PRIVATE / marker
    cleanup = json.loads((folder / "cleanup.json").read_text())
    selected = []
    for event in events:
        if event["step"] not in STEPS:
            continue
        item = {key: event[key] for key in ("step", "kind", "monotonic_ns")}
        if "status" in event:
            item["status"] = event["status"]
        if "response_excerpt" in event:
            item["field_hashes"] = json.loads(event["response_excerpt"])
        selected.append(item)
    evidence = {
        "schema_version": "1",
        "claim_scope": "local scripted Vikunja 2.8.0 SQLite trial; client-visible intervals",
        "marker": marker,
        "source": {"history_sha256": row["history_sha256"], "truth_sha256": row["truth_sha256"]},
        "events": selected,
        "database_field_hashes": {field + "_sha256": digest(str(truth[field]).encode()) for field in FIELDS},
        "cleanup": cleanup,
    }
    verify(evidence)
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC.write_bytes(json.dumps(evidence, sort_keys=True, indent=2).encode() + b"\n")


def verify(evidence):
    require(isinstance(evidence, dict) and set(evidence) == {"schema_version", "claim_scope", "marker", "source", "events", "database_field_hashes", "cleanup"}, "evidence shape")
    require(evidence["schema_version"] == "1", "schema version")
    marker = evidence["marker"]
    require(marker == "lintel-e4-m1sixv1e4c-18", "marker")
    require(evidence["claim_scope"] == "local scripted Vikunja 2.8.0 SQLite trial; client-visible intervals", "claim scope")
    source = evidence["source"]
    require(source == SOURCE_HASHES, "source hashes")
    events = evidence["events"]
    require(isinstance(events, list) and len(events) == 10, "event count")
    pairs = {}
    for step in STEPS:
        pair = [e for e in events if e.get("step") == step]
        require(len(pair) == 2 and pair[0]["kind"] == "invoke" and pair[1]["kind"] == "ok", step + " event pair")
        require(all(isinstance(e["monotonic_ns"], int) and e["monotonic_ns"] >= 0 for e in pair), step + " clock type")
        require(pair[0]["monotonic_ns"] < pair[1]["monotonic_ns"], step + " clock")
        require(pair[1]["status"] == 200, step + " HTTP status")
        pairs[step] = pair
    require([(e["step"], e["kind"]) for e in events] == [
        ("read_a", "invoke"), ("read_a", "ok"),
        ("read_b", "invoke"), ("read_b", "ok"),
        ("patch_a", "invoke"), ("patch_b", "invoke"),
        ("patch_a", "ok"), ("patch_b", "ok"),
        ("final_read", "invoke"), ("final_read", "ok"),
    ], "event sequence")
    for event in events:
        expected = {"step", "kind", "monotonic_ns"}
        if event["kind"] == "ok":
            expected.add("status")
            if event["step"] in ("read_a", "read_b", "final_read"):
                expected.add("field_hashes")
        require(set(event) == expected, "event fields")
        if "field_hashes" in event:
            require(set(event["field_hashes"]) == {field + "_sha256" for field in FIELDS}, "read fields")
    require(pairs["read_a"][1]["monotonic_ns"] < pairs["read_b"][0]["monotonic_ns"] < pairs["read_b"][1]["monotonic_ns"] < pairs["patch_a"][0]["monotonic_ns"], "baseline order")
    require(max(pairs["patch_a"][0]["monotonic_ns"], pairs["patch_b"][0]["monotonic_ns"]) < min(pairs["patch_a"][1]["monotonic_ns"], pairs["patch_b"][1]["monotonic_ns"]), "client interval overlap")
    require(max(pairs["patch_a"][1]["monotonic_ns"], pairs["patch_b"][1]["monotonic_ns"]) < pairs["final_read"][0]["monotonic_ns"], "final read order")
    base = digest((marker + "-base").encode())
    wanted_a = digest((marker + "-A").encode())
    wanted_b = digest((marker + "-B").encode())
    truth = evidence["database_field_hashes"]
    require(set(truth) == {field + "_sha256" for field in FIELDS}, "database fields")
    for step in ("read_a", "read_b"):
        hashes = pairs[step][1]["field_hashes"]
        require(hashes["title_sha256"] == hashes["description_sha256"] == base, step + " baseline")
        require(hashes["id_sha256"] == truth["id_sha256"], step + " resource identity")
    final = pairs["final_read"][1]["field_hashes"]
    require(final == truth, "API/database field agreement")
    require(truth["title_sha256"] == base and truth["title_sha256"] != wanted_a, "lost A title")
    require(truth["description_sha256"] == wanted_b, "B description")
    require(evidence["cleanup"] == {"active_rows": 0, "task_id_sha256": truth["id_sha256"]}, "cleanup record")
    return {"finding": "client-visible overlapping PATCH pair; both HTTP 200; A title absent; B description present", "scope": evidence["claim_scope"]}


def self_test(evidence):
    verify(evidence)
    for change in (lambda x: x["events"][6].update(status=500),
                   lambda x: x["database_field_hashes"].update(description_sha256="0" * 64),
                   lambda x: x["events"][4].update(monotonic_ns=999999999),
                   lambda x: x["source"].update(truth_sha256="0" * 64)):
        altered = copy.deepcopy(evidence)
        change(altered)
        try:
            verify(altered)
        except ValueError:
            continue
        raise ValueError("negative control accepted")


def candidate(evidence):
    finding = verify(evidence)
    payload = {"receipt_schema_version": "0.4", "issuer_claims": {"provenance_class": "EXECUTED BY LINTEL"}, "inputs": {"redacted_evidence_sha256": digest(PUBLIC.read_bytes()), "source_history_sha256": evidence["source"]["history_sha256"], "source_truth_sha256": evidence["source"]["truth_sha256"]}, "outputs": finding, "limitations": "Source files are private; hash pointers and database extraction are producer attestations. This verifies the redacted logical claim, not an external agent trace or backend schedule."}
    raw = canonical(payload)
    record = {
        "id": str(uuid.uuid4()),
        "receipt_schema_version": "0.4",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "tool": {"name": "lintel.e4_public_evidence", "scope": "offline redacted evidence verification", "version": "1"},
        "provenance_class": "EXECUTED BY LINTEL",
        "canonical_bytes": base64.b64encode(raw).decode(),
        "output_hash": "sha256:" + digest(raw),
        "verification_status": "verified",
    }
    block = {key: record[key] for key in ("created_at", "id", "output_hash", "provenance_class", "receipt_schema_version", "tool")}
    record["metadata_hash"] = "sha256:" + digest(canonical(block))
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "verify", "self-test", "candidate"))
    args = parser.parse_args()
    if args.action == "export":
        export()
    evidence = json.loads(PUBLIC.read_text())
    finding = verify(evidence)
    if args.action == "self-test":
        self_test(evidence)
        print("E4 public evidence negative controls passed (4)")
    elif args.action == "candidate":
        output = Path("data/tierA/aer1/e4-trial18-candidate.json")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(json.dumps(candidate(evidence), sort_keys=True, indent=2).encode() + b"\n")
        print(output)
    else:
        print(json.dumps(finding, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError) as exc:
        print("E4 evidence verification failed:", exc, file=sys.stderr)
        sys.exit(1)
