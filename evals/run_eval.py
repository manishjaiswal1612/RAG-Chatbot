"""Golden-set evaluation harness (rag_architecture.md §7).

Runs each case through chatbot.pipeline.answer on a fresh thread and
checks:
  - expected intent (factual / advisory / performance / pii / not_found)
  - required keywords present in the answer (case-insensitive)
  - citation URL contains an expected fragment (allowlisted INDMoney page)

Usage:
    python -m evals.run_eval [--json]

Note: with no LLM key the generator falls back to top-chunk text, so
keyword checks validate retrieval quality, not LLM phrasing. Re-run with
OPENAI_API_KEY set for full generation-path evaluation.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chatbot import pipeline, store  # noqa: E402

GOLDEN = Path(__file__).parent / "golden_queries.json"


def check_case(case: dict, result: dict) -> dict:
    checks = []
    intent = result.get("intent", "")
    expected = case["expect_intent"]

    # not_found covers both relevance-gate declines and LLM declines.
    ok_intent = intent == expected or (
        expected == "not_found" and result.get("declined")
    )
    checks.append(("intent", ok_intent, f"expected={expected} got={intent}"))

    answer = (result.get("answer") or "").lower()
    for kw in case.get("expect_keywords", []):
        checks.append((f"keyword:{kw}", kw.lower() in answer,
                       f"missing '{kw}'"))

    cite = result.get("citation_url") or ""
    frag = case.get("expect_citation_contains")
    if frag:
        checks.append(("citation", frag in cite, f"cite={cite or 'none'}"))
    elif expected in ("advisory", "pii"):
        # refusal replies should cite an educational source, not a scheme page
        checks.append(("citation_edu", "amfi" in cite or "sebi" in cite,
                       f"cite={cite or 'none'}"))

    passed = all(c[1] for c in checks)
    return {"id": case["id"], "query": case["query"], "passed": passed,
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
            "intent": intent, "answer": result.get("answer", "")[:200],
            "citation_url": cite}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true", help="emit JSON report")
    args = ap.parse_args()

    cases = json.loads(GOLDEN.read_text(encoding="utf-8"))["cases"]
    thread_id = store.create_thread("eval-run")

    results, t0 = [], time.time()
    for case in cases:
        # Fresh thread per case for isolation.
        tid = store.create_thread(f"eval-{case['id']}")
        try:
            res = pipeline.answer(tid, case["query"])
        except Exception as e:  # noqa: BLE001
            res = {"answer": f"ERROR: {e}", "intent": "error",
                   "citation_url": None, "declined": True}
        results.append(check_case(case, res))

    elapsed = time.time() - t0
    n_pass = sum(1 for r in results if r["passed"])
    report = {"total": len(results), "passed": n_pass,
              "failed": len(results) - n_pass, "elapsed_s": round(elapsed, 1),
              "results": results}

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for r in results:
            mark = "PASS" if r["passed"] else "FAIL"
            print(f"[{mark}] {r['id']}: {r['query']}")
            for c in r["checks"]:
                if not c["ok"]:
                    print(f"       - {c['name']}: {c['detail']}")
        print(f"\n{n_pass}/{len(results)} passed in {elapsed:.1f}s")
    return 0 if n_pass == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
