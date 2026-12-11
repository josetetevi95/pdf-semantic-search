"""Explain how the index ranks the passages for one query.

Run from the repository root:

    uv run python .agents/skills/evaluate-search/scripts/explain_query.py \
        "Quand a lieu le conseil municipal ?"
    uv run python .agents/skills/evaluate-search/scripts/explain_query.py \
        "Quand a lieu le conseil municipal ?" \
        --document Ordre_du_jour_18-06-2026.pdf --page 1 --top-k 5

It loads the index and the embedding model directly (no API needed), ranks
every passage, prints the top results and, with `--document`, where the expected
document or page lands and a verdict on the likely cause of a miss.
Exit codes: 0 explanation printed, 2 invalid input or unusable index.
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
import unicodedata
from pathlib import Path

from app.core.config import get_settings
from app.core.domain.exceptions import PdfSemanticSearchError
from app.core.domain.models import SearchResult

# e5 similarities sit in a narrow band (mostly 0.75 to 0.90), so two passages
# closer than this are separated by noise in the phrasing, not by meaning.
NEAR_MISS_SCORE_GAP = 0.02
# For the same reason a small score gap can hide many passages: a miss is only
# "near" when the target is also within twice the cutoff rank.
NEAR_MISS_RANK_FACTOR = 2
# Target passages listed with their rank, to show how the answer is split.
TARGET_PASSAGES_SHOWN = 6
# Characters of passage text shown per result.
PREVIEW_CHARS = 160
# Query words shorter than this are mostly function words ("le", "des", "pour").
MIN_CONTENT_WORD_LENGTH = 4
WORD = re.compile(r"[^\W\d_]+|\d+")


def main(argv: list[str] | None = None) -> int:
    """Print the ranking explanation for one query."""
    args = _parse_args(argv)
    if not args.query.strip():
        print("The query must not be blank.", file=sys.stderr)
        return 2
    if args.top_k < 1 or (args.page is not None and args.page < 1):
        print("--top-k and --page must be positive.", file=sys.stderr)
        return 2
    if args.page is not None and args.document is None:
        print("--page needs --document.", file=sys.stderr)
        return 2

    try:
        ranking, names = _rank_all_passages(args.query, args.storage_dir)
    except (OSError, PdfSemanticSearchError) as error:
        print(f"Cannot search the index: {error}", file=sys.stderr)
        return 2

    print(f"Query: {args.query!r} ({len(ranking)} passages ranked)\n")
    print(_format_results(ranking[: args.top_k]))
    if args.document is not None:
        print()
        print(_explain_target(args, ranking, names))
    return 0


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("query")
    parser.add_argument("--document", help="expected document_name, exact")
    parser.add_argument("--page", type=int, help="expected 1-based page")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--storage-dir", type=Path, default=get_settings().storage_dir)
    return parser.parse_args(argv)


def _rank_all_passages(
    query: str, storage_dir: Path
) -> tuple[list[SearchResult], set[str]]:
    """Rank every passage of the index for `query`, best first.

    Goes through `SearchService` so a model that does not match the index is
    refused exactly as the API would refuse it.
    """
    # Imported here: loading PyTorch and FAISS takes seconds, so `--help` and
    # argument errors stay instant.
    from app.core.index.vector_store import VectorStore
    from app.core.retrieval.embeddings import create_embedding_model
    from app.core.retrieval.search import SearchService

    store = VectorStore.load(storage_dir)
    service = SearchService(create_embedding_model(get_settings()), store)
    ranking = service.search(query, len(store))
    return ranking, set(store.count_documents())


def _format_results(results: list[SearchResult]) -> str:
    """Markdown table of the top results."""
    lines = [
        "| Rank | Score | Document | Page | Passage | Text |",
        "|---|---|---|---|---|---|",
    ]
    for rank, result in enumerate(results, start=1):
        chunk = result.chunk
        preview = " ".join(chunk.text.split())[:PREVIEW_CHARS].replace("|", "\\|")
        lines.append(
            f"| {rank} | {result.score:.3f} | `{chunk.document_name}` | "
            f"{chunk.page_number} | {chunk.chunk_index + 1} | {preview}… |"
        )
    return "\n".join(lines)


def _explain_target(
    args: argparse.Namespace, ranking: list[SearchResult], names: set[str]
) -> str:
    """Where the expected document or page ranks, and the likely cause."""
    target = args.document if args.page is None else f"{args.document} p.{args.page}"
    if args.document not in names:
        close = difflib.get_close_matches(args.document, sorted(names), n=3)
        hint = f" Close names: {', '.join(close)}." if close else ""
        return (
            f"Verdict: NOT_INDEXED - `{args.document}` is not in the index.{hint}\n"
            "Check the exact document_name, then the ingestion report: the file may "
            "be skipped, unreadable or missing from the PDF folder."
        )

    def matches(result: SearchResult) -> bool:
        chunk = result.chunk
        return chunk.document_name == args.document and (
            args.page is None or chunk.page_number == args.page
        )

    hits = [(rank, result) for rank, result in enumerate(ranking, 1) if matches(result)]
    if not hits:
        return (
            f"Verdict: PAGE_WITHOUT_PASSAGE - page {args.page} of `{args.document}` "
            "has no passage in the index.\nThe text of this page was lost at "
            "extraction or cleaning: inspect it with the analyze-corpus skill."
        )

    best_rank, best = hits[0]
    cutoff_score = ranking[min(args.top_k, len(ranking)) - 1].score
    overlap = _shared_words(args.query, [result.chunk.text for _, result in hits])
    lines = [
        f"Target: `{target}` - {len(hits)} passage(s); best rank {best_rank}, "
        f"score {best.score:.3f} (top-1 {ranking[0].score:.3f}, "
        f"rank {args.top_k} {cutoff_score:.3f}).",
        f"Query words found in the target passages: {overlap or 'none'}.",
        "",
        "Best target passage:",
        f"> {' '.join(best.chunk.text.split())[: PREVIEW_CHARS * 2]}…",
        "",
        "Target passages by rank (the answer may sit in one that ranks lower):",
    ]
    lines += [
        f"- rank {rank}, score {result.score:.3f}, passage "
        f"{result.chunk.chunk_index + 1} p.{result.chunk.page_number}: "
        f"{' '.join(result.chunk.text.split())[:PREVIEW_CHARS]}…"
        for rank, result in hits[:TARGET_PASSAGES_SHOWN]
    ]
    lines.append("")
    gap = cutoff_score - best.score
    if best_rank <= args.top_k:
        lines.append(
            f"Verdict: HIT (rank {best_rank}) - the target is within the top "
            f"{args.top_k}. Check above that the passage found holds the answer."
        )
    elif gap <= NEAR_MISS_SCORE_GAP and best_rank <= NEAR_MISS_RANK_FACTOR * args.top_k:
        lines.append(
            f"Verdict: NEAR_MISS (rank {best_rank}) - the target is {gap:.3f} "
            f"below rank {args.top_k}. Phrasing or a passage boundary decides it: "
            "compare the wording of the query with the passages above."
        )
    else:
        lines.append(
            f"Verdict: FAR_MISS (rank {best_rank}) - the target is {gap:.3f} below "
            f"rank {args.top_k}. The passage does not express the query's meaning "
            "for this model: check the passage text (extraction, cleaning, cut) and "
            "whether the question uses words the document never uses."
        )
    return "\n".join(lines)


def _shared_words(query: str, texts: list[str]) -> str:
    """Content words of the query that occur in the texts, accents ignored."""
    target_words = {word for text in texts for word in _words(text)}
    shared = [
        word
        for word in dict.fromkeys(_words(query))
        if len(word) >= MIN_CONTENT_WORD_LENGTH and word in target_words
    ]
    return ", ".join(shared)


def _words(text: str) -> list[str]:
    """Lowercase words without accents."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return WORD.findall(plain)


if __name__ == "__main__":
    raise SystemExit(main())
