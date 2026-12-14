"""Pure evaluation metrics and a command-line TF-IDF evaluation report."""

from __future__ import annotations

import argparse
import random
from dataclasses import dataclass
from typing import Iterable, Protocol, Sequence, TypeVar

from faq_chatbot import config
from faq_chatbot.data_loader import (
    EvalQuery,
    FAQItem,
    load_eval_queries,
    load_faq_items,
    load_oos_questions,
)
from faq_chatbot.oos_filters import normalize_question

ANSWER_CHARS = 1000
_Identifier = TypeVar("_Identifier")


class _MatchLike(Protocol):
    item_index: int
    score: float


class _MatcherLike(Protocol):
    def search(self, query: str, k: int = 5) -> list[_MatchLike]: ...


@dataclass(frozen=True)
class QueryResult:
    """Ranking metrics for one answerable evaluation query."""

    query_index: int
    text: str
    ranked_ids: tuple[int, ...]
    top_score: float
    top1_correct: bool
    hit5: bool
    rr: float


def index_text(item: FAQItem, mode: str) -> str:
    """Return the text indexed for an FAQ item in the requested mode."""
    if mode == "question":
        return item.question
    if mode == "question_answer":
        return item.question + " " + item.answer[:ANSWER_CHARS]
    raise ValueError(f"Unknown index mode: {mode}")


def split_ids(
    ids: Iterable[_Identifier], seed: int = 42
) -> tuple[list[_Identifier], list[_Identifier]]:
    """Split unique identifiers deterministically, independent of input order."""
    identifiers = sorted(set(ids))
    random.Random(seed).shuffle(identifiers)
    dev_size = (len(identifiers) + 1) // 2
    return identifiers[:dev_size], identifiers[dev_size:]


def hit_at_k(ranked_ids: Iterable[int], positives: Iterable[int], k: int) -> bool:
    """Return whether any positive item appears within the first ``k`` ranks."""
    if k <= 0:
        return False
    positive_ids = set(positives)
    return any(item_id in positive_ids for item_id in list(ranked_ids)[:k])


def reciprocal_rank(
    ranked_ids: Iterable[int], positives: Iterable[int], cutoff: int = 10
) -> float:
    """Return the reciprocal rank of the first positive within ``cutoff``."""
    if cutoff <= 0:
        return 0.0
    positive_ids = set(positives)
    for rank, item_id in enumerate(list(ranked_ids)[:cutoff], start=1):
        if item_id in positive_ids:
            return 1.0 / rank
    return 0.0


def evaluate_answerable(
    matcher: _MatcherLike, queries: Iterable[EvalQuery], k: int = 10
) -> list[QueryResult]:
    """Evaluate answerable queries against the top ``k`` matcher results."""
    results = []
    for query in queries:
        if not query.answerable:
            continue
        matches = matcher.search(query.text, k)
        ranked_ids = tuple(match.item_index for match in matches)
        results.append(
            QueryResult(
                query_index=query.query_index,
                text=query.text,
                ranked_ids=ranked_ids,
                top_score=matches[0].score if matches else 0.0,
                top1_correct=hit_at_k(ranked_ids, query.positives, 1),
                hit5=hit_at_k(ranked_ids, query.positives, 5),
                rr=reciprocal_rank(ranked_ids, query.positives, cutoff=10),
            )
        )
    return results


def top_scores(matcher: _MatcherLike, texts: Iterable[str]) -> list[float]:
    """Return the best match score for each text, or zero when none exists."""
    scores = []
    for text in texts:
        matches = matcher.search(text, 1)
        scores.append(matches[0].score if matches else 0.0)
    return scores


def threshold_table(
    results: Sequence[QueryResult],
    reject_scores: dict[str, list[float]],
    thresholds: Iterable[float],
) -> list[dict[str, float | None]]:
    """Measure answer and rejection rates at each score threshold."""
    table = []
    for threshold in thresholds:
        answered_results = [
            result for result in results if result.top_score >= threshold
        ]
        table_row: dict[str, float | None] = {
            "threshold": threshold,
            "answered": len(answered_results) / len(results) if results else 0.0,
            "precision_when_answered": (
                sum(result.top1_correct for result in answered_results)
                / len(answered_results)
                if answered_results
                else None
            ),
        }
        for group, scores in reject_scores.items():
            table_row[group] = (
                sum(score >= threshold for score in scores) / len(scores)
                if scores
                else 0.0
            )
        table.append(table_row)
    return table


def failure_breakdown(
    results: Iterable[QueryResult],
    queries: Iterable[EvalQuery],
    items: Iterable[FAQItem],
) -> dict:
    """Classify top-ranked errors and calculate strict and lenient hit rates."""
    results = list(results)
    queries_by_id = {query.query_index: query for query in queries}
    items_by_id = {item.index: item for item in items}
    normalized_by_id = {
        item.index: normalize_question(item.question) for item in items_by_id.values()
    }
    counts = {
        "duplicate_of_positive": 0,
        "judged_not_relevant": 0,
        "unjudged": 0,
    }
    unjudged_examples = []

    for result in results:
        if result.top1_correct:
            continue

        query = queries_by_id.get(result.query_index)
        first_id = result.ranked_ids[0] if result.ranked_ids else None
        category = "unjudged"
        first_question = "(no FAQ result)"
        if first_id is not None:
            first_item = items_by_id.get(first_id)
            if first_item is not None:
                first_question = first_item.question

            positive_questions = (
                {
                    normalized_by_id[positive_id]
                    for positive_id in query.positives
                    if positive_id in normalized_by_id
                }
                if query is not None
                else set()
            )
            first_normalized = normalized_by_id.get(first_id)
            if first_normalized is not None and first_normalized in positive_questions:
                category = "duplicate_of_positive"
            elif query is not None and first_id in query.scores:
                category = "judged_not_relevant"

        counts[category] += 1
        if category == "unjudged" and len(unjudged_examples) < 8:
            unjudged_examples.append(
                (result.text, first_question, result.top_score)
            )

    n_queries = len(results)
    n_misses = sum(counts.values())
    hit1_strict = (n_queries - n_misses) / n_queries if n_queries else 0.0
    hit1_lenient = (
        n_queries - n_misses + counts["duplicate_of_positive"]
    ) / n_queries if n_queries else 0.0
    hit1_upper_bound = (
        n_queries - n_misses
        + counts["duplicate_of_positive"]
        + counts["unjudged"]
    ) / n_queries if n_queries else 0.0
    return {
        "n_queries": n_queries,
        "n_misses": n_misses,
        "counts": counts,
        "hit1_strict": hit1_strict,
        "hit1_lenient": hit1_lenient,
        "hit1_upper_bound": hit1_upper_bound,
        "unjudged_examples": unjudged_examples,
    }


def _format_percent(value: float | None) -> str:
    """Format a metric as a percentage, showing undefined values as a dash."""
    return "—" if value is None else f"{value:.1%}"


def _build_report(
    items: Sequence[FAQItem],
    results: Sequence[QueryResult],
    table: Sequence[dict[str, float | None]],
    answerable_count: int,
    breakdown: dict,
    mode: str,
    matcher_name: str,
    split: str,
    group_counts: dict[str, int],
) -> str:
    """Build the human-readable evaluation report."""
    count = len(results)
    hit1 = sum(result.top1_correct for result in results) / count if count else 0.0
    hit5 = sum(result.hit5 for result in results) / count if count else 0.0
    mrr = sum(result.rr for result in results) / count if count else 0.0
    lines = [
        f"{matcher_name} FAQ evaluation ({mode})",
        f"Answerable queries: {answerable_count}",
        f"Evaluated queries: {count}",
        f"Split: {split}",
        "Group counts: "
        + ", ".join(f"{name}={value}" for name, value in group_counts.items()),
        f"Hit@1: {hit1:.4f}",
        f"Hit@5: {hit5:.4f}",
        f"MRR@10: {mrr:.4f}",
        "",
        "Threshold table:",
    ]
    group_names = [
        name
        for name in (table[0].keys() if table else ())
        if name not in {"threshold", "answered", "precision_when_answered"}
    ]
    lines.append(
        "threshold | answered | precision_when_answered"
        + "".join(f" | {name}" for name in group_names)
    )
    for row in table:
        lines.append(
            f"{row['threshold']:.1f} | {_format_percent(row['answered'])} | "
            f"{_format_percent(row['precision_when_answered'])}"
            + "".join(f" | {_format_percent(row[name])}" for name in group_names)
        )

    lines.extend(
        [
            "",
            "Failure breakdown:",
            f"Queries: {breakdown['n_queries']} | misses: "
            f"{breakdown['n_misses']} "
            f"({_format_percent(breakdown['n_misses'] / breakdown['n_queries'] if breakdown['n_queries'] else 0.0)})",
            "Counts: "
            + ", ".join(
                f"{category}={count} "
                f"({_format_percent(count / breakdown['n_queries'] if breakdown['n_queries'] else 0.0)})"
                for category, count in breakdown["counts"].items()
            ),
            f"Hit@1 strict: {_format_percent(breakdown['hit1_strict'])}",
            f"Hit@1 lenient: {_format_percent(breakdown['hit1_lenient'])}",
            f"Hit@1 upper bound: {_format_percent(breakdown['hit1_upper_bound'])}",
            "Unjudged examples:",
        ]
    )
    if not breakdown["unjudged_examples"]:
        lines.append("None.")
    for query_text, faq_question, score in breakdown["unjudged_examples"]:
        lines.extend(
            [
                f"- Query: {query_text}",
                f"  Top FAQ: {faq_question}",
                f"  Score: {score:.4f}",
            ]
        )

    item_by_id = {item.index: item for item in items}
    failures = [result for result in results if not result.top1_correct]
    lines.extend(["", "First 10 answerable query failures:"])
    if not failures:
        lines.append("None.")
    for result in failures[:10]:
        first_id = result.ranked_ids[0] if result.ranked_ids else None
        first_question = (
            item_by_id[first_id].question
            if first_id is not None and first_id in item_by_id
            else "(no FAQ result)"
        )
        lines.extend(
            [
                f"- Query: {result.text}",
                f"  Top FAQ: {first_question}",
                f"  Score: {result.top_score:.4f}",
            ]
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Load project data, run evaluation, and save the report."""
    parser = argparse.ArgumentParser(description="Evaluate FAQ retrieval.")
    parser.add_argument(
        "--index",
        choices=["question", "question_answer"],
        default="question",
    )
    parser.add_argument(
        "--matcher",
        choices=["tfidf", "embedding", "fusion", "cascade"],
        default="tfidf",
    )
    parser.add_argument("--weight-tfidf", type=float, default=0.5)
    parser.add_argument("--tfidf-threshold", type=float, default=0.7)
    parser.add_argument(
        "--split",
        choices=["all", "dev", "test"],
        default="all",
    )
    args = parser.parse_args(argv)

    items = load_faq_items()
    query_path = config.RAW_DIR / "cough" / "Annotated_Relevance_Set.csv"
    queries = load_eval_queries(query_path, items)
    oos_questions = load_oos_questions()
    answerable_queries = [query for query in queries if query.answerable]
    unanswerable_queries = [query for query in queries if not query.answerable]
    institutional_questions = [
        question for question in oos_questions if question.pool == "institutional"
    ]
    general_questions = [
        question for question in oos_questions if question.pool == "general"
    ]

    if args.split == "all":
        selected_answerable = answerable_queries
        selected_unanswerable = unanswerable_queries
        selected_institutional = institutional_questions
        selected_general = general_questions
    else:
        answerable_dev, answerable_test = split_ids(
            query.query_index for query in answerable_queries
        )
        unanswerable_dev, unanswerable_test = split_ids(
            query.query_index for query in unanswerable_queries
        )
        institutional_dev, institutional_test = split_ids(
            question.webfaq_id for question in institutional_questions
        )
        general_dev, general_test = split_ids(
            question.webfaq_id for question in general_questions
        )
        selected_ids = {
            "dev": (
                set(answerable_dev),
                set(unanswerable_dev),
                set(institutional_dev),
                set(general_dev),
            ),
            "test": (
                set(answerable_test),
                set(unanswerable_test),
                set(institutional_test),
                set(general_test),
            ),
        }[args.split]
        selected_answerable = [
            query for query in answerable_queries if query.query_index in selected_ids[0]
        ]
        selected_unanswerable = [
            query for query in unanswerable_queries if query.query_index in selected_ids[1]
        ]
        selected_institutional = [
            question
            for question in institutional_questions
            if question.webfaq_id in selected_ids[2]
        ]
        selected_general = [
            question
            for question in general_questions
            if question.webfaq_id in selected_ids[3]
        ]
    selected_queries = selected_answerable + selected_unanswerable
    group_counts = {
        "answerable": len(selected_answerable),
        "cough_unanswerable": len(selected_unanswerable),
        "webfaq_institutional": len(selected_institutional),
        "webfaq_general": len(selected_general),
    }

    text_of = lambda item: index_text(item, args.index)
    if args.matcher == "tfidf":
        from faq_chatbot.matcher import TfidfMatcher

        matcher = TfidfMatcher(items, text_of=text_of)
        matcher_label = "TF-IDF"
    elif args.matcher == "embedding":
        from faq_chatbot.embedding_matcher import EmbeddingMatcher

        matcher = EmbeddingMatcher(items, text_of=text_of)
        matcher_label = "Embedding"
    else:
        from faq_chatbot.embedding_matcher import EmbeddingMatcher
        from faq_chatbot.hybrid_matcher import CascadeMatcher, FusionMatcher
        from faq_chatbot.matcher import TfidfMatcher

        tfidf = TfidfMatcher(items, text_of=text_of)
        embedding = EmbeddingMatcher(items, text_of=text_of)
        if args.matcher == "fusion":
            matcher = FusionMatcher(tfidf, embedding, weight_tfidf=args.weight_tfidf)
            matcher_label = f"Fusion (weight_tfidf={args.weight_tfidf:g})"
        else:
            matcher = CascadeMatcher(
                tfidf, embedding, tfidf_threshold=args.tfidf_threshold
            )
            matcher_label = f"Cascade (tfidf_threshold={args.tfidf_threshold:g})"
    results = evaluate_answerable(matcher, selected_answerable)
    reject_scores = {
        "cough_unanswerable": top_scores(
            matcher, (query.text for query in selected_unanswerable)
        ),
        "webfaq_institutional": top_scores(
            matcher,
            (question.question for question in selected_institutional),
        ),
        "webfaq_general": top_scores(
            matcher,
            (question.question for question in selected_general),
        ),
    }
    thresholds = [step / 10 for step in range(10)]
    table = threshold_table(results, reject_scores, thresholds)
    breakdown = failure_breakdown(results, selected_queries, items)
    report = _build_report(
        items,
        results,
        table,
        answerable_count=len(selected_answerable),
        breakdown=breakdown,
        mode=args.index,
        matcher_name=matcher_label,
        split=args.split,
        group_counts=group_counts,
    )
    print(report, end="")

    split_suffix = "" if args.split == "all" else f"_{args.split}"
    if args.matcher == "fusion":
        matcher_suffix = f"fusion_w{args.weight_tfidf:g}"
    elif args.matcher == "cascade":
        matcher_suffix = f"cascade_t{args.tfidf_threshold:g}"
    else:
        matcher_suffix = args.matcher
    output_path = config.REPORTS_DIR / (
        f"evaluation_{matcher_suffix}_{args.index}{split_suffix}.txt"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    print(f"\nReport saved: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
