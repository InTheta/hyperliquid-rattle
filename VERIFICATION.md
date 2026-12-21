# What is checked

The Rattle source uses the Rust dialect. The Bazel target has proof generation
enabled. Its executable must match the emitted verdict byte for byte. The core
safety verdict relies on the pinned compiler, its model and its trusted base.
It does not guarantee arbitrary termination, no panics or correct exchange behavior.

## Executable contract

The matching loop calls fill_size for the current maker and taker. Its totality
and postcondition are checked in Rattle. For unsigned 64-bit inputs the result
is the smaller quantity. The specification is in specs/Lib.antt and the two
comparison branches are discharged in proofs/Lib.antt. As a negative control,
changing the implementation to return the larger quantity caused the theorem
check to fail with maker size 0 and taker size 2. Restoring the correct function
restored the build.

## Independent transition model

invariants.py uses Z3. Each assumption must be satisfiable before checking that
the negated conclusion is unsatisfiable. Fourteen obligations cover fill
conservation, remaining quantities, checked addition, insertion, cancellation,
binary search bounds, checkpoint order and outward price rounding. They are
lemmas about the explicit model. No refinement proof connects the complete
implementation or Python service to this model.

## Executable tests

cases.py includes deliberate rejection cases. model.py independently stores
FIFO orders at each price, checking every L4 and L2 record across ten seeds.
test_views.py uses the native binary, exercises the local WebSocket boundary and
checks atomic publication on failure. An expected gap rejection may print a panic
to stderr. No private test fixtures are required.

## Limits

Full queue semantics, all metadata, network behavior, allocation failures and
recovery are outside the functional proof. The tests use historical and synthetic
examples. They do not establish consensus correctness or production readiness.

## Historical validation

A private BTC snapshot and raw node changes from 20 December 2026 supplied
141,337 consecutive block transitions from height 1,264,440,959 through
1,264,582,296. The 3,806,161 changes included 236,310 anchored additions.
Each of 29 replay segments was compared with an existing Rust order book at
every checkpoint. The checked executable's output SHA-256 matched each
reference stream. Adjacent opening and closing queues agreed, and removing
the duplicated checkpoints reproduced the original input byte for byte.
The normalized comparison covers L4 side, order ID, limit price, size and
priority, plus L2 prices, totals and counts. It does not cover user identities.
No independent exchange checkpoint was available at the end of the long run.

Four shorter windows across BTC, ETH and SOL also matched their separately
captured closing service snapshots. Seven L2 precision configurations matched
the Rust implementation at 100 levels per side. The reference system and
private node recordings are excluded. The public tests reproduce synthetic
checks only. These results provide evidence for the specific samples and
cannot establish exchange-wide correctness.

## Reproduce the rejected fill rule

After [building the project](docs/BUILD.md), run this command in the project root.
Use the dedicated compiler checkout and avoid concurrent builds against it.

```bash
./proof-negative.sh
```

The script first checks the original source. It copies the program to a temporary
directory and changes the helper to return the larger quantity while keeping the
original contract. For example, a maker offering two units cannot fill a request
for five in full. The proof must reject that implementation. The script checks
for the specific failed postcondition, prints the counterexample and rebuilds the
correct source. A network or compiler setup error does not count as a successful
test. The project source stays unchanged. If you interrupt the process, rerun
`./verify-rattle.sh` to refresh the generated compiler package.
