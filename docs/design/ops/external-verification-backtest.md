# External verification backtest

The backtest asks Lean 4's kernel to re-check what DEM has verified. The
exporter under `scripts/backtest/` reads a PostgreSQL 18 database, emits the
vocabulary, the axioms, and one Lean theorem for **every verified proof**, and
the cross-check compares the axioms Lean reports for each proof with the axioms
the database says it uses.

Section numbers below are referenced from comments in the source.

## 1. Independence

- `scripts/backtest/` does not import `dem`. It reads the tables with its own SQL.
- The exporter only translates. It does not substitute, abstract, or decompose
  formulas; Lean's elaborator and kernel do that work.
- Whether a proof is correct is decided by Lean, not by the translator.
- Database states that would make the check meaningless (a defining axiom whose
  definition, origin kind, or justification proof is inconsistent; an unverified
  justification proof; a justification proof that depends on its own defining
  axiom; a verified proof whose theorem is missing or not proven; a citation
  cycle) abort the run instead of being skipped.

## 2. Running it

A PostgreSQL 18 database migrated to the current head and seeded, and a Lean
toolchain with `lake` on `PATH`, are required.

```powershell
$env:DEM_DATABASE_URL = "postgresql+psycopg://..."
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m dem.db.seeds
.\.venv\Scripts\python.exe -m scripts.backtest.export_lean --database-url $env:DEM_DATABASE_URL --out backtest\lean
Push-Location backtest\lean; lake build; Pop-Location
.\.venv\Scripts\python.exe -m scripts.backtest.check_axioms --database-url $env:DEM_DATABASE_URL --project backtest\lean
```

`--database-url` defaults to `DEM_DATABASE_URL`.

`export_lean` accepts `--theorems <ids>` and `--max-theorems <n>` to translate a
subset. Every verified proof of a selected theorem is included, and `--theorems`
also pulls in the proofs they cite. A selection that leaves out a cited proof or
an existence-uniqueness proof it depends on is rejected.

## 3. Unit of translation

The unit is a proof, not a theorem. Each verified proof becomes
`theorem dem_p<proof_id>`, and a `theorem` step cites `dem_p<applied_proof_id>`,
the exact proof the step is pinned to. A theorem with several proofs therefore
yields several declarations with the same statement and possibly different
axiom dependencies. Declarations are ordered by the proof citation graph.

## 4. Vocabulary and axioms

### 4.1 Logical roles

Only implication and the universal quantifier, identified by `symbol_role`, are
mapped to Lean's own `→` and `∀`. The export stops if either role is missing or
points at a symbol of an unexpected type or arity. `backtest/lean/Dem/Prelude.lean`
is the only hand-written declaration file: the domain `U` and a witness `u₀` of
its non-emptiness.

### 4.2 Symbols

Every other constant symbol becomes an opaque Lean `axiom dem_s<id>` whose type
follows from its symbol type and arity. Free variable symbols become parameters.

### 4.3 Axioms

Each database axiom becomes `axiom dem_ax<id>`, universally closed over its free
variables. Defining axioms are included.

## 5. Proofs

### 5.1 Steps

Each proof step becomes one `have`, lifted over the assumptions still open at
that step. Its type is built only from the stored conclusion of the step.
The translator tracks which assumptions are open, but that bookkeeping is not
trusted: a wrong dependency set leaves a type that does not check.

### 5.3 Generalization

Generalization is rendered as ordinary abstraction over the generalized
variable. A violation of the eigenvariable condition produces a term Lean
rejects.

### 5.4 Default values

A free variable that appears in the premise of modus ponens but not in its
conclusion has to be instantiated with something. The translator uses `u₀` (or
`False` for propositional variables). This is an assumption the backtest adds,
so every use is reported with its theorem, proof, step, and symbol.

## 7. Export report

The exporter prints how many symbols, axioms, theorems, proofs, and proof steps
it translated against the totals in the database, and stops if the symbols do
not add up.

## 8. Mutation suite

`tests/test_backtest_mutations.py` damages verified proof content in a disposable
clone of the public corpus and requires the damage to be detected. The clone has
only the draft-only triggers on the proof step tables removed; the source
database keeps every guard.

Ten mutants must be rejected by Lean with a type error:

1. swapped modus ponens arguments;
2. a cited theorem given the wrong premise step;
3. a changed term substitution;
4. a changed generalization variable;
5. a generalization that violates the eigenvariable condition;
6. implication introduction discharging the wrong assumption;
7. an assumption left undischarged;
8. a changed step conclusion;
9. a changed propositional substitution;
10. a citation of another theorem's proof.

The eleventh mutant repins a citation to a sibling proof of the same theorem.
It still type-checks, and the change must show up in `#print axioms` and fail
the cross-check against the original database.

A failure of `lake` that is not a Lean type error does not count as a rejection,
and an unknown identifier or constant fails the test, because it means the export
is broken.
Without a Lean toolchain, the suite still checks that each mutant changes the
exported declaration. The Lean-backed tests run only when `DEM_BACKTEST_LEAN=1`
and `lake` is on `PATH`; the suite needs `DEM_TEST_DATABASE=postgresql`.

## 9. Axiom cross-check

A successful type check does not say which axiom system a proof lives in.
`check_axioms` runs `#print axioms` on every `dem_p<id>` and compares, per proof:

- **reported** — the database axioms Lean reports, against those reached through
  the proof's pinned citations;
- **extended** — the reported set plus what Lean reports for the
  existence-uniqueness proofs behind any defining axiom in it, transitively,
  against the same closure computed from the database.

The database side is computed with its own recursive query over `proof_step`,
not with DEM's services.

The run fails on any mismatch, on any use of `sorryAx`, `propext`,
`Quot.sound`, or `Classical.choice`, and on any verified proof missing from
Lean's output. `--allow-partial` permits only the last of these, for a run whose
export was deliberately limited.

Two counts are reported for each axiom system, both recomputed from Lean's
extended dependencies with defining axioms excluded from membership:

- **primary** — theorems whose first proof (smallest proof id) is valid in the
  system;
- **∃P** — theorems with at least one verified proof valid in the system.

## 10. Trust boundary

A passing run relies on Lean's kernel, the hand-written prelude, the translation
of formulas and steps in `scripts/backtest/`, and the database reads described
above. It does not establish that the axioms are consistent or that a definition
means what its name suggests.

For a definition by description, the back-test checks that the
existence-uniqueness proof exists, is verified, and does not depend on the
defining axiom it justifies, directly or through other proofs and definitions.
It does not check that the proof's statement is the `∃!` formula for that
definition. `DefinitionService._validate_function_desc` checks that when the
definition is registered.

## CI

`.github/workflows/backtest.yml` runs the export, `lake build`, and the
cross-check against a freshly seeded PostgreSQL 18 service. A manual run can
limit the number of theorems, and can opt in to the Lean mutation suite.
