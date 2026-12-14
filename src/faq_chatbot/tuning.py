"""Tune hybrid FAQ matcher parameters using the development split only."""

from __future__ import annotations

import argparse

from faq_chatbot import config
from faq_chatbot.data_loader import load_eval_queries, load_faq_items
from faq_chatbot.evaluation import evaluate_answerable, index_text, split_ids
from faq_chatbot.hybrid_matcher import CascadeMatcher, FusionMatcher
from faq_chatbot.matcher import Match, TfidfMatcher


class _CachedSearch:
    """Cache full search rankings so tuning never re-encodes a query."""

    def __init__(self, matcher, max_results: int = 50) -> None:
        self._matcher = matcher
        self._max_results = max_results
        self._cache: dict[str, list[Match]] = {}
        self.n_items = matcher.n_items

    def search(self, query: str, k: int = 5) -> list[Match]:
        """Return a cached prefix of the query's full ranking."""
        if query not in self._cache:
            self._cache[query] = self._matcher.search(
                query, max(k, self._max_results)
            )
        return self._cache[query][:k]


def _metrics(matcher, queries) -> tuple[float, float, float]:
    """Calculate Hit@1, Hit@5 and MRR@10 for a matcher."""
    results = evaluate_answerable(matcher, queries, k=10)
    count = len(results)
    if not count:
        return 0.0, 0.0, 0.0
    return (
        sum(result.top1_correct for result in results) / count,
        sum(result.hit5 for result in results) / count,
        sum(result.rr for result in results) / count,
    )


def main(argv: list[str] | None = None) -> int:
    """Run parameter tuning on the deterministic development split."""
    parser = argparse.ArgumentParser(
        description="Tune hybrid retrieval using the development split only."
    )
    parser.add_argument(
        "--index",
        choices=["question", "question_answer"],
        default="question",
    )
    args = parser.parse_args(argv)

    items = load_faq_items()
    queries = load_eval_queries(
        config.RAW_DIR / "cough" / "Annotated_Relevance_Set.csv",
        items,
    )
    answerable_queries = [query for query in queries if query.answerable]
    dev_ids, _ = split_ids(query.query_index for query in answerable_queries)
    dev_id_set = set(dev_ids)
    dev_queries = [
        query for query in answerable_queries if query.query_index in dev_id_set
    ]

    text_of = lambda item: index_text(item, args.index)
    tfidf = _CachedSearch(TfidfMatcher(items, text_of=text_of))
    from faq_chatbot.embedding_matcher import EmbeddingMatcher

    embedding = _CachedSearch(EmbeddingMatcher(items, text_of=text_of))

    configurations = [
        ("tfidf", tfidf),
        ("embedding", embedding),
    ]
    configurations.extend(
        (
            f"fusion_w{weight:.1f}",
            FusionMatcher(tfidf, embedding, weight_tfidf=weight),
        )
        for weight in (step / 10 for step in range(11))
    )
    configurations.extend(
        (
            f"cascade_t{threshold:.1f}",
            CascadeMatcher(tfidf, embedding, tfidf_threshold=threshold),
        )
        for threshold in (0.5, 0.6, 0.7, 0.8, 0.9)
    )

    lines = [
        f"FAQ matcher tuning (dev split, index={args.index})",
        f"Answerable development queries: {len(dev_queries)}",
        "",
        "matcher | Hit@1 | Hit@5 | MRR@10",
    ]
    for name, matcher in configurations:
        hit1, hit5, mrr = _metrics(matcher, dev_queries)
        lines.append(f"{name} | {hit1:.4f} | {hit5:.4f} | {mrr:.4f}")
    report = "\n".join(lines) + "\n"
    print(report, end="")

    output_path = config.REPORTS_DIR / "tuning_dev.txt"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    print(f"\nReport saved: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
