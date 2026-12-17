"""Generate the SupportFlo_Offboarding Process Studio project (v2, AE-only execution). Usage: py build.py <out_dir>"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import defs_main  # noqa: E402
import defs_shared  # noqa: E402
import defs_stages  # noqa: E402
import defs_v2_shared  # noqa: E402
import defs_v2_stages  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
files = []
for fn in ([defs_shared.begin_stage, defs_shared.report_result, defs_shared.send_email, defs_shared.recheck_wait,
            defs_v2_shared.register_case, defs_v2_shared.hitl_request, defs_v2_shared.hitl_wait, defs_v2_shared.wait_async,
            defs_v2_shared.stage_retry] + defs_stages.ALL + defs_v2_stages.ALL):
    w = fn()
    p = out / f"{w.name}.psw"
    if p.exists():
        raise SystemExit(f"duplicate workflow name {w.name}")
    p.write_text(w.xml(), encoding="utf-8")
    files.append(p.name)
m = defs_main.build()
(out / f"{m.name}.psp").write_text(m.xml(), encoding="utf-8")
files.append(f"{m.name}.psp")
print(len(files), "files")
print("\n".join(files))
