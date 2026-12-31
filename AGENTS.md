# Repository instructions for AI agents

## Validation comes before performance

DEM's mathematical validation is the highest-priority engineering constraint.

- A performance change must not accept any input that the current code rejects.
- Do not weaken, skip, or mock formula, proof, database, or API validation.
- A validation-path change requires adversarial accept/reject tests against the old and new behavior, plus a mutation check showing that tests detect a weakened guard.
- If equivalence or stricter behavior cannot be demonstrated, do not implement the optimization.

## Foundations are data

The bundled seed is one foundation, not DEM's foundation. Axioms, definitions, axiom systems, and foundation-specific symbols are data.

- Do not hard-code bundled-seed names, public IDs, axioms, or notation as behavior for every workspace.
- Only the logical core shared by every supported foundation may be built into the kernel.
- Judge changes by whether they preserve or strengthen formal validation, not by whether they fit the bundled seed.

## Seed and test discipline

- Every generated proof must be validated; never bypass validation to speed up tests.
- Use the narrowest seed phase that provides the data a test needs.
- Build the small A-only seed in an isolated database for each test scope.
- Run affected tests twice locally with `--durations` to check warm snapshot reuse. Validate every generated proof. Use GitHub Actions for full regression by default.

## Public-repository scope

- Keep this repository free of credentials, private deployment details, business plans, personal data, and material copied from private development history.
- Update `THIRD_PARTY_NOTICES.md` when adding third-party material.
- Do not publish bundled source-derived content until its redistribution status is documented.

## Tests for new public content packages

- Add a spec fixture at `tests/fixtures/public-<name>-spec.json` pinning definitions, formulas, verified proofs, and valid axiom systems.
- Add a definition mutation table marked `@pytest.mark.content_mutation`; optional mathematical probes need an explicit mathematical reason.
- Register packages in `PACKAGES` so `test_public_workspace_roundtrip.py`, `test_public_package_invariants.py`, and `test_beta_writes.py` cover them. Extend generic suites for new entity kinds, notation mechanisms, or archive schemas instead of duplicating their checks.
- Keep generic infrastructure seed-agnostic by reading package identities from the registry and spec fixtures.

## Local full-suite entry point

- Avoid duplicating full CI runs locally. When a local full run is specifically needed, use `python -X utf8 scripts/run_parallel_tests.py -n auto --basetemp=.pytest-tmp` with `DEM_TEST_DATABASE=postgresql`. The wrapper runs parallel-safe tests first and timing-sensitive tests serially.

## Stage checks and CI policy (SR-D5 and SR-D18)

- After local checks and the pre-push leak guard, push the work branch and open or update a PR targeting `main` for full regression. A work branch push alone without a PR does not trigger the suite.
- Every push to `main`, release tag (`beta-*`), and PR to `main` runs the full CI suite including `leak-guard`, `collect-union`, `python-postgresql`, `timing-sensitive`, and `frontend`.
- Monitor CI, fix failures and rerun the checks without skipping or weakening validation.
- Obtain separate approval before merging to `main`, tagging, releasing or deploying.
- Release tags (`beta-*`) additionally run `serial-beta` with `-p no:xdist`.
- Production deployment requires the tagged commit's CI to be completely green.
- Validation-path changes require old/new adversarial accept/reject matrices and mutation checks demonstrating detection of weakened guards.

## Local pre-push leak guard

- Enable the hook with `git config core.hooksPath .githooks`.
- Keep `forbidden-terms.txt` outside the repository and set `DEM_FORBIDDEN_TERMS_FILE` to its location. The hook also discovers the standard platform configuration location.
- A readable, non-empty terms file is mandatory locally and in CI. Never commit its contents or print matched terms.
