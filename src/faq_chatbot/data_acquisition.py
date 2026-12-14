"""Download the raw datasets and record their provenance.

Run from the project root:
    python -m faq_chatbot.data_acquisition

What it does
  1. COUGH (COVID-19 FAQs + real user queries): downloads the CSV files from a
     PINNED git commit of the authors' repository.
  2. WebFAQ (real questions from web FAQ pages): takes a filtered sample of
     out-of-scope questions from a PINNED Hugging Face revision, using small
     seeded HTTP range requests (robust on unstable connections).
  3. Writes data/raw/MANIFEST.json: source URL, commit/revision, licence,
     citation, size and SHA-256 of every file. Re-running never overwrites a
     file silently: it verifies the checksum first.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Iterable
from urllib.error import URLError
from urllib.request import Request, urlopen

from faq_chatbot import config
from faq_chatbot.oos_filters import (
    host_of, is_clean_question, is_health_related, is_institutional_host, normalize_question,
)
from faq_chatbot.provenance import (
    USER_AGENT, DataIntegrityError, download_file, file_record, looks_like_lfs_pointer,
    read_manifest, utc_now_iso, verify_files, write_manifest,
)
from faq_chatbot.webfaq_sampler import RangedJsonlSampler

# ---------------------------------------------------------------- COUGH
COUGH_REPO = "sunlab-osu/covid-faq"
COUGH_API_HEAD = f"https://api.github.com/repos/{COUGH_REPO}/commits/main"
DEFAULT_RAW_BASE = "https://raw.githubusercontent.com"
COUGH_FILES = (
    "data/FAQ_Bank_eval.csv",           # 7,117 English non-forum FAQ items (evaluation bank)
    "data/FAQ_Bank.csv",                # full bank, 15,919 items, 19 languages
    "data/User_Query_Bank.csv",         # 1,201 human-paraphrased user queries
    "data/Annotated_Relevance_Set.csv", # 39,760 annotated (query, FAQ item) pairs
    "List_of_websites.txt",             # the 55 source websites (attribution)
    "LICENCE.md",
)
COUGH_META = {
    "name": "COUGH: A Challenge Dataset and Models for COVID-19 FAQ Retrieval",
    "repository": f"https://github.com/{COUGH_REPO}",
    "license": "CC BY-NC-SA 4.0 - research and education only; attribution to the source websites",
    "citation": "Zhang, Sun, Yue, Lin, Sun. EMNLP 2021. arXiv:2010.12800",
}

# ---------------------------------------------------------------- WebFAQ
WEBFAQ_REPO = "PaDaS-Lab/webfaq"
WEBFAQ_CONFIG = "eng"
WEBFAQ_FILE = "data/eng.jsonl"
# Revision seen in the first real download attempt (see MANIFEST.json for the final record).
WEBFAQ_DEFAULT_REVISION = "692dd5d911a9f0172215e82e5fa1fb1fc2cc9c6e"
WEBFAQ_SAMPLE_NAME = "webfaq_oos_sample.jsonl"
WEBFAQ_META = {
    "name": "WebFAQ Q&A Dataset (English subset)",
    "repository": f"https://huggingface.co/datasets/{WEBFAQ_REPO}",
    "license": "CC BY 4.0 for the collection; the original texts belong to the source websites",
    "citation": "Dinzinger, Caspari, Ghosh Dastidar, Mitrovic, Granitzer. WebFAQ. arXiv:2502.20936 (2025)",
}


def webfaq_url(revision: str) -> str:
    return f"https://huggingface.co/datasets/{WEBFAQ_REPO}/resolve/{revision}/{WEBFAQ_FILE}"


# ================================================================ COUGH
def resolve_cough_commit() -> str:
    """SHA of the current head of the authors' 'main' branch (asks the GitHub API)."""
    request = Request(
        COUGH_API_HEAD,
        headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
    )
    with urlopen(request, timeout=30) as response:
        sha = json.load(response)["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise DataIntegrityError(f"Unexpected commit id from GitHub: {sha!r}")
    return sha


def download_cough(commit: str, raw_base: str, raw_dir: Path, previous: dict,
                   force: bool = False) -> dict:
    """Download the COUGH files of ONE commit and return their manifest block."""
    if previous.get("commit") and previous["commit"] != commit and not force:
        raise DataIntegrityError(
            f"Files on disk come from commit {previous['commit'][:12]}, you asked for "
            f"{commit[:12]}. Use --force to replace them."
        )
    target_dir = Path(raw_dir) / "cough"
    known = {record["file"]: record for record in previous.get("files", [])}
    records = []
    for relative_path in COUGH_FILES:
        name = Path(relative_path).name
        url = f"{raw_base}/{COUGH_REPO}/{commit}/{relative_path}"
        destination = target_dir / name
        if destination.exists() and not force:
            if name not in known:
                raise DataIntegrityError(f"{name} exists but is not in the manifest (use --force).")
            problems = verify_files(target_dir, [known[name]])
            if problems:
                raise DataIntegrityError("; ".join(problems))
            records.append(known[name])
            print(f"[kept]  {name}  (checksum verified)")
            continue
        download_file(url, destination)
        if looks_like_lfs_pointer(destination):
            destination.unlink()
            raise DataIntegrityError(f"{name} is a Git LFS pointer, not the real file.")
        records.append(file_record(destination, url))
        print(f"[saved] {name}  ({destination.stat().st_size:,} bytes)")
    return {**COUGH_META, "commit": commit, "files": records}


# ================================================================ WebFAQ
def select_oos_questions(records: Iterable[dict], *, n_institutional: int, n_general: int,
                         max_scan: int, max_per_origin: int) -> tuple[dict, dict]:
    """Pick real out-of-scope questions from a stream of WebFAQ records.

    Two pools: 'institutional' (government / public-service sites: the hardest
    negatives, close to COUGH's world) and 'general' (everything else).
    """
    targets = {"institutional": n_institutional, "general": n_general}
    pools: dict[str, list[dict]] = {"institutional": [], "general": []}
    rejected: Counter = Counter()
    seen: set[str] = set()
    per_origin: Counter = Counter()
    scanned = 0

    for record in records:
        if scanned >= max_scan:
            break
        scanned += 1
        question = (record.get("question") or "").strip()
        if not is_clean_question(question):
            rejected["not_a_clean_english_question"] += 1
            continue
        if is_health_related(question):
            rejected["health_or_covid_related"] += 1
            continue
        key = normalize_question(question)
        if key in seen:
            rejected["duplicate_question"] += 1
            continue
        host = host_of(record.get("origin") or record.get("url") or "")
        if per_origin[host] >= max_per_origin:
            rejected["origin_cap_reached"] += 1
            continue
        pool = "institutional" if is_institutional_host(host) else "general"
        if len(pools[pool]) >= targets[pool]:
            rejected[f"{pool}_pool_full"] += 1
            continue
        seen.add(key)
        per_origin[host] += 1
        pools[pool].append({
            "webfaq_id": record.get("id"), "origin": record.get("origin"),
            "url": record.get("url"), "question": question, "pool": pool,
        })
        if all(len(pools[name]) >= targets[name] for name in pools):
            break

    stats = {
        "scanned": scanned,
        "targets": targets,
        "accepted": {name: len(rows) for name, rows in pools.items()},
        "rejected": dict(rejected),
        "max_per_origin": max_per_origin,
        "distinct_origins": len(per_origin),
    }
    return pools, stats


def sample_webfaq(raw_dir: Path, previous: dict, *, n_institutional: int, n_general: int,
                  max_scan: int, max_per_origin: int, seed: int,
                  revision: str | None = None, chunk_mb: float = 2.0, n_chunks: int = 100,
                  timeout: float = 30, url: str | None = None, force: bool = False) -> dict:
    """Sample a pinned revision of WebFAQ and save the selected questions as JSONL."""
    destination = Path(raw_dir) / WEBFAQ_SAMPLE_NAME
    if destination.exists() and not force:
        problems = verify_files(Path(raw_dir), previous.get("files", []))
        if problems or not previous:
            raise DataIntegrityError("; ".join(problems) or "sample exists but is not in the manifest (use --force)")
        print(f"[kept]  {destination.name}  (checksum verified)")
        return previous

    revision = revision or previous.get("hf_revision") or WEBFAQ_DEFAULT_REVISION
    url = url or webfaq_url(revision)
    print(f"[webfaq] sampling revision {revision[:12]} with up to {n_chunks} range requests "
          f"of {chunk_mb} MB (stops as soon as the targets are reached)...")
    sampler = RangedJsonlSampler(url, chunk_bytes=int(chunk_mb * 1024 * 1024),
                                 n_chunks=n_chunks, seed=seed, timeout=timeout)
    pools, stats = select_oos_questions(
        sampler, n_institutional=n_institutional, n_general=n_general,
        max_scan=max_scan, max_per_origin=max_per_origin,
    )
    if sum(stats["accepted"].values()) == 0:
        first_keys = sorted(sampler.first_record) if sampler.first_record else None
        raise DataIntegrityError(
            f"No usable question among {stats['scanned']} records "
            f"(download stats: {sampler.stats}). Field names of the first record: {first_keys}."
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        for row in pools["institutional"] + pools["general"]:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    for name, wanted in stats["targets"].items():
        if stats["accepted"][name] < wanted:
            print(f"[warn]  pool '{name}': {stats['accepted'][name]}/{wanted} found; raise --n-chunks to get more")
    print(f"[saved] {destination.name}  {stats['accepted']}  "
          f"(scanned {stats['scanned']:,} records, downloaded {sampler.stats['bytes_downloaded']:,} bytes)")
    return {
        **WEBFAQ_META, "config": WEBFAQ_CONFIG, "hf_revision": revision, "file_url": url,
        "method": "seeded, evenly spread HTTP range requests on the JSONL file", "seed": seed,
        "sampling": {"selection": stats, "download": sampler.stats},
        "files": [file_record(destination, url)],
    }


# ================================================================ CLI
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Download the raw data and record its provenance.")
    parser.add_argument("--raw-dir", type=Path, default=config.RAW_DIR)
    parser.add_argument("--commit", help="COUGH commit SHA (default: the one in the manifest, else current head)")
    parser.add_argument("--raw-base", default=DEFAULT_RAW_BASE, help="base URL of the raw file host")
    parser.add_argument("--hf-revision", help="WebFAQ Hugging Face revision (default: manifest, else the pinned one)")
    parser.add_argument("--webfaq-url", help="override the WebFAQ file URL (mirrors, tests)")
    parser.add_argument("--skip-cough", action="store_true")
    parser.add_argument("--skip-webfaq", action="store_true")
    parser.add_argument("--force", action="store_true", help="re-download even if files exist")
    parser.add_argument("--oos-institutional", type=int, default=1000)
    parser.add_argument("--oos-general", type=int, default=1000)
    parser.add_argument("--max-scan", type=int, default=400_000)
    parser.add_argument("--max-per-origin", type=int, default=5)
    parser.add_argument("--chunk-mb", type=float, default=2.0, help="size of each range request")
    parser.add_argument("--n-chunks", type=int, default=100, help="maximum number of range requests")
    parser.add_argument("--timeout", type=float, default=30, help="seconds without data before a request is retried")
    parser.add_argument("--seed", type=int, default=42)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    raw_dir = Path(args.raw_dir)
    manifest_path = raw_dir / "MANIFEST.json"
    manifest = read_manifest(manifest_path)
    sources = manifest.setdefault("sources", {})
    try:
        if not args.skip_cough:
            previous = sources.get("cough", {})
            commit = args.commit or previous.get("commit") or resolve_cough_commit()
            sources["cough"] = download_cough(commit, args.raw_base, raw_dir, previous, args.force)
            write_manifest(manifest_path, {**manifest, "updated_utc": utc_now_iso()})
        if not args.skip_webfaq:
            sources["webfaq"] = sample_webfaq(
                raw_dir, sources.get("webfaq", {}),
                n_institutional=args.oos_institutional, n_general=args.oos_general,
                max_scan=args.max_scan, max_per_origin=args.max_per_origin, seed=args.seed,
                revision=args.hf_revision, chunk_mb=args.chunk_mb, n_chunks=args.n_chunks,
                timeout=args.timeout, url=args.webfaq_url, force=args.force,
            )
    except (DataIntegrityError, URLError, OSError) as exc:
        print(f"\nERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    manifest.update({"updated_utc": utc_now_iso(), "python": sys.version.split()[0]})
    write_manifest(manifest_path, manifest)
    print(f"\nManifest written: {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())