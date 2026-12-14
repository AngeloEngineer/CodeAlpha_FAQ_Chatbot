"""Cross-checks on the raw data that settle the questions the profile raised.

Run from the project root:
    python -m faq_chatbot.verification

Questions answered (we never assume, we check):
  1. Do the annotated queries and the User Query Bank contain the same queries?
  2. Which FAQ table does 'FAQ_index' refer to (FAQ_Bank_eval.csv or FAQ_Bank.csv)?
  3. How many relevant ('positive') FAQ items does each query really have?
  4. How clean is the English evaluation FAQ bank?
  5. How was the out-of-scope WebFAQ sample built, and does it overlap with COUGH?
"""

from __future__ import annotations

import argparse
import ast
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

from faq_chatbot import config
from faq_chatbot.oos_filters import normalize_question
from faq_chatbot.provenance import read_manifest

LABEL = "Label (mean score > 3 as positive)"
STOP_WORDS = frozenset(
    "a an the of to in on for and or is are do does did can i my you your how what when where "
    "why which who with be it this that".split()
)


def content_tokens(text: object) -> frozenset[str]:
    return frozenset(t for t in re.findall(r"[a-z0-9]+", str(text).lower()) if t not in STOP_WORDS)


def jaccard(a: frozenset, b: frozenset) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _short(text: object, width: int = 90) -> str:
    text = str(text).replace("\n", " ").strip()
    return text if len(text) <= width else text[:width] + "..."


def load_cough(raw_dir: Path) -> dict[str, pd.DataFrame]:
    folder = Path(raw_dir) / "cough"
    return {
        "annotated": pd.read_csv(folder / "Annotated_Relevance_Set.csv"),
        "full": pd.read_csv(folder / "FAQ_Bank.csv"),
        "eval": pd.read_csv(folder / "FAQ_Bank_eval.csv"),
        "queries": pd.read_csv(folder / "User_Query_Bank.csv"),
    }


def check_queries(annotated: pd.DataFrame, queries: pd.DataFrame) -> list[str]:
    """1. Same queries in the annotation file and in the User Query Bank?"""
    unique = annotated.drop_duplicates("Query_index")[["Query_index", "Query"]]
    in_annotated, in_bank = set(unique["Query"]), set(queries["query"])
    aligned = unique.merge(queries, left_on="Query_index", right_on="index", how="inner")
    same = int((aligned["Query"] == aligned["query"]).sum())
    return [
        "1. QUERIES: annotation file vs User Query Bank",
        f"   distinct queries: annotation file = {len(in_annotated):,} | query bank = {len(in_bank):,}",
        f"   in both = {len(in_annotated & in_bank):,} | only in annotation file = {len(in_annotated - in_bank):,}"
        f" | only in query bank = {len(in_bank - in_annotated):,}",
        f"   same index in both files: {len(aligned):,} | of which same text: {same:,}",
    ]


def check_faq_index(annotated: pd.DataFrame, full: pd.DataFrame, eval_: pd.DataFrame) -> list[str]:
    """2. Which table does FAQ_index point to? Test each hypothesis against a random baseline."""
    merged = eval_[["index", "question"]].merge(full[["index", "question"]], on="index",
                                                how="left", suffixes=("_eval", "_full"))
    same = int((merged["question_eval"].fillna("") == merged["question_full"].fillna("")).sum())
    lines = [
        "2. WHICH FAQ TABLE DOES 'FAQ_index' REFER TO?",
        f"   FAQ_index range in annotations: {annotated['FAQ_index'].min()} to {annotated['FAQ_index'].max()}",
        f"   'index' range: eval table {eval_['index'].min()} to {eval_['index'].max()}"
        f" | full table {full['index'].min()} to {full['index'].max()}",
        f"   eval rows whose question equals the full-table question with the same index: {same:,} / {len(eval_):,}",
    ]
    positives = annotated[annotated[LABEL] == "positive"].head(3000)
    rng = random.Random(0)
    for name, table in (("FAQ_Bank_eval.csv", eval_), ("FAQ_Bank.csv", full)):
        questions = table.set_index("index")["question"].fillna("")
        tokens = {index: content_tokens(text) for index, text in questions.items()}
        missing = sum(index not in tokens for index in positives["FAQ_index"])
        real = [jaccard(content_tokens(q), tokens.get(i, frozenset()))
                for q, i in zip(positives["Query"], positives["FAQ_index"])]
        pool = list(tokens)
        chance = [jaccard(content_tokens(q), tokens[rng.choice(pool)]) for q in positives["Query"]]
        lines.append(f"   join with {name}: mean word overlap query/question = {sum(real) / len(real):.3f}"
                     f" (random pairing: {sum(chance) / len(chance):.3f}) | ids missing: {missing}")
    lines.append("   -> the correct table shows an overlap clearly above the random baseline.")
    return lines


def check_labels(annotated: pd.DataFrame) -> list[str]:
    """3. Candidates and positives per query, and consistency of the labels."""
    per_query = annotated.groupby("Query_index").agg(
        candidates=("FAQ_index", "size"), positives=(LABEL, lambda s: int((s == "positive").sum())))
    rule_mismatch = int(((annotated["Average"] > 3 + 1e-9) != (annotated[LABEL] == "positive")).sum())
    parsed_mean = annotated["Raw_score"].map(lambda s: sum(ast.literal_eval(s)) / len(ast.literal_eval(s)))
    average_mismatch = int(((parsed_mean - annotated["Average"]).abs() > 0.01).sum())
    return [
        "3. RELEVANCE LABELS",
        f"   candidates per query: min {per_query['candidates'].min()} | median {per_query['candidates'].median():.0f}"
        f" | max {per_query['candidates'].max()}",
        f"   positives per query: min {per_query['positives'].min()} | median {per_query['positives'].median():.0f}"
        f" | max {per_query['positives'].max()}",
        f"   queries with NO positive candidate: {int((per_query['positives'] == 0).sum()):,} of {len(per_query):,}",
        f"   duplicated (query, FAQ item) pairs: {int(annotated.duplicated(['Query_index', 'FAQ_index']).sum()):,}",
        f"   rows where label disagrees with 'Average > 3': {rule_mismatch:,}",
        f"   rows where mean(Raw_score) differs from 'Average': {average_mismatch:,}",
    ]


def check_faq_quality(eval_: pd.DataFrame) -> list[str]:
    """4. Quality of the English evaluation FAQ bank."""
    question = eval_["question"].fillna("").astype(str).str.strip()
    answer = eval_["answer"].fillna("").astype(str).str.strip()
    shares = eval_["source"].value_counts()
    lines = [
        "4. QUALITY OF FAQ_Bank_eval.csv",
        f"   items: {len(eval_):,} | web pages: {eval_['url'].nunique():,} | sources: {eval_['source'].nunique()}",
        f"   blank question: {int((question == '').sum())} | question shorter than 10 characters: {int((question.str.len() < 10).sum())}",
        f"   blank answer: {int((answer == '').sum())} | answer longer than 3,000 characters: {int((answer.str.len() > 3000).sum())}",
        f"   items whose question text appears more than once: {int(question[question != ''].duplicated(keep=False).sum()):,}",
        "   top sources (share of items): " + ", ".join(f"{name} {count / len(eval_):.0%}" for name, count in shares.head(6).items()),
    ]
    for kind, group in eval_.groupby("type"):
        lines.append(f"   examples of type '{kind}' ({len(group):,} items):")
        lines += [f"      - {_short(text)}" for text in group["question"].dropna().head(4)]
    return lines


def check_webfaq(raw_dir: Path, eval_: pd.DataFrame, queries: pd.DataFrame) -> list[str]:
    """5. How the out-of-scope sample was built, and its overlap with COUGH."""
    raw_dir = Path(raw_dir)
    block = read_manifest(raw_dir / "MANIFEST.json").get("sources", {}).get("webfaq", {})
    selection = block.get("sampling", {}).get("selection", {})
    download = block.get("sampling", {}).get("download", {})
    lines = [
        "5. OUT-OF-SCOPE SAMPLE (WebFAQ)",
        f"   records scanned: {selection.get('scanned')} | accepted: {selection.get('accepted')} | targets: {selection.get('targets')}",
        f"   rejected because: {selection.get('rejected')}",
        f"   distinct origins kept: {selection.get('distinct_origins')} | download: {download}",
    ]
    sample = pd.read_json(raw_dir / "webfaq_oos_sample.jsonl", lines=True)
    known = {normalize_question(text) for text in list(eval_["question"].dropna()) + list(queries["query"])}
    exact = int(sample["question"].map(lambda text: normalize_question(text) in known).sum())
    lines.append(f"   questions identical to a COUGH question or query: {exact}")

    index_of = defaultdict(list)  # inverted index: word -> FAQ items containing it
    faq_tokens = {}
    for position, text in zip(eval_["index"], eval_["question"].fillna("")):
        faq_tokens[position] = content_tokens(text)
        for token in faq_tokens[position]:
            index_of[token].append(position)
    nearest = []
    for pool, text in zip(sample["pool"], sample["question"]):
        tokens = content_tokens(text)
        candidates = {i for token in tokens for i in index_of.get(token, ())}
        score, best = max(((jaccard(tokens, faq_tokens[i]), i) for i in candidates), default=(0.0, None))
        nearest.append((score, pool, text, best))
    nearest.sort(key=lambda item: -item[0])
    questions = eval_.set_index("index")["question"]
    lines.append(f"   out-of-scope questions with word overlap >= 0.5 to some COUGH question: {sum(s >= 0.5 for s, *_ in nearest)}")
    lines.append("   the 8 closest pairs (to inspect by hand):")
    for score, pool, text, best in nearest[:8]:
        lines.append(f"      {score:.2f} [{pool}] {_short(text, 60)}  <->  {_short(questions.get(best, ''), 60)}")
    return lines


def run_checks(raw_dir: Path) -> list[str]:
    data = load_cough(raw_dir)
    sections = [
        check_queries(data["annotated"], data["queries"]),
        check_faq_index(data["annotated"], data["full"], data["eval"]),
        check_labels(data["annotated"]),
        check_faq_quality(data["eval"]),
        check_webfaq(raw_dir, data["eval"], data["queries"]),
    ]
    return [line for section in sections for line in section + [""]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cross-check the raw data files.")
    parser.add_argument("--raw-dir", type=Path, default=config.RAW_DIR)
    parser.add_argument("--output", type=Path, default=config.REPORTS_DIR / "data_verification.txt")
    args = parser.parse_args(argv)
    report = "\n".join(run_checks(args.raw_dir))
    print(report)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report + "\n", encoding="utf-8")
    print(f"Report saved: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())