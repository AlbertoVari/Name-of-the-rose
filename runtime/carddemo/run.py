#!/usr/bin/env python3
"""Execute unchanged, hash-locked CardDemo batch programs with synthetic data.

The COBOL I/O helper only seeds/dumps records. All asserted banking behavior
comes from compiled CBTRN02C/CBACT04C, never a Python reimplementation.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from rose.extract import blob_sha, digest, verify_source
from rose.model import read_json

HERE = Path(__file__).resolve().parent
ACCOUNT = "00000000001"
CARD = "9900000000000001"
TXID = "0000000000000001"
DATE = "2026-11-10 12:00:00.000000"


def account(key=ACCOUNT, balance="100", limit="10000", credit="20", debit="-10", expiry="2099-12-31", group="GROUP1"):
    return "|".join(("A", key, balance, limit, credit, debit, expiry, group))


def reference(card=CARD, key=ACCOUNT):
    return f"X|{card}|000000001|{key}"


def daily(amount="25", card=CARD, txid=TXID):
    return f"D|{txid}|{card}|{amount}|01|0001|{DATE}"


def money(value):
    return format(Decimal(value), ".2f")


def state(balance="100", credit="20", debit="-10"):
    return {"balance": money(balance), "cycle_credit": money(credit), "cycle_debit": money(debit)}


def cases():
    """Explicit characterization expectations, including source defects."""
    result = []
    def post(name, fixture, accounts, balances=None, amounts=(), rejection=None, codes=(0,), rules=()):
        result.append({"id": name, "program": "posting", "fixture": fixture,
          "return_codes": list(codes), "rules": ["carddemo.rule." + x for x in rules],
          "expected": {"accounts": accounts, "balances": balances or {},
                       "amounts": [money(x) for x in amounts], "reject_codes": [] if rejection is None else [rejection]}})
    base = [account(), reference()]
    post("posting-positive", base + [daily()], {ACCOUNT: state("125", "45", "-10")},
         {ACCOUNT + "|01|0001": "25.00"}, ("25",), rules=("signed_balance", "category_update"))
    post("posting-negative", base + [daily("-25")], {ACCOUNT: state("75", "20", "-35")},
         {ACCOUNT + "|01|0001": "-25.00"}, ("-25",), rules=("signed_balance",))
    post("posting-zero", base + [daily("0")], {ACCOUNT: state()},
         {ACCOUNT + "|01|0001": "0.00"}, ("0",), rules=("signed_balance",))
    post("posting-existing-category", base + [f"B|{ACCOUNT}|01|0001|7", daily()],
         {ACCOUNT: state("125", "45", "-10")}, {ACCOUNT + "|01|0001": "32.00"}, ("25",), rules=("category_update",))
    post("posting-limit-equality", [account(limit="55"), reference(), daily()],
         {ACCOUNT: state("125", "45", "-10")}, {ACCOUNT + "|01|0001": "25.00"}, ("25",), rules=("credit_limit",))
    post("posting-over-limit", [account(limit="54"), reference(), daily()],
         {ACCOUNT: state()}, rejection=102, codes=(4,), rules=("credit_limit", "reject_record"))
    post("posting-expiry-overwrites-limit", [account(limit="1", expiry="2020-01-01"), reference(), daily()],
         {ACCOUNT: state()}, rejection=103, codes=(4,), rules=("expiry",))
    post("posting-missing-xref", [account(), daily()], {ACCOUNT: state()},
         rejection=100, codes=(4,), rules=("xref_missing",))
    post("posting-missing-account", [reference(), daily()], {}, rejection=101, codes=(4,), rules=("account_missing",))
    post("posting-empty-input", base, {ACCOUNT: state()}, rules=("posting_gate",))
    post("posting-replay-reapplies", base + [daily()], {ACCOUNT: state("150", "70", "-10")},
         {ACCOUNT + "|01|0001": "50.00"}, ("25",), codes=(0, 0), rules=("posting_order", "signed_balance"))
    post("posting-duplicate-in-batch-partial-writes", base + [daily(), daily()],
         {ACCOUNT: state("150", "70", "-10")}, {ACCOUNT + "|01|0001": "50.00"}, ("25",),
         codes=(12,), rules=("posting_order", "signed_balance"))
    post("posting-replaces-existing-output", base + [f"T|0000000000000999|{CARD}|7|01|0001", daily()],
         {ACCOUNT: state("125", "45", "-10")}, {ACCOUNT + "|01|0001": "25.00"}, ("25",), rules=("posting_order",))

    def interest(name, fixture, accounts, amounts=(), codes=(0,), rules=()):
        result.append({"id": name, "program": "interest", "fixture": fixture,
          "return_codes": list(codes), "rules": ["carddemo.rule." + x for x in rules],
          "expected": {"accounts": accounts, "amounts": [money(x) for x in amounts], "reject_codes": []}})
    principal = f"B|{ACCOUNT}|01|0001|100"
    rate = "R|GROUP1|01|0001|12"
    interest("interest-final-account-not-updated", base + [principal, rate], {ACCOUNT: state()}, ("1",),
             rules=("monthly_interest", "interest_account", "interest_output"))
    interest("interest-default-rate", base + [principal, "R|DEFAULT|01|0001|12"], {ACCOUNT: state()}, ("1",), rules=("rate_fallback",))
    interest("interest-fraction-truncation", base + [f"B|{ACCOUNT}|01|0001|100.99", "R|GROUP1|01|0001|1"],
             {ACCOUNT: state()}, ("0.08",), rules=("monthly_interest",))
    interest("interest-zero-rate", base + [principal, "R|GROUP1|01|0001|0"], {ACCOUNT: state()}, rules=("monthly_interest",))
    interest("interest-missing-default-rate", base + [principal], {ACCOUNT: state()}, codes=(12,), rules=("rate_fallback",))
    interest("interest-empty-input", base + [rate], {ACCOUNT: state()}, rules=("interest_account",))
    second = "00000000002"
    interest("interest-account-boundary-only", base + [account(second, "200"), reference("9900000000000002", second),
             principal, f"B|{second}|01|0001|200", rate],
             {ACCOUNT: state("101", "0", "0"), second: state("200")}, ("1", "2"), rules=("interest_account",))
    return result


def execute(command, *, cwd, env=None, expected=None):
    result = subprocess.run([str(x) for x in command], cwd=cwd, env=env,
                            capture_output=True, text=True, timeout=30)
    if expected is not None and result.returncode != expected:
        raise AssertionError(f"{Path(command[0]).name}: expected return {expected}, got {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result


def compile_programs(source, binaries, compiler):
    binaries.mkdir(parents=True, exist_ok=True)
    # Match each original program's XREF key contract. Interest declares an
    # alternate account key; posting declares only the primary card key.
    helper = (HERE / "io.cob").read_text()
    (binaries / "io-posting.cob").write_text(helper.replace("        alternate record key reference-account\n", ""))
    (binaries / "io-interest.cob").write_text(helper)
    commands = [
        [compiler, "-x", "-free", "-std=ibm", "-fpretty-display", "-I", source / "app/cpy", "-o", binaries / "io-posting", binaries / "io-posting.cob"],
        [compiler, "-x", "-free", "-std=ibm", "-fpretty-display", "-I", source / "app/cpy", "-o", binaries / "io-interest", binaries / "io-interest.cob"],
        [compiler, "-x", "-fixed", "-std=ibm", "-I", source / "app/cpy", "-o", binaries / "posting", source / "app/cbl/CBTRN02C.cbl"],
        [compiler, "-m", "-fixed", "-std=ibm", "-I", source / "app/cpy", "-o", binaries / "CBACT04C.so", source / "app/cbl/CBACT04C.cbl"],
        [compiler, "-x", "-free", "-std=ibm", "-o", binaries / "interest", HERE / "interest-driver.cob"],
        [compiler, "-m", "-free", "-std=ibm", "-o", binaries / "CEE3ABD.so", HERE / "abend.cob"],
    ]
    log = []
    for cmd in commands:
        r = execute(cmd, cwd=binaries, expected=0)
        log.append({"command": [str(x) for x in cmd], "stdout": r.stdout, "stderr": r.stderr})
    return log


def snapshot(text):
    result = {"accounts": {}, "balances": {}, "transactions": [], "reject_codes": []}
    for row in text.splitlines():
        parts = [p.strip() for p in row.split("|")]
        if parts[0] == "A":
            result["accounts"][parts[1]] = state(*parts[2:5])
        elif parts[0] == "B":
            result["balances"]["|".join(parts[1:4])] = money(parts[4])
        elif parts[0] == "T":
            result["transactions"].append({"id": parts[1], "amount": money(parts[2]),
                                           "type": parts[3], "category": parts[4], "source": parts[5]})
        elif parts[0] == "J":
            result["reject_codes"].append(int(parts[1]))
        elif parts[0]:
            raise AssertionError("Unexpected I/O-helper output: " + row)
    result["amounts"] = [r["amount"] for r in result["transactions"]]
    return result


def run_case(case, work, binaries):
    folder = work / case["id"]
    folder.mkdir()  # Refuse to reuse old indexed files or observations.
    fixture = folder / "fixtures.txt"
    fixture.write_text("\n".join(case["fixture"]) + "\n", encoding="ascii")
    env = os.environ.copy()
    # Make test file mappings independent of inherited DD/runtime settings.
    for name in list(env):
        if name.startswith(("DD_", "dd_", "COB_")):
            del env[name]
    names = {"ACCTFILE": "accounts", "XREFFILE": "xref", "TCATBALF": "balances",
             "DISCGRP": "rates", "TRANFILE": "transactions", "DALYTRAN": "daily",
             "DALYREJS": "rejects", "SYSTRAN": "system", "TRANSACT": "system"}
    env.update({"DD_" + name: str(folder / filename) for name, filename in names.items()})
    env.update(DD_FIXTURES=str(fixture), COB_LIBRARY_PATH=str(binaries))
    helper = binaries / ("io-" + case["program"])
    seed = execute([helper, "seed"], cwd=folder, env=env, expected=0)
    (folder / "seed.log").write_text(seed.stdout + seed.stderr)
    runs = []
    for n, code in enumerate(case["return_codes"], 1):
        r = execute([binaries / case["program"]], cwd=folder, env=env)
        runs.append({"returncode": r.returncode, "stdout": r.stdout, "stderr": r.stderr})
        (folder / f"run-{n}.log").write_text(r.stdout + r.stderr)
        if r.returncode != code:
            raise AssertionError(f"Expected process return {code}, got {r.returncode}\n{r.stdout}\n{r.stderr}")
        if code == 12 and "HARNESS-ABEND|CEE3ABD|" not in r.stdout:
            raise AssertionError("Failure case must reach the explicit CEE3ABD exit adapter")
    dump = execute([helper, "dump-post" if case["program"] == "posting" else "dump-interest"],
                   cwd=folder, env=env, expected=0)
    (folder / "snapshot.txt").write_text(dump.stdout)
    observed = snapshot(dump.stdout)
    for key, expected in case["expected"].items():
        if observed[key] != expected:
            raise AssertionError(f"{key}: expected {expected!r}, observed {observed[key]!r}")
    if case["program"] == "interest":
        for transaction in observed["transactions"]:
            if (transaction["type"], transaction["category"], transaction["source"]) != ("01", "0005", "System"):
                raise AssertionError("Unexpected interest transaction codes/source")
    if case["id"] == "posting-duplicate-in-batch-partial-writes" and "ERROR WRITING TO TRANSACTION FILE" not in runs[-1]["stdout"]:
        raise AssertionError("In-batch duplicate must fail at transaction write, after preceding updates")
    return {"id": case["id"], "program": case["program"], "status": "passed", "rule_ids": case["rules"],
            "expected_return_codes": case["return_codes"], "process_runs": runs, "observed": observed}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True, help="new empty directory for binaries and synthetic case files")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--cobc", default="cobc")
    args = parser.parse_args(argv)
    if args.report.exists():
        parser.error("Report already exists; preserve previous evidence and choose a new path")
    report = {"kind": "executed-gnucobol-carddemo-batch-characterization", "schema_version": "1.0",
              "generated_at": datetime.now(timezone.utc).isoformat(), "cases": [],
              "status": "failed", "limitations": [
                "GNU/Linux GnuCOBOL indexed/sequential file behavior, not IBM VSAM, CICS or z/OS execution.",
                "Original CBTRN02C/CBACT04C and copybook bytes are unchanged and verified against the source lock.",
                "Authored I/O fixture helper and linkage driver; CEE3ABD is replaced only by a marked process-exit adapter.",
                "No concurrent access, account-rewrite fault injection, crash recovery, live Copilot or bank compliance acceptance tested.",
                "Known source defects are characterization expectations, not successful banking controls."]}
    try:
        source, work = args.source.resolve(), args.work.resolve()
        if work.exists() and any(work.iterdir()):
            raise ValueError("Work directory must be new or empty")
        work.mkdir(parents=True, exist_ok=True)
        compiler = shutil.which(args.cobc)
        if compiler is None:
            raise ValueError("GnuCOBOL compiler unavailable: install gnucobol3; no runtime tests were executed")
        lock = read_json(ROOT / "source-lock-carddemo.json")
        contents = verify_source(lock, source)
        report["source"] = {"repository": lock["repository"], "commit": lock["commit"]}
        report["verified_source_files"] = len(contents)
        report["tested_program_hashes"] = {p: {"sha256": digest(contents[p]), "git_blob_sha": blob_sha(contents[p])}
                                            for p in ("app/cbl/CBTRN02C.cbl", "app/cbl/CBACT04C.cbl")}
        report["harness_hashes"] = {p.name: digest(p.read_bytes()) for p in sorted(HERE.glob("*")) if p.is_file()}
        report["environment"] = {"system": platform.platform(),
            "compiler": execute([compiler, "--version"], cwd=work, expected=0).stdout,
            "compiler_info": execute([compiler, "--info"], cwd=work, expected=0).stdout}
        report["compilation"] = compile_programs(source, work / "bin", compiler)
        all_cases = cases()
        for case in all_cases:
            try:
                result = run_case(case, work, work / "bin")
            except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as exc:
                result = {"id": case["id"], "program": case["program"], "status": "failed", "error": str(exc)}
            report["cases"].append(result)
            print(f"{result['status'].upper()}: {case['id']}")
            if result["status"] == "failed":
                print(result["error"])
        report["passed"] = sum(c["status"] == "passed" for c in report["cases"])
        report["total"] = len(all_cases)
        report["status"] = "passed" if report["passed"] == report["total"] else "failed"
        # Refuse to report success if tested source was edited during compilation/execution.
        verify_source(lock, source)
    except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as exc:
        report["status"] = "failed"
        report["error"] = str(exc)
        print("RUNTIME ERROR: " + str(exc), file=sys.stderr)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Runtime characterization: {report.get('passed', 0)}/{report.get('total', 0)} passed; {args.report}")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
