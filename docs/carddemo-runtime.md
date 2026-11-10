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

The final-account and duplicate-replay cases deliberately test two risks from
the source review. Their observed outcomes must be taken from an actual run,
not inferred from the expected values in the case catalogue.

## Remaining gates

This suite does not test CICS bill-payment/online-entry behavior, concurrent IDs,
injected account-REWRITE failure, crashes, restart recovery, IBM runtime parity,
live Copilot usability or bank-domain/compliance acceptance. The source code is
characterized without applying fixes to the upstream application.

Compiler options and DD mapping follow the
[GnuCOBOL manual](https://gnucobol.sourceforge.io/doc/gnucobol.html) and
[programmer's guide](https://gnucobol.sourceforge.io/HTML/gnucobpg.html).
