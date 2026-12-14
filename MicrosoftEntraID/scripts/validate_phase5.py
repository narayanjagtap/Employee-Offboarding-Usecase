import re
import sys
import yaml
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[1]
md_files = sorted([root / "README.md", *root.glob("docs/*.md"), root / "docs" / "Official documentation links" / "MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md"])

failures = []

for p in md_files:
    txt = p.read_text(encoding="utf-8")
    if re.search(r"file://", txt, re.I):
        failures.append(f"{p.name}: contains machine-specific file:// link")
    for r in set(re.findall(r"\]\(((?!https?://|#)[^)]+)\)", txt)):
        target = (p.parent / r.split("#")[0].replace("%20", " ")).resolve()
        if not target.exists():
            failures.append(f"{p.name}: broken relative link -> {r}")
    if "ALLOW_REAL_MICROSOFT_CONNECTIONS" in txt:
        failures.append(f"{p.name}: stale env name ALLOW_REAL_MICROSOFT_CONNECTIONS")
    if "Rahim" in txt:
        failures.append(f"{p.name}: typo Rahim instead of Rahul Mehta")

oa_path = root / "docs" / "ENTRA_CANONICAL_OPENAPI.yaml"
oa_txt = oa_path.read_text(encoding="utf-8")
if "nullable:" in oa_txt:
    failures.append("ENTRA_CANONICAL_OPENAPI.yaml: OpenAPI 3.0 'nullable:' keyword found; must use OpenAPI 3.1 / JSON Schema 2020-12 type arrays")
oa = yaml.safe_load(oa_txt)
if not isinstance(oa, dict) or oa.get("openapi") != "3.1.0":
    failures.append("ENTRA_CANONICAL_OPENAPI.yaml: invalid openapi version (expected 3.1.0)")
op_ids = []
for p_key, methods in oa.get("paths", {}).items():
    for m_key, spec in methods.items():
        if isinstance(spec, dict) and "operationId" in spec:
            op_ids.append(spec["operationId"])
if len(op_ids) != len(set(op_ids)):
    failures.append(f"ENTRA_CANONICAL_OPENAPI.yaml: duplicate operationIds {[k for k, v in Counter(op_ids).items() if v > 1]}")

if failures:
    print("VALIDATION FAILED:")
    for f in failures:
        print(" -", f)
    sys.exit(1)

print(f"Phase 5.1 doc/OpenAPI validation PASSED across {len(md_files)} markdown docs & {len(op_ids)} unique OpenAPI 3.1 operations.")
