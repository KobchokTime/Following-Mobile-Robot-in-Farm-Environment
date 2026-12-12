import sys
from pathlib import Path
here = Path(__file__).parent
src = (here / "replay_drop.py").read_text(encoding="utf-8")
src = src.replace("    NODES_LIVE.update(nodes)\n", "    NODES_LIVE.update(nodes)\n    _inject(nodes)\n", 1)
src = src.replace("# ---------------------------------------------------------------- main", '''import os
PATCH = os.environ["PROBE_PATCH"]; TRACE_OUT = os.environ["PROBE_OUT"]
def _inject(nodes):
    g = globals(); g["nodes"] = nodes
    exec(open(PATCH, encoding="utf-8").read(), g)
# ---------------------------------------------------------------- main''', 1)
assert "_inject(nodes)" in src
(here / "replay_probe.py").write_text(src, encoding="utf-8")
print("ok")
