"""agentcheck results viewer: every run, the regression gate and judge calibration, from the committed results.

The runs themselves happen in GitHub Actions against real models; this page only reads what they recorded, so it
needs no API key.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agentcheck.compare import compare, split_halves, to_markdown  # noqa: E402
from agentcheck.metrics import per_task, summarize  # noqa: E402
from agentcheck.runner import RunStore  # noqa: E402

st.set_page_config(page_title="agentcheck: reliability evals for AI agents", page_icon="🧪", layout="wide")
REPO = "https://github.com/Tanzil-Ali-Rizvi/agent-eval-harness"


@st.cache_data
def runs() -> dict[str, dict]:
    out = {}
    for meta in sorted((ROOT / "runs").glob("*/*/run.json")):
        store = RunStore(meta.parent)
        recs = store.records()
        if recs:
            out[f"{meta.parent.parent.name} / {meta.parent.name}"] = {"meta": store.meta(), "records": recs}
    return out


def pct(x) -> str:
    return "n/a" if x is None or x != x else f"{x:.0%}"


st.title("🧪 agentcheck: how reliable are my AI agents?")
st.write(
    "Each task runs several times. **pass@1** is the usual average success rate; **pass^k** is the chance that "
    "*k runs in a row all succeed*, which is what a user who comes back k times experiences. A regression gate "
    "compares two configurations task by task and only fires when a drop is bigger than run-to-run noise. "
    f"[Code, method and full results]({REPO})"
)

data = runs()
if not data:
    st.info("No runs recorded yet.")
    st.stop()

tab_run, tab_cmp, tab_cal = st.tabs(["Runs", "Regression gate", "Judge calibration"])

with tab_run:
    name = st.selectbox("Run", list(data))
    meta, recs = data[name]["meta"], data[name]["records"]
    s = summarize(recs)
    k = max(s["pass^k"]) if s.get("pass^k") else 1
    if not meta.get("complete"):
        st.warning(f"Incomplete: {meta.get('recorded')}/{meta.get('expected')} trials recorded so far.")
    c = st.columns(5)
    c[0].metric("pass@1", pct(s["pass@1"]))
    c[1].metric(f"pass^{k}", pct(s["pass^k"].get(k)))
    c[2].metric("Flaky tasks", f"{len(s['flaky'])} / {s['tasks']}")
    c[3].metric("Cost per trial", f"${s['cost_per_trial']:.4f}")
    c[4].metric("Time per trial (p50)", f"{s['seconds_p50']:.0f} s")
    if len(s["pass^k"]) > 1:
        st.line_chart({"pass^k": {f"k={kk}": v for kk, v in s["pass^k"].items()}})
    st.caption(f"Configuration: `{json.dumps(meta.get('config', {}))}`")

    tasks = per_task(recs)
    rows = [{"task": t, "passed": f"{v['c']}/{v['n']}", "trials": "".join("✅" if v["trials"][i] else "❌"
             for i in sorted(v["trials"])), "tags": ", ".join(v["tags"])}
            for t, v in sorted(tasks.items(), key=lambda kv: (kv[1]["c"] / kv[1]["n"], kv[0]))]  # fmt: skip
    st.dataframe(rows, hide_index=True, width="stretch")

    pick = st.selectbox("Look at a trial", [f"{r['task']} · trial {r['trial']} · {'PASS' if r['passed'] else 'FAIL'}"
                                            for r in sorted(recs, key=lambda r: (r["passed"], r["task"], r["trial"]))])  # fmt: skip
    tid, trial = pick.split(" · ")[0], int(pick.split(" · ")[1].split()[1])
    rec = next(r for r in recs if r["task"] == tid and r["trial"] == trial)
    for g in rec["grades"]:
        mark = "✅" if g["passed"] else "❌" if g["passed"] is False else "➖"
        st.markdown(f"{mark} **{g['name']}** ({g['kind']}{'' if g['required'] else ', report-only'}): {g['reason']}")
    for m in rec["trace"].get("messages", []):
        with st.chat_message("user" if m["role"].startswith(("caller", "user")) else "assistant"):
            st.markdown(f"*{m['role']}*  \n{m['content']}")
    if rec["trace"].get("tool_calls"):
        with st.expander("Tool calls"):
            st.json(rec["trace"]["tool_calls"])

with tab_cmp:
    st.write(
        "Paired by task: for each task, the change in its success rate; a one-sided sign-flip permutation test asks "
        "whether the drop is bigger than chance, for pass@1 and pass^k, and a minimum drop of 5 points is required."
    )
    names = list(data)
    a, b = st.columns(2)
    base = a.selectbox("Baseline", names, index=next((i for i, n in enumerate(names) if n.endswith("/ baseline")), 0))
    cand = b.selectbox("Candidate", names + ["A/A: even vs odd trials of the baseline"], index=min(1, len(names) - 1))
    try:
        if cand.startswith("A/A"):
            even, odd = split_halves(data[base]["records"])
            cmp = compare(even, odd)
            st.markdown(to_markdown(cmp, "even trials", "odd trials"))
        else:
            cmp = compare(data[base]["records"], data[cand]["records"])
            st.markdown(to_markdown(cmp, base, cand))
    except ValueError as e:
        st.info(f"These runs can't be compared: {e}")

with tab_cal:
    files = sorted((ROOT / "results").glob("calibration_*.md"))
    if not files:
        st.info("No calibration results yet.")
    for f in files:
        st.markdown(f.read_text())
