"""The Lean-side checks of the Lean foundation (N11-C stage B-1).

Design: `docs/design/todo/lean-import-design.md` §3.2, §3.8, §12.

**This package does not import `dem`.**  Like the back-test
(`scripts/backtest`), it reads the database with raw SQL only and writes
nothing: the checks it generates are decided by Lean, and the statements it
generates come from the database, not from this code.  The vocabulary's names
and the Mathlib constants they correspond to live in the correspondence table
(`leanimport/mapping/*.json`), which is the foundation's data.
"""
