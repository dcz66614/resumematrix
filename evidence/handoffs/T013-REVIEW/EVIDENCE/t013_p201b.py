import sys
sys.path.insert(0, "src")
from resumematrix.engine.validation import validate_state_schema
deep = {"type": "string"}
for _ in range(1500):
    deep = {"type": "object", "properties": {"a": deep}}
try:
    r = validate_state_schema(deep)
    print("validate_state_schema: no error, valid=", bool(r))
except RecursionError:
    print("validate_state_schema: RecursionError (P2-01 still present)")
