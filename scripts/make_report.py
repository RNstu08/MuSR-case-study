# scripts/make_report.py
from __future__ import annotations                           # typing
import os                                                    # filesystem
import json                                                  # parse report
from datetime import datetime, timezone                      # timestamp

def main() -> None:
    in_path = os.path.join("outputs", "report.json")         # input metrics
    out_path = os.path.join("outputs", "report.md")          # markdown report
    with open(in_path, "r", encoding="utf-8") as f:          # open JSON
        r = json.load(f)                                      # parse dict

    # Compose Markdown (light but readable)
    md = []
    md.append(f"# MuSR Tax Law Evaluation Report\n")
    md.append(f"_Generated: {datetime.now(timezone.utc).isoformat()}_\n")
    md.append("## Summary\n")
    md.append(f"- Items: **{r.get('n_items',0)}**")
    md.append(f"- Golden accuracy: **{r.get('golden_accuracy',0):.3f}**")
    md.append(f"- Soft score (avg): **{r.get('soft_score_avg',0):.3f}**")
    md.append(f"- Brier (avg): **{r.get('brier_avg',0):.3f}**\n")

    st = r.get("structure", {})
    md.append("## Structure\n")
    md.append(f"- Plan missing: **{st.get('plan_missing',0)}**")
    md.append(f"- Trace missing: **{st.get('trace_missing',0)}**\n")

    md.append("## Samples (first 3)\n")
    for s in r.get("samples", []):
        md.append(f"### {s.get('title')}")
        md.append(f"- Scenario: `{s.get('scenario')}`")
        g = s.get("golden", {})
        md.append(f"- Golden → correct: **{g.get('correct')}**, expected: `{g.get('expected')}`, predicted: `{g.get('predicted')}`, abs_err: `{g.get('abs_err')}`")
        soft = s.get("soft", {})
        md.append(f"- Soft score: **{soft.get('soft_score'):0.3f}** (checked steps: {soft.get('checked_steps')})")
        calib = s.get("calib", {})
        md.append(f"- Calibration → Brier: **{calib.get('brier',0):0.3f}**, avg_conf: {calib.get('avg_confidence')}, step_acc: {calib.get('accuracy')}, n_scored: {calib.get('n_scored')}\n")

    os.makedirs("outputs", exist_ok=True)                    # ensure folder
    with open(out_path, "w", encoding="utf-8") as f:         # write md
        f.write("\n".join(md))                               # join lines

    print(">>")                                              # delimiter
    print(json.dumps({"written": out_path}, indent=2))       # small summary

if __name__ == "__main__":                                   # entry point
    main()                                                   # run
