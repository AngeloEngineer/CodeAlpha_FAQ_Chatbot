"""Inspection et profilage des donnees."""
"""Profile the raw data files WITHOUT assuming what their columns are.

Run from the project root:
    python -m faq_chatbot.profiling

Why: we never write a data loader before we have looked at the real data.
The report (printed and saved to reports/data_profile.txt) lists columns,
types, missing values, duplicates, text lengths, categorical values and
sample rows. It also re-checks every file against data/raw/MANIFEST.json.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from faq_chatbot import config
from faq_chatbot.provenance import read_manifest, verify_files

MAX_CELL_CHARS = 110      # long answers are truncated in the report
LOW_CARDINALITY = 30      # columns with at most this many distinct values are summarised


def read_table(path: Path) -> tuple[pd.DataFrame, str]:
    """Read a CSV or JSONL file; returns the table and the encoding that worked."""
    path = Path(path)
    if path.suffix == ".jsonl":
        return pd.read_json(path, lines=True), "utf-8"
    last_error: Exception | None = None
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, encoding=encoding), encoding
        except UnicodeDecodeError as exc:
            last_error = exc
    raise ValueError(f"cannot decode {path.name}: {last_error}")


def _short(value: object) -> str:
    text = str(value).replace("\n", " ").strip()
    return text if len(text) <= MAX_CELL_CHARS else text[:MAX_CELL_CHARS] + "..."


def _is_text(series: pd.Series) -> bool:
    return series.dtype == object or pd.api.types.is_string_dtype(series)


def describe_frame(name: str, frame: pd.DataFrame, encoding: str = "utf-8") -> list[str]:
    """Return the report lines describing one table."""
    lines = ["", "=" * 78, f"FILE: {name}  (encoding: {encoding})", "=" * 78,
             f"rows: {len(frame):,} | columns: {len(frame.columns)}",
             f"fully duplicated rows: {int(frame.astype(str).duplicated().sum()):,}",
             "", "COLUMNS  (name | dtype | missing | distinct values)"]
    for column in frame.columns:
        series = frame[column]
        lines.append(f"  - {column!r} | {series.dtype} | {int(series.isna().sum()):,} "
                     f"({series.isna().mean():.1%}) | {series.astype(str).nunique():,}")

    text_lines = []
    for column in frame.columns:
        series = frame[column]
        if _is_text(series) and series.notna().any():
            lengths = series.dropna().astype(str).str.len()
            text_lines.append(
                f"  - {column!r}: chars min={lengths.min()} median={lengths.median():.0f} "
                f"p95={lengths.quantile(0.95):.0f} max={lengths.max()} | "
                f"repeated values={int(series.duplicated().sum()):,}")
    if text_lines:
        lines += ["", "TEXT COLUMNS (length in characters)"] + text_lines

    for column in frame.columns:
        series = frame[column]
        distinct = series.astype(str).nunique()
        if 0 < distinct <= LOW_CARDINALITY:
            lines += ["", f"VALUES of {column!r} ({distinct} distinct)"]
            lines += [f"  {_short(value)}: {count:,}"
                      for value, count in series.value_counts(dropna=False).head(15).items()]

    if "origin" in frame.columns:
        lines += ["", "TOP 10 ORIGINS"]
        lines += [f"  {_short(value)}: {count:,}"
                  for value, count in frame["origin"].value_counts().head(10).items()]

    lines += ["", "FIRST 3 ROWS"]
    for position, row in frame.head(3).iterrows():
        lines.append(f"  row {position}: " + " | ".join(f"{col}={_short(val)}" for col, val in row.items()))
    return lines


def profile_directory(raw_dir: Path) -> list[str]:
    """Profile every data file under raw_dir and check the manifest."""
    raw_dir = Path(raw_dir)
    lines = [f"Python {sys.version.split()[0]} | pandas {pd.__version__}", f"Data folder: {raw_dir}"]

    manifest = read_manifest(raw_dir / "MANIFEST.json")
    if not manifest:
        lines.append("INTEGRITY: no manifest found (run: python -m faq_chatbot.data_acquisition)")
    for source_name, source in manifest.get("sources", {}).items():
        folder = raw_dir / "cough" if source_name == "cough" else raw_dir
        problems = verify_files(folder, source.get("files", []))
        lines.append(f"INTEGRITY [{source_name}]: " + ("OK, all checksums match" if not problems else "; ".join(problems)))

    for path in sorted(list(raw_dir.rglob("*.csv")) + list(raw_dir.rglob("*.jsonl"))):
        try:
            frame, encoding = read_table(path)
            lines += describe_frame(path.name, frame, encoding)
        except Exception as exc:  # one broken file must not hide the others
            lines += ["", "=" * 78, f"FILE: {path.name}", f"[ERROR] {type(exc).__name__}: {exc}"]

    for path in sorted(raw_dir.rglob("*.txt")):
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
        lines += ["", "=" * 78, f"FILE: {path.name}  ({len(content)} lines)", "=" * 78]
        lines += [f"  {_short(line)}" for line in content[:5]]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Profile the raw data files.")
    parser.add_argument("--raw-dir", type=Path, default=config.RAW_DIR)
    parser.add_argument("--output", type=Path, default=config.REPORTS_DIR / "data_profile.txt")
    args = parser.parse_args(argv)
    report = "\n".join(profile_directory(args.raw_dir))
    print(report)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report + "\n", encoding="utf-8")
    print(f"\nReport saved: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
