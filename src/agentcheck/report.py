"""Reports: a Markdown summary (for READMEs and PR comments) and a self-contained HTML page with every trace."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from .metrics import per_task, summarize


def _pct(x: float | None) -> str:
    return "n/a" if x is None or x != x else f"{x:.1%}"


def _ci(ci: tuple[float, float] | list[float] | None) -> str:
    return "" if not ci or ci[0] != ci[0] else f" ({ci[0]:.0%}–{ci[1]:.0%})"


def summary_md(meta: dict[str, Any], s: dict[str, Any], title: str | None = None) -> str:
    title = title or f"{meta.get('suite')} / {meta.get('variant')}"
    k = max(s["pass^k"]) if s.get("pass^k") else 1
    lines = [
        f"## {title}",
        "",
        f"{s['tasks']} tasks × {s['min_trials']}+ trials ({s['trials']} graded trials)"
        + ("" if meta.get("complete") else f" · **incomplete: {meta.get('recorded')}/{meta.get('expected')}**")
        + (" · **judges not applied yet**" if meta.get("judges_pending") else ""),
        "",
        "| | Score |",
        "|---|---|",
        f"| pass@1 (average success) | **{_pct(s['pass@1'])}**{_ci(s['pass@1_ci'])} |",
    ]
    if k > 1:
        lines.append(f"| pass^{k} (succeeds on all {k} runs) | **{_pct(s['pass^k'][k])}**{_ci(s['pass^k_ci'][k])} |")
        lines.append(f"| pass@{k} (succeeds at least once) | {_pct(s['pass@k'][k])} |")
    lines += [
        f"| Tasks always passing / flaky / always failing | {s['always_pass']} / {len(s['flaky'])} / {s['always_fail']} |",
        f"| Cost per trial (list price) | ${s['cost_per_trial']:.4f} ({s['tokens_per_trial']:,.0f} tokens) |",
        f"| Time per trial p50 / p95 | {s['seconds_p50']:.1f} s / {s['seconds_p95']:.1f} s |",
    ]
    if k > 1:
        curve = " → ".join(f"{_pct(v)}" for v in s["pass^k"].values())
        lines += ["", f"pass^k for k = 1…{k}: {curve}"]
    reported = {n: g for n, g in s["graders"].items() if not g["required"]}
    if reported:
        lines += ["", "| Report-only grader | Pass rate |", "|---|---|"]
        lines += [f"| {n} ({g['kind']}) | {_pct(g['rate'])} of {g['applicable']} |" for n, g in reported.items()]
    if s["by_tag"]:
        lines += ["", f"| Tag | Tasks | pass@1 | pass^{k} |", "|---|---|---|---|"]
        for tag, t in s["by_tag"].items():
            lines.append(f"| {tag} | {t['tasks']} | {_pct(t['pass@1'])} | {_pct(t['pass^k'].get(k))} |")
    return "\n".join(lines) + "\n"


def tasks_md(records: list[dict[str, Any]]) -> str:
    tasks = per_task(records)
    reasons: dict[str, list[str]] = {}
    for r in sorted(records, key=lambda r: (r["task"], r["trial"])):
        if not r["passed"]:
            why = "; ".join(g["reason"] for g in r["grades"] if g["required"] and g["passed"] is False)
            reasons.setdefault(r["task"], []).append(f"#{r['trial']}: {why}"[:200])
    lines = ["| Task | Trials | Failures |", "|---|---|---|"]
    for tid, t in sorted(tasks.items(), key=lambda kv: (kv[1]["c"] / kv[1]["n"], kv[0])):
        dots = "".join("✅" if t["trials"][i] else "❌" for i in sorted(t["trials"]))
        lines.append(f"| `{tid}` | {dots} | {html.escape(' · '.join(reasons.get(tid, [])) or '-')} |")
    return "\n".join(lines) + "\n"


CSS = """
:root{--bg:#fbfaf7;--fg:#1d1f21;--muted:#666;--card:#fff;--line:#e4e1da;--pass:#1f8a4c;--fail:#c2362b;--accent:#3355aa}
@media (prefers-color-scheme:dark){:root{--bg:#16181b;--fg:#e6e6e6;--muted:#9a9a9a;--card:#1f2226;--line:#33373d;--pass:#4cc27f;--fail:#ef6a5e;--accent:#8aa8ff}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;padding:24px 16px}
main{max-width:1100px;margin:auto} h1{font-size:24px;margin:0 0 4px} .muted{color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:18px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.card b{font-size:24px;display:block} table{border-collapse:collapse;width:100%;background:var(--card)}
td,th{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top;font-size:14px}
.dot{display:inline-block;width:14px;height:14px;border-radius:3px;margin-right:3px;cursor:pointer}
.p{background:var(--pass)} .f{background:var(--fail)} details{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:8px 0;padding:8px 12px}
summary{cursor:pointer;font-weight:600} pre{white-space:pre-wrap;word-break:break-word;font-size:13px;margin:4px 0}
.msg{margin:4px 0;padding:6px 10px;border-radius:8px;background:var(--bg)} .role{font-size:12px;color:var(--muted);text-transform:uppercase}
.ok{color:var(--pass)} .bad{color:var(--fail)} svg text{fill:var(--muted);font-size:11px}
"""


def _curve_svg(s: dict[str, Any]) -> str:
    pts = s.get("pass^k") or {}
    if len(pts) < 2:
        return ""
    w, h, pad = 360, 160, 30
    ks = list(pts)
    xs = [pad + (w - 2 * pad) * i / (len(ks) - 1) for i in range(len(ks))]
    ys = [h - pad - (h - 2 * pad) * pts[k] for k in ks]
    path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(zip(xs, ys, strict=True)))
    labels = "".join(
        f'<text x="{x:.0f}" y="{h - 10}" text-anchor="middle">k={k}</text>' for x, k in zip(xs, ks, strict=True)
    )
    vals = "".join(f'<text x="{x:.0f}" y="{y - 8:.0f}" text-anchor="middle">{pts[k]:.0%}</text>'
                   for x, y, k in zip(xs, ys, ks, strict=True))  # fmt: skip
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="var(--accent)"/>' for x, y in zip(xs, ys, strict=True)
    )
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px" role="img" aria-label="pass^k curve">'
            f'<line x1="{pad}" y1="{h - pad}" x2="{w - pad}" y2="{h - pad}" stroke="var(--line)"/>'
            f'<path d="{path}" fill="none" stroke="var(--accent)" stroke-width="2"/>{dots}{labels}{vals}</svg>')  # fmt: skip


def _trace_html(r: dict[str, Any]) -> str:
    t = r["trace"]
    grades = "".join(
        f'<li class="{"ok" if g["passed"] else "bad" if g["passed"] is False else "muted"}">'
        f"{html.escape(g['name'])} ({g['kind']}{'' if g['required'] else ', report-only'}): "
        f"{'PASS' if g['passed'] else 'FAIL' if g['passed'] is False else 'n/a'}: {html.escape(g['reason'])}</li>"
        for g in r["grades"]
    )
    msgs = (
        "".join(
            f'<div class="msg"><div class="role">{html.escape(m.get("role", ""))}</div>{html.escape(str(m.get("content", "")))}</div>'
            for m in t.get("messages", [])
        )
        or f"<pre>{html.escape(t.get('output', ''))}</pre>"
    )
    tools = "".join(
        f"<li><code>{html.escape(json.dumps(c, ensure_ascii=False))[:400]}</code></li>" for c in t.get("tool_calls", [])
    )
    state = html.escape(json.dumps(t.get("state", {}), ensure_ascii=False, indent=1)[:3000])
    return (f'<details id="{html.escape(r["task"])}-{r["trial"]}"><summary>{html.escape(r["task"])} · trial {r["trial"]} · '
            f'<span class="{"ok" if r["passed"] else "bad"}">{"PASS" if r["passed"] else "FAIL"}</span> · '
            f'{t.get("seconds", 0)} s · ${t.get("cost_usd", 0):.4f}</summary><ul>{grades}</ul>{msgs}'
            + (f"<p><b>Tool calls</b></p><ul>{tools}</ul>" if tools else "")
            + f"<details><summary>End state</summary><pre>{state}</pre></details></details>")  # fmt: skip


def html_report(meta: dict[str, Any], records: list[dict[str, Any]], title: str | None = None) -> str:
    s = summarize(records)
    k = max(s["pass^k"]) if s.get("pass^k") else 1
    tasks = per_task(records)
    title = title or f"{meta.get('suite')} / {meta.get('variant')}"
    cards = [("pass@1", _pct(s["pass@1"])), (f"pass^{k}", _pct(s["pass^k"].get(k))),
             ("Flaky tasks", f"{len(s['flaky'])} of {s['tasks']}"), ("Cost / trial", f"${s['cost_per_trial']:.4f}"),
             ("Time / trial p50", f"{s['seconds_p50']:.1f} s")]  # fmt: skip
    rows = []
    for tid, t in sorted(tasks.items(), key=lambda kv: (kv[1]["c"] / kv[1]["n"], kv[0])):
        dots = "".join(f'<a class="dot {"p" if t["trials"][i] else "f"}" href="#{html.escape(tid)}-{i}" title="trial {i}"></a>'
                       for i in sorted(t["trials"]))  # fmt: skip
        rows.append(f"<tr><td><code>{html.escape(tid)}</code></td><td>{dots}</td><td>{t['c']}/{t['n']}</td>"
                    f"<td>{html.escape(', '.join(t['tags']))}</td></tr>")  # fmt: skip
    traces = "".join(_trace_html(r) for r in sorted(records, key=lambda r: (r["task"], r["trial"])))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>
<h1>{html.escape(title)}</h1><div class="muted">{s["tasks"]} tasks · {s["trials"]} trials · config {html.escape(json.dumps(meta.get("config", {})))}</div>
<div class="cards">{"".join(f'<div class="card"><span class="muted">{a}</span><b>{b}</b></div>' for a, b in cards)}</div>
{_curve_svg(s)}
<h2>Tasks</h2><table><tr><th>Task</th><th>Trials</th><th>Passed</th><th>Tags</th></tr>{"".join(rows)}</table>
<h2>Every trial</h2>{traces}</main></body></html>"""


def write_reports(run_dir: Path | str, out_dir: Path | str | None = None, name: str | None = None) -> dict[str, Any]:
    from .runner import RunStore

    store = RunStore(run_dir)
    meta, records = store.meta(), store.records()
    s = summarize(records)
    out = Path(out_dir or run_dir)
    out.mkdir(parents=True, exist_ok=True)
    name = name or "report"
    (out / f"{name}.md").write_text(summary_md(meta, s) + "\n" + tasks_md(records))
    (out / f"{name}.html").write_text(html_report(meta, records))
    (out / f"{name}.json").write_text(json.dumps({"meta": meta, "summary": s}, indent=1, default=str))
    return s
