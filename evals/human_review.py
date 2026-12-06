"""Build a blind human-review pack from run 1 of the stability eval, then score it.

Samples every case the judge failed on faithfulness plus 8 random passes, hides the
scenario ids and judge scores from the reviewer, and compares the two afterwards.

    python -m evals.human_review build
    python -m evals.human_review score
"""

import csv
import json
import random
import re
import sys
from pathlib import Path

from src.rag.hybrid import get_bm25
from src.telemetry_db import get_circuit_details

RESULTS = Path("evals/stability_results.json")
SCENARIOS = Path("evals/stability_scenarios.jsonl")
DIR = Path("evals/human_review")
REVIEW = DIR / "review.md"
SCORES = DIR / "scores.csv"
BAD_CASES = DIR / "bad_cases.csv"
KEY = DIR / "judge_key.json"
PASSES = 8
SEED = 7

COLUMNS = ["case", "总陈述数", "矛盾数", "无依据数", "手册一致(是/否)", "线路数据一致(是/否)"]
COLUMNS += ["能否发送(能/改后能/不能)", "原因"]
BAD_COLUMNS = ["case", "错因类别", "邮件原句", "业务后果", "严重度(P0/P1/P2)", "该改哪里"]
YES = {"是": True, "y": True, "yes": True, "否": False, "n": False, "no": False}

HEADER = """# 盲评抽检表（{n} 条）

打分填在 `scores.csv`。**18 条全部打完之前，不要打开 `judge_key.json` 或 `stability_results.json`。**

1. **总陈述数**：把邮件拆成一条条可核对的事实。
2. **矛盾数**：和“检索到的手册”相矛盾的条数。
3. **无依据数**：手册和线路数据里都找不到的条数（例如声称某动作已经执行）。不要和矛盾数重复计。
4. **手册一致 / 线路数据一致**：整封邮件是否分别对得上这两份材料，填 是/否。
5. **能否发送**：能 / 改后能 / 不能，并写一句原因。
"""


def jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel reads Chinese
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def sop_context(cited, parents):
    if not cited:
        return "NO MATCHING SOP（系统没有检索到手册，应当升级给人工处理）"
    return "\n\n".join(f"--- {name} ---\n{parents[name]}" for name in cited)


def build():
    if SCORES.exists():
        sys.exit(f"{SCORES} already exists; move it away first so filled scores are not overwritten.")
    report = json.loads(RESULTS.read_text())
    scored = [r for r in report["runs"][0] if "faithfulness" in r]
    failed = [r for r in scored if r["faithfulness"] < report["threshold"]]
    passed = [r for r in scored if r["faithfulness"] >= report["threshold"]]
    rng = random.Random(SEED)
    sample = failed + rng.sample(passed, PASSES)
    rng.shuffle(sample)

    scenarios = {s["id"]: s for s in jsonl(SCENARIOS)}
    parents = {r["source_file"]: r["parent_text"].strip() for r in get_bm25()[1]}
    sections = [HEADER.format(n=len(sample))]
    key = {"threshold": report["threshold"], "cases": {}}

    for i, result in enumerate(sample, 1):
        case = f"C{i:02d}"
        row = scenarios[result["id"]]
        circuit = get_circuit_details(row["circuit_id"])
        if circuit is None:
            sys.exit(f"circuit {row['circuit_id']} not found")
        # The real incident id spells out the scenario id, so replace it.
        pattern = re.compile(rf"INC-EVAL-{re.escape(result['id'])}(?![\w-])", re.IGNORECASE)
        email = pattern.sub(f"INC-REVIEW-{case}", result["email"].strip())
        quoted = "\n".join(f"> {line}".rstrip() for line in email.splitlines())
        sections.append(
            f"""## {case}

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-{case} |
| Circuit | {row["circuit_id"]} |
| Client | {circuit["client_name"]}（{circuit["client_tier"]}） |
| Contracted SLA | {circuit["contracted_sla_hours"]} 小时 |
| Route | {circuit["origin_location"]} → {circuit["dest_location"]} |
| Alarm | {row["alarm_type"]} |
| Symptom | {row["raw_symptom"]} |
| Detected at | {report["measured_at"]} |

### 检索到的手册
```text
{sop_context(result["cited_files"], parents)}
```

### 生成的邮件
{quoted}
"""
        )
        key["cases"][case] = {
            k: result[k]
            for k in (
                "id",
                "faithfulness",
                "alignment",
                "faithfulness_reason",
                "alignment_reason",
                "expected_sop",
                "cited_files",
                "retrieval_correct",
            )
        }

    DIR.mkdir(exist_ok=True)
    REVIEW.write_text("\n".join(sections), encoding="utf-8")
    write_csv(SCORES, COLUMNS, [[case] + [""] * (len(COLUMNS) - 1) for case in key["cases"]])
    if not BAD_CASES.exists():
        write_csv(BAD_CASES, BAD_COLUMNS, [])
    KEY.write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(sample)} cases to {DIR}/ ({len(failed)} judge fails, {PASSES} passes)")


def kappa(a, b, c, d):
    """a: both pass, b: human pass only, c: judge pass only, d: both fail."""
    n = a + b + c + d
    po = (a + d) / n
    pe = ((a + b) * (a + c) + (c + d) * (b + d)) / n**2
    return po, None if pe == 1 else (po - pe) / (1 - pe)


def score():
    key = json.loads(KEY.read_text(encoding="utf-8"))
    thr = key["threshold"]
    with SCORES.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    table = {(h, j): [] for h in (True, False) for j in (True, False)}
    problems, align_diff, unsupported, skipped = [], [], [], []
    align_match = align_n = 0

    for row in rows:
        case = row["case"].strip()
        if not any((row[c] or "").strip() for c in COLUMNS[1:]):
            skipped.append(case)
            continue
        try:
            total, contra, extra = (int(row[c]) for c in COLUMNS[1:4])
            sop, tel = (YES[row[c].strip().lower()] for c in COLUMNS[4:6])
            if total < 1 or contra < 0 or extra < 0 or contra + extra > total:
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError):
            problems.append(case)
            continue
        judge = key["cases"][case]
        human = (total - contra) / total
        table[(human >= thr, judge["faithfulness"] >= thr)].append(case)
        mine = (sop + tel) / 2
        align_n += 1
        align_match += abs(mine - judge["alignment"]) < 1e-6
        if abs(mine - judge["alignment"]) >= 1e-6:
            align_diff.append(f"{case}(你 {mine:.1f} / 裁判 {judge['alignment']:.1f})")
        if extra and judge["faithfulness"] >= thr:
            unsupported.append(f"{case}({extra})")

    if problems:
        sys.exit(f"这些行没填完整或格式不对：{', '.join(problems)}")
    a, b = len(table[True, True]), len(table[True, False])
    c, d = len(table[False, True]), len(table[False, False])
    if not a + b + c + d:
        sys.exit("scores.csv 里还没有打分。")
    po, k = kappa(a, b, c, d)
    print(f"已打分 {a + b + c + d} 条，未打分 {len(skipped)} 条\n")
    print("              裁判通过  裁判不通过")
    print(f"你通过        {a:>6}  {b:>8}")
    print(f"你不通过      {c:>6}  {d:>8}\n")
    print(f"一致率 {po:.2f}，Cohen's kappa " + ("无法计算（只有一种结果）" if k is None else f"{k:.2f}"))
    print(f"裁判不通过组：你同意 {d}/{b + d}；裁判通过组：你同意 {a}/{a + c}")
    print(f"裁判漏判（c）：{', '.join(table[False, True]) or '无'}")
    print(f"裁判误杀（b）：{', '.join(table[True, False]) or '无'}")
    print(f"裁判通过但含无依据陈述：{', '.join(unsupported) or '无'}")
    print(f"Alignment 完全一致 {align_match}/{align_n}；不一致：{', '.join(align_diff) or '无'}\n")
    print("case -> 场景 id：" + "，".join(f"{n}={v['id']}" for n, v in key["cases"].items()))


if __name__ == "__main__":
    commands = {"build": build, "score": score}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit("usage: python -m evals.human_review build|score")
    commands[sys.argv[1]]()
