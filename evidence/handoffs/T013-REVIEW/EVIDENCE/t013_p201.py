import sys
sys.path.insert(0, "src")
from resumematrix.engine.validation import validate_state_schema
from resumematrix.cli import canonical_bytes
deep = {}
cur = deep
for _ in range(1500):
    cur["x"] = {}
    cur = cur["x"]
try:
    validate_state_schema({"type": "object", "properties": {"a": deep}})
    print("validate_state_schema: no error")
except RecursionError:
    print("validate_state_schema: RecursionError (P2-01 still present)")
try:
    canonical_bytes(deep)
    print("canonical_bytes: no error")
except RecursionError:
    print("canonical_bytes: RecursionError (P2-01 still present)")
