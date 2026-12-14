"""Load FAQ, evaluation-query, and out-of-scope data from the raw datasets."""

from __future__ import annotations

import ast
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from faq_chatbot import config


class FAQDataError(ValueError):
    """Raised when a source data file is missing or has an invalid structure."""


@dataclass(frozen=True)
class FAQItem:
    """A single FAQ entry from the COUGH evaluation bank."""

    index: int
    question: str
    answer: str
    source: str
    url: str
    type: str


@dataclass(frozen=True)
class EvalQuery:
    """An evaluation query and its annotated FAQ relevance information."""

    query_index: int
    text: str
    scores: dict[int, float]
    positives: frozenset[int]

    @property
    def answerable(self) -> bool:
        """Return whether at least one FAQ is relevant to this query."""
        return bool(self.positives)


@dataclass(frozen=True)
class OOSQuestion:
    """An out-of-scope question sampled from the WebFAQ dataset."""

    webfaq_id: str
    question: str
    origin: str
    url: str
    pool: str


def _read_csv(path: Path, required_columns: set[str]) -> list[dict[str, str]]:
    """Read a CSV file and report missing files or required columns clearly."""
    path = Path(path)
    if not path.is_file():
        raise FAQDataError(f"Data file does not exist: {path}")

    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or ())
            missing = sorted(required_columns - columns)
            if missing:
                raise FAQDataError(
                    f"{path} is missing required columns: {', '.join(missing)}"
                )
            return list(reader)
    except OSError as exc:
        raise FAQDataError(f"Cannot read data file {path}: {exc}") from exc


def _required_int(value: str, column: str, path: Path) -> int:
    """Parse an integer CSV value and attach source context to errors."""
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise FAQDataError(f"Invalid {column} value in {path}: {value!r}") from exc


def load_faq_items(
    path: Path = config.RAW_DIR / "cough" / "FAQ_Bank_eval.csv",
) -> list[FAQItem]:
    """Load usable FAQ rows, using the curated ``answer`` column."""
    path = Path(path)
    rows = _read_csv(path, {"index", "question", "answer", "source", "url", "type"})
    items = []
    for row in rows:
        question = (row.get("question") or "").strip()
        answer = (row.get("answer") or "").strip()
        if not question or not answer:
            continue
        items.append(
            FAQItem(
                index=_required_int(row.get("index", ""), "index", path),
                question=question,
                answer=answer,
                source=(row.get("source") or "").strip(),
                url=(row.get("url") or "").strip(),
                type=(row.get("type") or "").strip(),
            )
        )
    return items


def _raw_score_mean(value: str, path: Path, query_index: int, faq_index: int) -> float:
    """Parse a serialized score list and return its arithmetic mean."""
    try:
        scores = ast.literal_eval(value)
        if not isinstance(scores, (list, tuple)) or not scores:
            raise ValueError("expected a non-empty list of scores")
        numeric_scores = [float(score) for score in scores]
    except (SyntaxError, TypeError, ValueError) as exc:
        raise FAQDataError(
            f"Invalid Raw_score for Query_index={query_index}, "
            f"FAQ_index={faq_index} in {path}: {value!r}"
        ) from exc
    return sum(numeric_scores) / len(numeric_scores)


def load_eval_queries(path: Path, items: Iterable[FAQItem]) -> list[EvalQuery]:
    """Group annotations by query and derive positives from mean raw scores."""
    path = Path(path)
    rows = _read_csv(
        path, {"Query_index", "Query", "FAQ_index", "Raw_score", "Average"}
    )
    item_indices = {item.index for item in items}
    grouped: dict[int, tuple[str, dict[int, float], set[int]]] = {}

    for row in rows:
        query_index = _required_int(row.get("Query_index", ""), "Query_index", path)
        query_text = (row.get("Query") or "").strip()
        query = grouped.setdefault(query_index, (query_text, {}, set()))

        faq_index = _required_int(row.get("FAQ_index", ""), "FAQ_index", path)
        if faq_index not in item_indices:
            continue

        try:
            average = float(row.get("Average", ""))
        except (TypeError, ValueError) as exc:
            raise FAQDataError(
                f"Invalid Average for Query_index={query_index}, "
                f"FAQ_index={faq_index} in {path}: {row.get('Average')!r}"
            ) from exc

        raw_mean = _raw_score_mean(
            row.get("Raw_score", ""), path, query_index, faq_index
        )
        _, scores, positives = query
        scores[faq_index] = average
        if raw_mean > 3:
            positives.add(faq_index)
        else:
            positives.discard(faq_index)

    return [
        EvalQuery(
            query_index=query_index,
            text=text,
            scores=dict(scores),
            positives=frozenset(positives),
        )
        for query_index, (text, scores, positives) in grouped.items()
    ]


def load_oos_questions(
    path: Path = config.RAW_DIR / "webfaq_oos_sample.jsonl",
) -> list[OOSQuestion]:
    """Load the sampled out-of-scope questions from a JSON Lines file."""
    path = Path(path)
    if not path.is_file():
        raise FAQDataError(f"Data file does not exist: {path}")

    questions = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise FAQDataError(
                        f"Invalid JSON on line {line_number} of {path}: {exc}"
                    ) from exc
                required = {"webfaq_id", "question", "origin", "url", "pool"}
                if not isinstance(row, dict):
                    raise FAQDataError(f"Expected a JSON object on line {line_number} of {path}")
                missing = sorted(required - row.keys())
                if missing:
                    raise FAQDataError(
                        f"Missing fields on line {line_number} of {path}: {', '.join(missing)}"
                    )
                questions.append(
                    OOSQuestion(
                        webfaq_id=str(row["webfaq_id"]).strip(),
                        question=str(row["question"]).strip(),
                        origin=str(row["origin"]).strip(),
                        url=str(row["url"]).strip(),
                        pool=str(row["pool"]).strip(),
                    )
                )
    except OSError as exc:
        raise FAQDataError(f"Cannot read data file {path}: {exc}") from exc
    return questions
