"""Validate every schemas/examples/*.example.json against its schema, plus negative controls."""
import json, pathlib, sys, copy
from jsonschema import Draft202012Validator
R = pathlib.Path(__file__).resolve().parents[1] / "schemas"
bad = 0
for ex in sorted((R / "examples").glob("*.example.json")):
    name = ex.name.replace(".example.json", "")
    schema = json.loads((R / f"{name}.schema.json").read_text()); inst = json.loads(ex.read_text())
    v = Draft202012Validator(schema)
    errs = list(v.iter_errors(inst)); print(("OK   " if not errs else "FAIL ") + ex.name); bad += bool(errs)
    for e in errs[:3]: print("   ", e.message[:160])
    broken = copy.deepcopy(inst); broken.pop("schema")           # control: dropping the schema tag must be refused
    refused = bool(list(v.iter_errors(broken))); print(("OK   " if refused else "FAIL ") + f"control {name}: missing 'schema' refused"); bad += (not refused)
sys.exit(1 if bad else 0)
