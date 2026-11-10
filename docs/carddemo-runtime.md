# CardDemo GnuCOBOL batch characterization

This increment executes the unchanged, hash-locked `CBTRN02C` and `CBACT04C`
programs on synthetic records. The tests are characterization checks: a passing
test can document defective source behavior. It is not evidence that a banking
control succeeds.

## Run

Use Python 3.10+ and GnuCOBOL (`gnucobol3` on Ubuntu). Acquire the locked source
as described in [the ontology guide](carddemo-ontology.md), then run:

```sh
python3 runtime/carddemo/run.py --source .carddemo \
  --work .runtime-carddemo --report .runtime-carddemo/report.json
```

The work directory must be new or empty. Each case has its own indexed and
sequential files. Keep or move the previous evidence before starting another
run. A missing compiler is a failure with an explicit message; it is never
counted as a skipped or passed runtime test.

The [runtime workflow](../.github/workflows/carddemo-runtime.yml) installs
GnuCOBOL on Ubuntu 24.04, verifies the 101 locked source files and executes the
suite. Its evidence artifact includes compiler/version/build information,
source/harness hashes, process output, return codes and record snapshots.
An installed workflow alone is not execution evidence.

## Observed execution

[Run 42855601669](https://github.com/AlbertoVari/Name-of-the-rose/actions/runs/42855601669)
executed **20/20 passing characterization scenarios** on Ubuntu 24.04 with
GnuCOBOL 3.1.2.0 and its BDB indexed-file backend. The exact tested toolkit
commit, program/harness hashes, case results and original report digest are
preserved in [the evidence summary](carddemo-runtime-evidence.json). The
workflow's downloadable artifact contains the full report and process snapshots.

| Observation | Actual synthetic result | Meaning |
| --- | --- | --- |
| Final-account interest | A 100.00 category balance at rate 12 produces a 1.00 system transaction, but account balance stays 100.00 and cycle totals stay unchanged | The apparent EOF update is not reached on ordinary completion |
| Two-account interest | First account becomes 101.00 and cycles reset; final account stays 200.00 although a 2.00 transaction is emitted | Account-key changes update the previous account; final account is omitted |
| Posting replay | Two runs of the same 25.00 daily transaction leave balance 150.00 and category balance 50.00, with one transaction in rebuilt output | The operation is not idempotent in this runtime; OUTPUT mode replaces prior transaction output |
| Duplicate within one batch | Second 25.00 record fails at transaction WRITE; balance is already 150.00 and category balance 50.00, with one transaction | Earlier indexed writes survive this marked process-abort path; no atomic posting guarantee |
| Pre-existing transaction output | Seeded transaction disappears when posting opens output; only the new transaction remains | OUTPUT initialization is materially different from appending to a transaction master |

These are observed source defects/risks in the tested runtime, not successful
banking controls. The corresponding ontology rules/actions were corrected.
No fix has been applied to the upstream programs, and no IBM/VSAM parity claim
is made. Fractional interest, default-rate lookup, rejection codes, signed
amounts and empty-input behavior are also recorded in the evidence summary.

## Test boundary

- Both upstream programs and their copybooks remain byte-for-byte unchanged.
  The runner verifies the lock before compilation and after execution.
- `io.cob` seeds/dumps synthetic records using the upstream copybooks. It does
  not calculate posting or interest results. Python compares explicit expected
  observations; it does not replace the business logic.
- `interest-driver.cob` supplies the program's linkage parameter block.
- `abend.cob` replaces only the IBM Language Environment `CEE3ABD` routine with
  a marked process exit of 12. It does not emulate z/OS abend, rollback or recovery.
- Indexed/sequential files use the installed GnuCOBOL backend. They are not
  IBM VSAM datasets; no CICS, JCL scheduler, live customer data or external
  financial/regulatory actions execute.

## Scenarios

There are 20 execution scenarios: 13 posting and seven interest cases.

| Group | Cases | Evidence sought |
| --- | --- | --- |
| Posting amounts | Positive, negative, zero, existing category | Signed account/cycle effects and create-versus-update balance path |
| Posting guards | Equality/over-limit, expiry overwrite, missing reference/account | Actual comparison and rejection codes |
| Posting boundary | Empty input, replay, in-batch duplicate, pre-existing output | Output initialization, repeated balance effects and whether earlier writes survive a late transaction-write failure |
| Interest rates | Normal/default, fractional, zero, missing default | Rate selection, receiving-field precision and failure exit |
| Interest boundaries | Empty input, final account, two accounts | Whether account balance/cycle updates occur at an account boundary and at EOF |

Expected values characterize the pinned source, including defective behavior.
Outcomes above come from the preserved execution report, not just the case
catalogue. A future source fix must explicitly revise these expectations.

## Remaining gates

This suite does not test CICS bill-payment/online-entry behavior, concurrent IDs,
injected account-REWRITE failure, crashes, restart recovery, IBM runtime parity,
live Copilot usability or bank-domain/compliance acceptance. The source code is
characterized without applying fixes to the upstream application.

Compiler options and DD mapping follow the
[GnuCOBOL manual](https://gnucobol.sourceforge.io/doc/gnucobol.html) and
[programmer's guide](https://gnucobol.sourceforge.io/HTML/gnucobpg.html).
