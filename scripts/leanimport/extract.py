"""Run the versioned Lean Expr extractor for the N11-A sample and controls."""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess
from pathlib import Path

SCHEMA = "dem.lean.expr.v1"
def module_of(p: str) -> str: return p[:-5].replace("/", ".")
def expr_hash(e: dict) -> str:
    raw = json.dumps(e, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()
def targets(sample: Path, controls: Path, extra: Path) -> list[dict]:
    out = list(json.loads(sample.read_text(encoding="utf-8")))
    out += [{"sample_id": x["control_id"], **{k: x[k] for k in ("file", "line", "src_name")}}
            for x in json.loads(controls.read_text(encoding="utf-8"))]
    out += json.loads(extra.read_text(encoding="utf-8"))
    return list({int(x["sample_id"]): x for x in out}.values())
def source(template: Path, rows: list[dict]) -> str:
    imports = "\n".join(f"import {m}" for m in sorted({x.get('module', module_of(x['file'])) for x in rows}))
    def entry(item: dict) -> str:
        exact = f"`{item['src_name']}" if int(item["line"]) == 0 else "Name.anonymous"
        return (
            f"  ({item['sample_id']}, `{item.get('module', module_of(item['file']))}, "
            f"{item['line']}, {exact}, {json.dumps(item['src_name'])}, "
            f"{json.dumps(item['file'])})"
        )
    entries = ",\n".join(entry(item) for item in rows)
    return imports + "\n" + template.read_text(encoding="utf-8").replace("  --TARGETS--", entries)
def run(mathlib: Path, out: Path, rows: list[dict], template: Path, lake: str) -> dict:
    out.mkdir(parents=True, exist_ok=True); src = out / "Extract.lean"
    src.write_text(source(template, rows), encoding="utf-8", newline="\n")
    p = subprocess.run([lake, "env", "lean", str(src.resolve())], cwd=mathlib,
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    (out / "Extract.lean.log").write_text(p.stdout + p.stderr, encoding="utf-8")
    if p.returncode: raise RuntimeError("Lean extractor failed")
    doc = json.loads((mathlib / "leanimport-extract.json").read_text(encoding="utf-8"))
    if doc.get("schema") != SCHEMA: raise RuntimeError("wrong extractor schema")
    for row in doc["rows"]:
        if "expr" in row: row["source_statement_hash"] = expr_hash(row["expr"])
    (out / "declarations.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return doc
def main(argv=None):
    root=Path(__file__).resolve().parents[2]; p=argparse.ArgumentParser(); p.add_argument("--mathlib",type=Path,required=True); p.add_argument("--out",type=Path,required=True)
    p.add_argument("--lake",default=os.environ.get("LEANIMPORT_LAKE","lake")); a=p.parse_args(argv)
    doc=run(a.mathlib,a.out,targets(root/"work/n11a/sample.json",root/"work/n11a/controls.json",root/"leanimport/targets-b2.json"),root/"scripts/leanimport/Extractor.template.lean",a.lake)
    bad=sum("error" in x for x in doc["rows"]); print(f"extracted {len(doc['rows'])-bad}; failed {bad}"); return bool(bad)
if __name__ == "__main__": raise SystemExit(main())
