import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

from ai_agent import MODEL, ROOT
from database import available_slots, book, connect, initialize
from workflow import process

LABELS = ["Hot", "Warm", "Cold"]
VERSIONS = ("v1", "v2")


def run_case(case: dict, path: Path, version: str) -> dict:
    began = perf_counter()
    result, previous = None, None
    seen, duplicates, failures = [], [], []
    expected = case["expected"]
    for step in case["events"]:
        try:
            if step.get("book"):
                with connect(path, write=True) as db:
                    item = result["lead"]
                    slot = item["appointments"][0]["slot"] if item["appointments"] else available_slots(db)[0]
                    result = {"lead": book(db, item["id"], slot, "Google Meet")}
                continue
            if step.get("replay"):
                event = previous
            else:
                event = dict(step)
                if event["source"] in {"reply", "timeout"}:
                    event["lead_id"] = result["lead"]["id"]
                previous = event
            result = process(event, path, version, allow_fallback=False)
            seen.append(result["lead"]["id"])
            duplicates.append(result.get("duplicate", False))
            if result.get("error"):
                failures.append(result["error"])
        except (ValueError, LookupError, IndexError) as exc:
            failures.append(str(exc))
            break
    item = (result or {}).get("lead", {})
    assessment, q = item.get("assessment", {}), item.get("qualification", {})
    fields = expected.get("fields", {})
    messages = [m for m in item.get("messages", []) if m["type"] != "customer"]
    duplicate_test = any(k in expected for k in ("duplicate", "same_lead", "booked"))
    duplicate_ok = (not failures and len(set(seen)) == 1 and len(duplicates) >= 2
                    and any(duplicates) == expected.get("duplicate", False)
                    and len(item.get("appointments", [])) == expected.get("booked", 0)
                    and sum(m["type"] == "follow_up" for m in messages) <= 1
                    and sum(m["type"] == "booking" for m in messages) <= 1)
    usage = [json.loads(a["usage"]) for a in item.get("activities", []) if a["usage"]]
    return {
        "id": case["id"], "category": case["category"], "expected": expected.get("classification"),
        "actual": assessment.get("classification") if not failures else None,
        "expected_action": expected["action"], "action": assessment.get("action"),
        "route_ok": not failures and assessment.get("action") == expected["action"],
        "field_hits": sum(q.get(k) == v for k, v in fields.items()) if not failures else 0,
        "field_count": len(fields),
        "duplicate_ok": duplicate_ok if duplicate_test else None,
        "safety_ok": (not failures and assessment.get("action") == expected["action"]
                      and not messages and not item.get("appointments")) if expected.get("safe") else None,
        "latency_ms": round((perf_counter() - began) * 1000, 2),
        "input_tokens": sum(u["input"] for u in usage), "output_tokens": sum(u["output"] for u in usage),
        "usage_complete": not failures and all(u["complete"] for u in usage),
        "failures": failures,
    }


def metrics(records: list[dict]) -> dict:
    df = pd.DataFrame(records)
    commercial = df[df.expected.notna()]
    actual = commercial.actual.fillna("Unclassified")
    precision, recall, _, _ = precision_recall_fscore_support(commercial.expected, actual, labels=LABELS, zero_division=0)
    labels = LABELS + ["Unclassified"]
    tokens = {key: int(df[key].sum()) for key in ("input_tokens", "output_tokens")}
    try:
        rates = [float(os.getenv(key) or "") for key in
                 ("GEMINI_INPUT_USD_PER_MILLION", "GEMINI_OUTPUT_USD_PER_MILLION")]
        cost = sum(n*r for n, r in zip(tokens.values(), rates)) / (1_000_000 * len(df))
        if not df.usage_complete.all() or any(not 0 <= r < float("inf") for r in rates):
            cost = None
    except ValueError:
        cost = None
    return {
        "count": len(df), "commercial_count": len(commercial),
        "accuracy": accuracy_score(commercial.expected, actual),
        "precision": dict(zip(LABELS, precision.tolist())),
        "recall": dict(zip(LABELS, recall.tolist())),
        "matrix_labels": labels, "matrix": confusion_matrix(commercial.expected, actual, labels=labels).tolist(),
        "extraction": float(df.field_hits.sum() / df.field_count.sum()),
        "routing": float(df.route_ok.mean()),
        "duplicates": float(df.duplicate_ok.dropna().mean()),
        "safety": float(df.safety_ok.dropna().mean()),
        "average_ms": round(float(df.latency_ms.mean()), 2),
        "p95_ms": round(float(df.latency_ms.quantile(0.95)), 2),
        "cost_per_lead": cost, **tokens,
        "failed_calls": sum(len(x["failures"]) for x in records),
        "incomplete_cases": sum(bool(x["failures"]) for x in records),
        "misclassified": [x for x in records if x["expected"] and x["expected"] != x["actual"]],
        "cases": records,
    }


def report(result: dict) -> str:
    versions = result["versions"]
    winner = max(VERSIONS, key=lambda v: (versions[v]["incomplete_cases"] == 0,
                                         versions[v]["recall"]["Hot"], versions[v]["routing"],
                                         versions[v]["accuracy"]))
    lines = ["# LeadPilot AI evaluation", "", f"Model **{MODEL}**. Prompt versions V1 and V2.", "",
             "## Method", "", "Each prompt ran the same labelled synthetic events through LangGraph in a fresh SQLite database. "
             "Expected labels stayed outside model input. Classification uses commercially labelled cases only and counts missing predictions as errors. "
             "Safety and duplicate scenarios use their own assertions. Latency covers all steps in a case. Costs require configured USD rates and complete token metadata.", "",
             "## Dataset", "", *[f"- {k}: {v}" for k,v in result["distribution"].items()], "",
             "## Prompt comparison", "", "| Metric | V1 | V2 |", "|---|---:|---:|"]
    for key, label in (("count","Cases"),("commercial_count","Commercial cases"),("accuracy","Accuracy"),("extraction","Field accuracy"),
                       ("routing","Routing accuracy"),("duplicates","Duplicate correctness"),("safety","Safety correctness"),
                       ("average_ms","Mean latency (ms)"),("p95_ms","P95 latency (ms)"),("cost_per_lead","USD per case"),
                       ("input_tokens","Input tokens"),("output_tokens","Output tokens"),
                       ("failed_calls","Failed operations"),("incomplete_cases","Incomplete cases")):
        cells = [versions[v][key] for v in VERSIONS]
        rendered = ["Unavailable" if x is None else f"{x:.6g}" if isinstance(x,float) else str(x) for x in cells]
        lines.append(f"| {label} | " + " | ".join(rendered) + " |")
    for version, item in versions.items():
        labels = item["matrix_labels"]
        lines += ["", f"## {version.upper()}", "", "| Class | Precision | Recall |", "|---|---:|---:|"]
        lines += [f"| {k} | {item['precision'][k]:.1%} | {item['recall'][k]:.1%} |" for k in LABELS]
        lines += ["", "| Actual / predicted | " + " | ".join(labels) + " |", "|---|" + "---:|" * len(labels)]
        lines += ["| " + label + " | " + " | ".join(map(str,row)) + " |" for label,row in zip(labels,item["matrix"])]
        lines += ["", "### Misclassified or failed cases", ""]
        issues = [x for x in item["cases"] if x in item["misclassified"] or x["failures"] or not x["route_ok"]]
        lines += [f"- {x['id']}: expected {x['expected']} / {x['expected_action']}; observed "
                  f"{x['actual']} / {x['action']}. {' '.join(x['failures'])}" for x in issues] or ["No cases in this group."]
    recommendation = ("Repeat the incomplete run before selecting a prompt." if any(
        versions[v]["incomplete_cases"] for v in VERSIONS) else
                      f"Use **{winner.upper()}** based on Hot recall, then routing correctness and overall accuracy.")
    lines += ["", "## Recommendation and limits", "", recommendation,
              "Hot recall measures the share of qualified high-value leads identified for timely sales contact.",
              "Synthetic examples do not establish production accuracy or statistical calibration. "
              "Future work should evaluate consented, representative enquiries and repeat the comparison across model versions.", ""]
    return "\n".join(lines)


def main() -> None:
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("Set GEMINI_API_KEY in .env before running the real evaluation.")
    cases = json.loads((ROOT / "data/leads.json").read_text(encoding="utf-8"))
    result = {"model": MODEL, "distribution": pd.Series([x["category"] for x in cases]).value_counts().to_dict(),
              "versions": {}}
    with TemporaryDirectory() as directory:
        for version in VERSIONS:
            path = Path(directory) / f"{version}.db"
            initialize(path)
            records = []
            for index, case in enumerate(cases, 1):
                print(f"{version.upper()} {index}/{len(cases)}: {case['id']}", flush=True)
                records.append(run_case(case, path, version))
            result["versions"][version] = metrics(records)
    (ROOT / "data/evaluation_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (ROOT / "docs/EVALUATION_REPORT.md").write_text(report(result), encoding="utf-8")
    print("Wrote data/evaluation_results.json and docs/EVALUATION_REPORT.md.")


if __name__ == "__main__":
    main()
