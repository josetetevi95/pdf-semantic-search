"""Measure retrieval relevance using labeled queries and a running search API."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from urllib import error, request
from urllib.parse import urlsplit

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_TOP_K = 5
REQUEST_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class _ReferenceCase:
    query: str
    document_name: str
    page_number: int | None


def _read_reference_cases(path: Path) -> list[_ReferenceCase]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Expected a non-empty JSON array of reference cases.")

    cases = []
    for position, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Case {position}: expected a JSON object.")
        query = item.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"Case {position}: query must be a non-blank string.")
        document_name = item.get("document_name")
        if not isinstance(document_name, str) or not document_name.strip():
            raise ValueError(
                f"Case {position}: document_name must be a non-blank string."
            )
        page_number = item.get("page_number")
        if "page_number" in item and (type(page_number) is not int or page_number < 1):
            raise ValueError(
                f"Case {position}: page_number must be a positive integer."
            )
        cases.append(_ReferenceCase(query.strip(), document_name, page_number))
    return cases


def _search_rank(search_url: str, case: _ReferenceCase, top_k: int) -> int | None:
    search_request = request.Request(
        search_url,
        data=json.dumps({"query": case.query, "top_k": top_k}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with request.urlopen(search_request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        payload = json.load(response)

    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        raise ValueError("Expected a search response with a results array.")

    for rank, result in enumerate(results[:top_k], start=1):
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("document_name"), str)
            or type(result.get("page_number")) is not int
            or result["page_number"] < 1
        ):
            raise ValueError(
                f"Result {rank} has an invalid document_name or page_number."
            )
        if result["document_name"] == case.document_name and (
            case.page_number is None or result["page_number"] == case.page_number
        ):
            return rank
    return None


def main() -> int:
    """Evaluate search relevance and return the process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "references", type=Path, help="Path to the JSON reference cases."
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="API base URL (default: %(default)s).",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=DEFAULT_TOP_K,
        help="Cutoff (default: %(default)s).",
    )
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("--top-k must be a positive integer.")
    try:
        base_url = urlsplit(args.base_url)
    except ValueError as exc:
        parser.error(f"Invalid --base-url: {exc}")
    if (
        base_url.scheme not in {"http", "https"}
        or not base_url.hostname
        or base_url.query
        or base_url.fragment
    ):
        parser.error("--base-url must be an HTTP(S) URL without a query or fragment.")

    try:
        cases = _read_reference_cases(args.references)
    except (OSError, ValueError) as exc:
        parser.error(f"Cannot read reference cases from {args.references}: {exc}")

    search_url = f"{base_url.geturl().rstrip('/')}/search"
    ranks = []
    for position, case in enumerate(cases, start=1):
        try:
            rank = _search_rank(search_url, case, args.top_k)
        except error.HTTPError as exc:
            exc.close()
            hint = {
                422: "Choose --top-k at or below the API's configured maximum.",
                503: "Check /health and the API logs for index or model errors.",
            }.get(exc.code, "Check the API base URL and server logs.")
            print(
                f"Case {position}: {search_url} returned HTTP {exc.code}. {hint}",
                file=sys.stderr,
            )
            return 1
        except (OSError, HTTPException, ValueError) as exc:
            print(
                f"Case {position}: cannot search {search_url}: {exc}", file=sys.stderr
            )
            return 1

        ranks.append(rank)
        outcome = f"Rank {rank}" if rank is not None else "Miss"
        expected = case.document_name
        if case.page_number is not None:
            expected += f" (page {case.page_number})"
        print(f"{position}. {outcome} | {case.query!r} | {expected}")

    hits = sum(rank is not None for rank in ranks)
    reciprocal_rank_sum = sum(1 / rank for rank in ranks if rank is not None)
    print(f"Hit@{args.top_k}: {hits}/{len(cases)} ({hits / len(cases):.1%})")
    print(f"MRR@{args.top_k}: {reciprocal_rank_sum / len(cases):.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
