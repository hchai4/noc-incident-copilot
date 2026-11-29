"""Retrieval-layer stress test: 500 synthetic alarm tickets through the real retriever.

    uv run python -m src.rag.indexer                     # once; needs OPENAI_API_KEY (embeddings)
    RETRIEVAL_ABSTAIN_THRESHOLD=0.5 PYTHONPATH=. uv run python evals/retrieval_stress.py

Measures, per query, wall-clock latency of `retrieve_sop_context` (ChromaDB dense search +
BM25 + RRF + cross-encoder rerank) with a per-stage breakdown, then reports P50/P95/P99,
throughput, and Recall@k / MRR against the ground truth in evals/stress_alarms_500.jsonl.
No LLM drafting happens here; the only network call is the query embedding.

Dense latency includes the OpenAI embedding round trip, so it varies with network and region.
Optional gates (`--max-p95-ms`, `--min-recall-at-2`) turn the run into a pass/fail check.
"""

import argparse
import json
import os
import platform
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from evals.stats_utils import latency_summary

DATASET = Path("evals/stress_alarms_500.jsonl")
OUT = Path("evals/retrieval_stress_results.json")

_tl = threading.local()
STAGES = ("dense_init", "dense_search", "bm25", "rerank")


def _add(stage: str, seconds: float) -> None:
    stages = getattr(_tl, "stages", None)
    if stages is not None:
        stages[stage] = stages.get(stage, 0.0) + seconds


def install_timers() -> None:
    """Wrap the retriever's collaborators so each stage reports its own time (no source changes)."""
    import src.rag.retriever as R

    def timed(fn, stage):
        def wrapper(*a, **kw):
            t = time.perf_counter()
            try:
                return fn(*a, **kw)
            finally:
                _add(stage, time.perf_counter() - t)

        return wrapper

    class _TimedStore:
        def __init__(self, store):
            self._store = store

        def similarity_search_with_relevance_scores(self, *a, **kw):
            t = time.perf_counter()
            try:
                return self._store.similarity_search_with_relevance_scores(*a, **kw)
            finally:
                _add("dense_search", time.perf_counter() - t)

    orig_store = R.get_vector_store

    def store():
        t = time.perf_counter()
        s = orig_store()
        _add("dense_init", time.perf_counter() - t)
        return _TimedStore(s)

    R.get_vector_store = store
    R.bm25_ranked_files = timed(R.bm25_ranked_files, "bm25")
    R.rerank_files = timed(R.rerank_files, "rerank")


def ranked_files(evidence: list[dict]) -> list[str]:
    files: list[str] = []
    for row in evidence:
        if row["source_file"] not in files:
            files.append(row["source_file"])
    return files


def run_one(row: dict, k: int, retrieve) -> dict:
    _tl.stages = {}
    t = time.perf_counter()
    _, evidence = retrieve(row["query"], k=k)
    total = time.perf_counter() - t
    stages = {s: round(_tl.stages.get(s, 0.0) * 1000, 3) for s in STAGES}
    _tl.stages = None
    return {
        "id": row["id"],
        "expected_sop": row["expected_sop"],
        "difficulty": row["difficulty"],
        "ranked": ranked_files(evidence),
        "top_score": evidence[0]["relevance_score"] if evidence else None,
        "latency_ms": round(total * 1000, 3),
        "stages_ms": stages,
    }


def score(results: list[dict], k: int) -> dict:
    pos = [r for r in results if r["expected_sop"]]
    neg = [r for r in results if not r["expected_sop"]]

    def hit_at(r, n):
        return r["expected_sop"] in r["ranked"][:n]

    def rr(r):
        return 1.0 / (r["ranked"].index(r["expected_sop"]) + 1) if r["expected_sop"] in r["ranked"] else 0.0

    recall = {f"recall@{n}": round(sum(hit_at(r, n) for r in pos) / len(pos), 4) for n in range(1, k + 1)}
    recall["mrr"] = round(sum(rr(r) for r in pos) / len(pos), 4)
    recall["abstained_positives"] = sum(1 for r in pos if not r["ranked"])

    def group(key):
        out = {}
        for g in sorted({r[key] for r in pos}):
            rows = [r for r in pos if r[key] == g]
            out[g] = {
                "n": len(rows),
                "recall@1": round(sum(hit_at(r, 1) for r in rows) / len(rows), 4),
                f"recall@{k}": round(sum(hit_at(r, k) for r in rows) / len(rows), 4),
            }
        return out

    worst = sorted(group("expected_sop").items(), key=lambda kv: kv[1]["recall@1"])[:5]
    return {
        "positives": len(pos),
        "negatives": len(neg),
        **recall,
        "negative_abstain_rate": round(sum(1 for r in neg if not r["ranked"]) / len(neg), 4) if neg else None,
        "negative_false_positive_rate": round(sum(1 for r in neg if r["ranked"]) / len(neg), 4)
        if neg
        else None,
        "by_difficulty": group("difficulty"),
        "by_sop": group("expected_sop"),
        "weakest_sops": [{"sop": s, **v} for s, v in worst],
        "misses": [
            {"id": r["id"], "expected": r["expected_sop"], "got": r["ranked"][:k]}
            for r in pos
            if not hit_at(r, k)
        ][:30],
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", type=Path, default=DATASET)
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--k", type=int, default=2, help="top-k files returned (production uses 2)")
    p.add_argument(
        "--concurrency", type=int, default=1, help="parallel queries; >1 measures behavior under load"
    )
    p.add_argument("--warmup", type=int, default=5, help="untimed queries to load the cross-encoder / BM25")
    p.add_argument("--limit", type=int, default=0, help="only the first N rows (smoke test)")
    p.add_argument("--max-p95-ms", type=float, default=None, help="gate: fail if total P95 exceeds this")
    p.add_argument("--min-recall-at-2", type=float, default=None, help="gate: fail if Recall@2 is below this")
    args = p.parse_args()

    from src.rag.rerank import ABSTAIN_THRESHOLD
    from src.rag.retriever import retrieve_sop_context

    rows = [json.loads(line) for line in args.dataset.read_text().splitlines() if line.strip()]
    if args.limit:
        rows = rows[: args.limit]
    install_timers()

    t0 = time.perf_counter()
    for row in rows[: args.warmup]:
        retrieve_sop_context(row["query"], k=args.k)
    cold_start_s = round(time.perf_counter() - t0, 2)
    print(
        f"warmup {args.warmup} queries in {cold_start_s}s; running {len(rows)} queries, concurrency={args.concurrency}"
    )

    wall = time.perf_counter()
    if args.concurrency > 1:
        with ThreadPoolExecutor(args.concurrency) as pool:
            results = list(pool.map(lambda r: run_one(r, args.k, retrieve_sop_context), rows))
    else:
        results = [run_one(r, args.k, retrieve_sop_context) for r in rows]
    wall = time.perf_counter() - wall

    totals = [r["latency_ms"] for r in results]
    lat = latency_summary(totals)
    stage_stats = {s: latency_summary([r["stages_ms"][s] for r in results]) for s in STAGES}
    quality = score(results, args.k)

    report = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset": str(args.dataset),
        "queries": len(results),
        "k": args.k,
        "concurrency": args.concurrency,
        "abstain_threshold": ABSTAIN_THRESHOLD,
        "env": {"python": platform.python_version(), "platform": platform.platform(), "cpus": os.cpu_count()},
        "cold_start_s": cold_start_s,
        "latency_ms": lat,
        "stage_latency_ms": stage_stats,
        "throughput_qps": round(len(results) / wall, 2),
        "wall_s": round(wall, 2),
        "quality": quality,
        "results": results,
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n")

    print(
        f"\nlatency ms  p50={lat['p50']}  p95={lat['p95']}  p99={lat['p99']}  max={lat['max']}  qps={report['throughput_qps']}"
    )
    for s in STAGES:
        print(f"  {s:13} p50={stage_stats[s]['p50']:>8}  p95={stage_stats[s]['p95']:>8}")
    q = quality
    print(
        f"recall@1={q['recall@1']}  recall@{args.k}={q.get(f'recall@{args.k}')}  mrr={q['mrr']}  "
        f"abstained_pos={q['abstained_positives']}  neg_abstain={q['negative_abstain_rate']}"
    )
    for item in q["weakest_sops"]:
        print(f"  weak: {item['sop']} recall@1={item['recall@1']} (n={item['n']})")
    print(f"wrote {args.out}")

    failed = False
    if args.max_p95_ms is not None and lat["p95"] > args.max_p95_ms:
        print(f"::error::P95 {lat['p95']} ms exceeds {args.max_p95_ms} ms")
        failed = True
    if args.min_recall_at_2 is not None:
        got = q.get("recall@2", 0.0)
        if got < args.min_recall_at_2:
            print(f"::error::Recall@2 {got} below {args.min_recall_at_2}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
