"""Retrieval stress test: recall by pipeline stage, latency percentiles, concurrency.

Calls the production `retrieve_sop_context` unchanged and times its stages by
wrapping the functions it calls. Abstain is disabled during the run and applied
afterwards, so one pass reports both thresholds.

    python -m evals.stress_retrieval
"""

import datetime
import json
import platform
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings
from sentence_transformers import CrossEncoder
from src.rag import rerank, retriever

load_dotenv()

TICKETS = Path("evals/tickets_500.jsonl")
OUT = Path("evals/stress_retrieval_results.json")
THRESHOLDS = (-9.0, -7.0, 0.5)
CONCURRENCY = (1, 4, 8, 16)
DEVICE = "cpu"  # the hosted demo has no GPU
STAGES = ("embed", "dense_search", "bm25", "rerank", "client_setup", "total")

_local = threading.local()


def timed(stage, fn):
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            ms = (time.perf_counter() - start) * 1000
            _local.t[stage] = _local.t.get(stage, 0.0) + ms

    return wrapper


def instrument():
    OpenAIEmbeddings.embed_query = timed("embed", OpenAIEmbeddings.embed_query)
    Chroma.similarity_search_with_relevance_scores = timed(
        "dense_search_incl_embed", Chroma.similarity_search_with_relevance_scores
    )
    retriever.get_vector_store = timed("client_setup", retriever.get_vector_store)
    retriever.bm25_ranked_files = timed("bm25", retriever.bm25_ranked_files)
    fuse, rank = retriever.rrf_fuse, retriever.rerank_files

    def spy_fuse(dense, lexical):
        fused = fuse(dense, lexical)
        _local.r.update(dense=list(dense), bm25=list(lexical), fused=list(fused))
        return fused

    def spy_rank(query, files, parents):
        ranked = timed("rerank", rank)(query, files, parents)
        _local.r["rerank"] = [name for name, _ in ranked]
        _local.r["top_score"] = ranked[0][1] if ranked else None
        return ranked

    retriever.rrf_fuse, retriever.rerank_files = spy_fuse, spy_rank
    retriever.ABSTAIN_THRESHOLD = float("-inf")


def one(row):
    _local.t, _local.r = {}, {}
    start = time.perf_counter()
    try:
        retriever.retrieve_sop_context(row["query"], k=2)
        error = None
    except Exception as exc:  # record, keep loading
        error = type(exc).__name__
    t = _local.t
    t["total"] = (time.perf_counter() - start) * 1000
    if "dense_search_incl_embed" in t:
        t["dense_search"] = t.pop("dense_search_incl_embed") - t.get("embed", 0.0)
    return {**row, **_local.r, "ms": t, "error": error}


def percentiles(values):
    if not values:
        return None
    p50, p95, p99 = np.percentile(values, [50, 95, 99])
    return {"p50": round(p50, 1), "p95": round(p95, 1), "p99": round(p99, 1), "max": round(max(values), 1)}


def load_pass(rows, workers):
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one, rows))
    wall = time.perf_counter() - start
    ok = [r for r in results if not r["error"]]
    errors: dict[str, int] = {}
    for r in results:
        if r["error"]:
            errors[r["error"]] = errors.get(r["error"], 0) + 1
    stats = {
        "concurrency": workers,
        "requests": len(results),
        "errors": errors,
        "wall_s": round(wall, 1),
        "qps": round(len(ok) / wall, 2),
        "latency_ms": {s: percentiles([r["ms"][s] for r in ok if s in r["ms"]]) for s in STAGES},
    }
    return stats, results


def recall(results):
    pos = [r for r in results if not r["negative"] and not r["error"]]
    out = {"positives": len(pos)}
    for stage in ("dense", "bm25", "fused", "rerank"):
        ranks = [
            r[stage].index(r["expected_sop"]) + 1 if r["expected_sop"] in r[stage] else None for r in pos
        ]
        out[stage] = {
            f"recall@{k}": round(sum(x is not None and x <= k for x in ranks) / len(pos), 3)
            for k in (1, 2, 8)
        }
        out[stage]["mrr@8"] = round(sum(1 / x for x in ranks if x and x <= 8) / len(pos), 3)
    return out


def at_threshold(results, thr):
    ok = [r for r in results if not r["error"]]
    pos = [r for r in ok if not r["negative"]]
    neg = [r for r in ok if r["negative"]]

    def kept(r):
        return r["top_score"] is not None and r["top_score"] >= thr

    return {
        "threshold": thr,
        "recall@1": round(sum(kept(r) and r["rerank"][0] == r["expected_sop"] for r in pos) / len(pos), 3),
        "recall@2": round(sum(kept(r) and r["expected_sop"] in r["rerank"][:2] for r in pos) / len(pos), 3),
        "positives_abstained": round(sum(not kept(r) for r in pos) / len(pos), 3),
        "negatives_abstained": round(sum(not kept(r) for r in neg) / len(neg), 3),
    }


def breakdown(results, key):
    groups: dict[str, list] = {}
    for r in results:
        if not r["negative"] and not r["error"]:
            groups.setdefault(r[key], []).append(r["expected_sop"] in r["rerank"][:2])
    return {
        name: round(sum(v) / len(v), 3) for name, v in sorted(groups.items(), key=lambda kv: np.mean(kv[1]))
    }


def main():
    rows = [json.loads(line) for line in TICKETS.read_text().splitlines() if line.strip()]
    rerank._MODEL = CrossEncoder(rerank.MODEL_NAME, device=DEVICE)
    instrument()
    for row in rows[:5]:  # warm up model, BM25 and HTTP connection
        one(row)

    passes, first = [], None
    for workers in CONCURRENCY:
        stats, results = load_pass(rows, workers)
        first = first or results
        passes.append(stats)
        total = stats["latency_ms"]["total"]
        print(f"c={workers:<3} qps={stats['qps']:<7} total={total} errors={stats['errors']}", flush=True)

    report = {
        "measured_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "machine": f"{platform.system()} {platform.machine()}, rerank device={DEVICE}",
        "tickets": len(rows),
        "recall_no_abstain": recall(first),
        "thresholds": [at_threshold(first, t) for t in THRESHOLDS],
        "recall@2_by_style": breakdown(first, "style"),
        "recall@2_by_sop": breakdown(first, "expected_sop"),
        "load": passes,
        "misses": [
            {k: r[k] for k in ("id", "style", "query", "expected_sop")} | {"got": r["rerank"][:2]}
            for r in first
            if not r["negative"] and not r["error"] and r["expected_sop"] not in r["rerank"][:2]
        ],
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k not in ("misses", "load")}, indent=2))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
