# AWS CardDemo ontology

The authored POC turns the base CardDemo record layouts and selected operations
into a source-traceable semantic model: **11 objects, 83 properties, 15 links,
7 descriptive actions and 20 rules**. The source pin is
`59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e` in
[`source-lock-carddemo.json`](../source-lock-carddemo.json).

This is a source review by Codex, supplemented by
[20 executed GnuCOBOL batch scenarios](carddemo-runtime.md).
Bank-domain acceptance, live Copilot and IBM VSAM/CICS validation are pending. The earlier candidate
generator remains a separate discovery tool; it does not populate this model.

## Reproduce and query

Run from the repository root with Python 3.10+ and the standard library:

```sh
python3 scripts/fetch_source.py --lock source-lock-carddemo.json --dest .carddemo
python3 -m rose.carddemo_model validate --source .carddemo
python3 -m rose.carddemo_model build --source .carddemo --check
python3 -m rose query 'credit_limit' --model model/carddemo/ontology.json
python3 -m rose query 'PayBill' --model model/carddemo/ontology.json
python3 -m rose query 'DisclosureGroup' --model model/carddemo/ontology.json
make test
```

To use an existing checkout, add `--from-checkout ../aws-carddemo` to the fetch
command. Local files must match the locked original bytes, including line endings.
The authored build accepts the verified files without requiring a Git checkout.
Omit `--check` only to regenerate exports after intentionally changing annotations.

## Object and copybook map

Every property retains its exact field name, PIC and original-byte evidence.
Keys are source/model identifiers; uniqueness and relationships in actual data
have not been tested. Identifier values should preserve leading zeroes.

| Object ID prefix `carddemo.` | Copybook | Key fields | Meaning and boundary |
| --- | --- | --- | --- |
| `Account` | CVACT01Y | ACCT-ID | Card account, limits, balance and cycle accumulators; no current-account or IBAN equivalence |
| `Card` | CVACT02Y | CARD-NUM | Card/account reference, status and expiry; sensitive field declarations only |
| `CardholderReference` | CVACT03Y | XREF-CARD-NUM | Card/customer/account association; no legal ownership inference |
| `Customer` | CVCUS01Y | CUST-ID | Customer metadata; SSN and FICO remain US concepts |
| `CategoryBalance` | CVTRA01Y | Account + type + category | Signed category balance; no GL or double-entry claim |
| `DisclosureGroup` | CVTRA02Y | Account group + type + category | Interest-rate input; “disclosure” must not be renamed “discount” |
| `TransactionType` | CVTRA03Y | TRAN-TYPE | Type code and description |
| `TransactionCategory` | CVTRA04Y | Type + category | Composite category identity; category code alone is insufficient |
| `Transaction` | CVTRA05Y | TRAN-ID | Shared persisted/output layout; record existence does not prove posting or settlement |
| `DailyTransaction` | CVTRA06Y | DALYTRAN-ID | Batch input layout, distinct from accepted transactions |
| `ApplicationUser` | CSUSR01Y | SEC-USR-ID | Application login record, distinct from Customer |

The graph combines source-observed lookups and inferred identifier joins.
All instance cardinalities remain `unvalidated`; there is no `owl:sameAs`
or external-ontology equivalence assertion.

```mermaid
flowchart TD
    D["Daily transaction"] -->|"source lookup"| X["Cardholder reference"]
    X -->|"account key"| A["Account"]
    X -->|"customer key"| C["Customer"]
    D -->|"conditional derivation"| T["Transaction"]
    T -->|"card key"| K["Card"]
    K -->|"account key"| A
```

The account/type/category balance and account-group/type/category rate joins
are defined separately in the model. Neither partial rate key is a complete
standalone rate lookup.

## Actions and actual control flow

Actions describe source operations. They do not expose executable banking APIs.
Each action contains inputs, outputs, rule IDs and individually cited steps.
Empty outputs mean no output object type in this bounded catalogue, not no I/O.

| Action | Source | Guard and sequence | Material limit |
| --- | --- | --- | --- |
| `ValidateDaily` | CBTRN02C | Card lookup → account lookup → limit and expiry comparisons | Text-date comparison, explicit rejection codes |
| `PostBatch` | CBTRN02C / POSTTRAN | Open transaction OUTPUT; reason zero → copy fields → category update → account update → transaction write | Replay reapplies balances; in-batch duplicates can leave partial writes under GnuCOBOL |
| `RejectDaily` | CBTRN02C | Nonzero reason → input plus validation trailer → reject output | Rejection record layout is outside the object catalogue |
| `AccrueInterest` | CBACT04C / INTCALC | Rate lookup/fallback → monthly expression → system transaction; previous-account update on key change | Ordinary EOF omits the final account update in characterized execution |
| `AddOnline` | COTRN02C | Last ID plus one → screen-field copy → CICS WRITE | No batch posting call established in the reviewed routine |
| `PayBill` | COBIL00C | Positive balance and confirmation → write full-balance payment → subtract → account rewrite | Local card-account action; external funding/SEPA absent from this slice |
| `Authenticate` | COSGN00C | User read → password field comparison → menu routing | No Customer association or production authentication certification |

### Findings that must survive modernization

- The batch limit check uses **cycle credit − cycle debit + daily amount**,
  rather than current balance. Expiry failure can overwrite the earlier limit
  rejection reason. Source spelling `ACCT-EXPIRAION-DATE` is retained.
- Batch posting adds the signed amount to current balance. Nonnegative amounts
  enter the credit-named cycle accumulator; negative amounts enter the debit-named
  accumulator without absolute-value conversion. Names do not establish a
  universal accounting-sign convention.
- An account rewrite invalid key sets reason 109 late in posting. The caller
  proceeds to the transaction writer without a new reason check at that site.
  Recovery and reconciliation need runtime tests.
- Monthly interest is `TRAN-CAT-BAL * DIS-INT-RATE / 1200`. Missing disclosure
  key status 23 selects group `DEFAULT`. Fee calculation is a stub despite
  the paragraph and JCL naming. No APR/day-count or rounding conformance follows.
- INTCALC binds `TRANSACT` to `SYSTRAN(+1)`; this is a separate system-transaction
  output, not proof that the online transaction master was updated.
- The apparent interest EOF update is inside a loop that exits on EOF, so it
  does not run on ordinary completion. Characterization writes interest
  transactions while leaving the final account balance/cycles unchanged.
- Batch posting opens the transaction file in OUTPUT mode. Characterization
  replaces prior output on each run, reapplies balances on replay and leaves
  balance additions in place after a duplicate within the same batch fails.
- Confirmed bill payment copies balance to transaction amount and subtracts it.
  The write-response handler returns to a caller that has no immediate new error
  guard before subtraction. A success message is not commit evidence.

The [mapping table](../build/carddemo/mappings.md) links every assertion to a
commit/path/line range and excerpt hash. The [JSON-LD graph](../build/carddemo/ontology.jsonld)
uses `urn:rose:carddemo.*` identifiers so VAULT-CBS names cannot collide.
This is a typed semantic graph, not a complete OWL ontology or automated reasoner.

## Italian institutional crosswalk

All six entries in [the crosswalk](../model/carddemo/standards-crosswalk.json)
remain **proposed**, with source references, gaps and required evidence.

| Target | Interpretation | Open evidence |
| --- | --- | --- |
| [BIAN Credit Card, 13.0.0](https://bian.org/servicelandscape-13-0-0/object_23.html?object=47978) | Card fulfillment, interest, billing and transaction concepts | Bank product classification, behavior/lifecycle and API mapping |
| [ISO 20022 card families](https://www.iso20022.org/iso-20022-message-definitions) | Conceptual caaa/cain field correspondence | Selected version, currency/roles/code maps and XSD/profile tests |
| [SEPA](https://www.europeanpaymentscouncil.eu/what-we-do/epc-payment-schemes/sepa-credit-transfer-sct/sepa-credit-transfer-rulebook-and) / [CBI](https://www.cbi-org.eu/News/Servizio-CBI-pubblicazione-nell-8217-area-8220-Prossime-Release-8221-della-versione-IPR-compliant-della-funzione-8220-Disposizioni-di-Pagamento-XML-SEPA-8220) | Explicit integration gap; PayBill is not established as a credit transfer | Funding flow, IBAN/party data, exact access-permitted profiles and acknowledgements |
| [UIF SOS](https://uif.bancaditalia.it/adempimenti-operatori/segnalazioni-sos/) | Potential customer/transaction inputs, not AML implementation | Italian identity/beneficial-owner model, case decisions and confidential filing controls |
| [W3C provenance](https://www.w3.org/TR/prov-overview/) | Assertion-to-source lineage | Runtime record/event lineage and durable audit evidence |
| [DORA](https://www.eba.europa.eu/activities/direct-supervision-and-oversight/digital-operational-resilience-act) | Recovery/reconciliation evidence gap | Failure injection, restart/idempotency, bank-owned operational controls |

Institutional references were checked on 2026-11-10. No restricted CBI profiles
were accessed. No compliance approval or US-to-Italian identity/AML equivalence
is asserted. FIBO/OWL alignment would require selecting exact modules/IRIs and
reviewing equivalence constraints; no FIBO equivalence is claimed here.

## Coverage and acceptance

All 101 base files are byte-verified: 31 programs, 30 copybooks, 38 jobs,
README and LICENSE. Annotations cover 11 copybooks, five programs and two jobs.
The other files are explicitly `inventory-only` in
[`coverage.json`](../build/carddemo/coverage.json); they are not silently treated
as semantically complete. `CBSTM03A.CBL` has unsupported continued-literal syntax.
Optional extensions, BMS/CSD, scheduler and runtime/data inspection remain outside
the reviewed scope. See [review and next gates](carddemo-review.md).
