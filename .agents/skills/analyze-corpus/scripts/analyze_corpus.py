"""Analyze the PDF corpus and the built index, to guide ingestion choices.

Run from the repository root:

    uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py
    uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py \
        --storage-dir storage/candidate --json storage/candidate/analysis.json
    uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py \
        --compare storage/analysis-before.json storage/candidate/analysis.json
    uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py \
        --document Ordre_du_jour_18-06-2026.pdf

Read-only: it never changes the PDFs or the index. It reads the PDFs with the
project's own reader and cleaner, so it sees exactly what ingestion sees, and
checks that the indexed passages still match the current text of each PDF.
`--tokens` also loads the embedding model to count tokens per passage (slower).
`--document` prints one document's cleaned pages and its indexed passages.
Exit codes: 0 report printed, 2 invalid arguments or unreadable input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from typing import Any

from app.core.config import get_settings
from app.core.documents.catalog import get_document_name, list_pdf_files
from app.core.domain.exceptions import PdfSemanticSearchError
from app.ingestion.preprocessing.pdf_reader import read_pdf_pages
from app.ingestion.preprocessing.text_cleaning import (
    clean_text,
    remove_repeated_lines,
)

# A page with fewer letters than a short paragraph is usually a cover, a slide
# title or a scan with a stray caption: it yields no useful passage.
SPARSE_PAGE_LETTERS = 200
# A page that holds images and less text than this may carry its content (a
# table, a chart, a scanned annex) in the images, which ingestion cannot read.
IMAGE_PAGE_LETTERS = 1000
# A passage shorter than one sentence or two rarely answers a question on its own.
SHORT_PASSAGE_CHARS = 100
# Below this many function words, a language guess is noise.
MIN_WORDS_FOR_LANGUAGE = 20
# A passage within 5 % of the token budget was cut by the budget, not by the text.
FULL_PASSAGE_RATIO = 0.95
# Lines shown as examples of removed headers and footers, and shortest passages shown.
EXAMPLE_LINE_COUNT = 3
SHORTEST_PASSAGE_COUNT = 3
PREVIEW_CHARS = 80

# Frequent function words: enough to tell French from English, nothing more.
FRENCH_WORDS = frozenset(
    "le la les des du de et est une dans pour que qui sur au aux par avec pas"
    " ce".split()
)
ENGLISH_WORDS = frozenset(
    "the and of to is in for that with on are this by be as".split()
)
WORD = re.compile(r"[^\W\d_]+")


def main(argv: list[str] | None = None) -> int:
    """Print the analysis report, a comparison, or one document's detail."""
    args = parse_args(argv)
    if args.compare:
        try:
            before, after = (_load_report(path) for path in args.compare)
        except (OSError, ValueError) as error:
            print(f"Cannot read a report to compare: {error}", file=sys.stderr)
            return 2
        print(format_comparison(before, after))
        return 0

    try:
        if args.document:
            print(format_document(args.document, args.pdf_dir, args.storage_dir))
            return 0
        report = build_report(args.pdf_dir, args.storage_dir, args.tokens)
    except (OSError, ValueError, PdfSemanticSearchError) as error:
        print(f"Analysis failed: {error}", file=sys.stderr)
        return 2

    print(format_report(report))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        print(f"\nJSON report written to {args.json}")
    return 0


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line; the directories default to the project settings."""
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pdf-dir", type=Path, default=settings.pdfs_dir)
    parser.add_argument("--storage-dir", type=Path, default=settings.storage_dir)
    parser.add_argument(
        "--tokens", action="store_true", help="count model tokens per passage"
    )
    parser.add_argument("--json", type=Path, help="also save the report as JSON")
    parser.add_argument(
        "--document",
        metavar="NAME",
        help="print one document's cleaned pages and indexed passages",
    )
    parser.add_argument(
        "--compare",
        nargs=2,
        type=Path,
        metavar=("BEFORE", "AFTER"),
        help="compare two JSON reports instead of analyzing",
    )
    return parser.parse_args(argv)


def build_report(pdf_dir: Path, storage_dir: Path, count_tokens: bool) -> dict:
    """Analyze the PDFs and, when present, the index built from them."""
    index, passages = _analyze_index(storage_dir, count_tokens)
    by_document = _group_by_document(passages) if index["present"] else None
    documents = [
        _analyze_pdf(path, pdf_dir, by_document) for path in list_pdf_files(pdf_dir)
    ]
    corpus = _summarize_corpus(documents, index)
    return {
        "pdf_dir": str(pdf_dir),
        "storage_dir": str(storage_dir),
        "corpus": corpus,
        "index": index,
        "documents": documents,
        "metrics": _flat_metrics(corpus, index),
    }


def _read_document(path: Path, name: str) -> dict[str, Any]:
    """Read one PDF and clean its pages exactly as the ingestion pipeline does."""
    pages = read_pdf_pages(path, name)
    raw_texts = [page.text for page in pages]
    kept_texts = remove_repeated_lines(raw_texts)
    cleaned = [clean_text(text) for text in kept_texts]
    return {
        "raw": raw_texts,
        "kept": kept_texts,
        "cleaned": cleaned,
        "letters": [sum(char.isalpha() for char in text) for text in cleaned],
        "images": _count_images(path, len(pages)),
    }


def _analyze_pdf(
    path: Path, pdf_dir: Path, by_document: dict[str, list[dict]] | None
) -> dict[str, Any]:
    """Describe one PDF as ingestion would read it."""
    name = get_document_name(path, pdf_dir)
    try:
        read = _read_document(path, name)
    except PdfSemanticSearchError as error:
        return {"name": name, "readable": False, "error": str(error), "pages": 0}

    removed_lines = Counter(
        line
        for raw, kept in zip(read["raw"], read["kept"], strict=True)
        for line in _removed_lines(raw, kept)
    )
    letters, images = read["letters"], read["images"]
    words = [word.casefold() for text in read["cleaned"] for word in WORD.findall(text)]
    return {
        "name": name,
        "readable": True,
        "pages": len(letters),
        "pages_without_text": sum(count == 0 for count in letters),
        "sparse_pages": sum(0 < count < SPARSE_PAGE_LETTERS for count in letters),
        "pages_to_inspect": [
            {"page": number, "letters": count, "images": image_count}
            for number, (count, image_count) in enumerate(
                zip(letters, images, strict=True), 1
            )
            if count < SPARSE_PAGE_LETTERS
            or (image_count and count < IMAGE_PAGE_LETTERS)
        ],
        "image_pages": sum(
            bool(image_count) and count < IMAGE_PAGE_LETTERS
            for count, image_count in zip(letters, images, strict=True)
        ),
        "chars_per_page": [len(text) for text in read["cleaned"]],
        "pages_with_removed_lines": sum(
            raw.strip() != kept.strip()
            for raw, kept in zip(read["raw"], read["kept"], strict=True)
        ),
        "removed_line_examples": [
            line for line, _ in removed_lines.most_common(EXAMPLE_LINE_COUNT)
        ],
        "french_share": _french_share(words),
        # Same digest = same text after cleaning, whatever the file name.
        "text_digest": hashlib.sha1(
            "\n".join(read["cleaned"]).encode("utf-8")
        ).hexdigest()[:12],
        "passages": None if by_document is None else len(by_document.get(name, [])),
        "matches_index": _matches_index(read, by_document, name),
        "modified_at": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(),
    }


def _count_images(path: Path, page_count: int) -> list[int]:
    """Number of image objects drawn directly on each page (0 when unknown)."""
    from pypdf import PdfReader

    try:
        counts = []
        for page in PdfReader(path).pages:
            resources = page.get("/Resources")
            xobjects = resources.get_object().get("/XObject") if resources else None
            values = xobjects.get_object().values() if xobjects else []
            counts.append(
                sum(value.get_object().get("/Subtype") == "/Image" for value in values)
            )
        return counts
    # Images are a hint, not a requirement: a PDF that pypdf reads for text but
    # not for resources still gets analyzed.
    except Exception:
        return [0] * page_count


def _matches_index(
    read: dict[str, Any], by_document: dict[str, list[dict]] | None, name: str
) -> bool | None:
    """Whether the indexed passages match the PDF's current text.

    Every passage is a slice of its cleaned page, and every page with letters
    yields at least one passage. None when there is no index or the document
    is not in it.
    """
    if by_document is None or name not in by_document:
        return None
    cleaned = read["cleaned"]
    indexed_pages = set()
    for passage in by_document[name]:
        page = passage["page_number"]
        if page > len(cleaned) or passage["text"] not in cleaned[page - 1]:
            return False
        indexed_pages.add(page)
    pages_with_letters = {
        number for number, count in enumerate(read["letters"], 1) if count
    }
    return pages_with_letters == indexed_pages


def _removed_lines(raw: str, kept: str) -> list[str]:
    """Return the lines of `raw` that header and footer removal dropped.

    Lines are compared without surrounding spaces: `strip()` on the page text
    also trims the spaces that end its last line.
    """
    remaining = Counter(line.strip() for line in kept.splitlines())
    removed = []
    for line in (line.strip() for line in raw.splitlines()):
        if not line:
            continue
        if remaining[line] > 0:
            remaining[line] -= 1
        else:
            removed.append(line)
    return removed


def _french_share(words: list[str]) -> float | None:
    """Share of French among common function words, or None if too few."""
    french = sum(word in FRENCH_WORDS for word in words)
    english = sum(word in ENGLISH_WORDS for word in words)
    if french + english < MIN_WORDS_FOR_LANGUAGE:
        return None
    return round(french / (french + english), 2)


def _analyze_index(
    storage_dir: Path, count_tokens: bool
) -> tuple[dict[str, Any], list[dict]]:
    """Describe the passages stored in `storage_dir`, without loading FAISS."""
    manifest_path = storage_dir / "manifest.json"
    metadata_path = storage_dir / "metadata.json"
    if not manifest_path.is_file() or not metadata_path.is_file():
        return {"present": False}, []

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    passages = json.loads(metadata_path.read_text(encoding="utf-8"))
    texts = [passage["text"] for passage in passages]
    duplicates = sum(count - 1 for count in Counter(texts).values() if count > 1)
    shortest = sorted(passages, key=lambda passage: len(passage["text"]))
    index: dict[str, Any] = {
        "present": True,
        "manifest": {key: manifest.get(key) for key in _MANIFEST_KEYS},
        "passage_count": len(passages),
        "passages_per_document": dict(
            Counter(passage["document_name"] for passage in passages)
        ),
        "chars_per_passage": _distribution([len(text) for text in texts]),
        "short_passages": sum(len(text) < SHORT_PASSAGE_CHARS for text in texts),
        "shortest_passages": [
            {
                "name": passage["document_name"],
                "page": passage["page_number"],
                "chars": len(passage["text"]),
                "text": _preview(passage["text"]),
            }
            for passage in shortest[:SHORTEST_PASSAGE_COUNT]
        ],
        "duplicate_passages": duplicates,
        # Short digests of every passage, so `--compare` can count the passages
        # a change really touched even when every statistic stays the same.
        "passage_fingerprints": sorted(_fingerprint(passage) for passage in passages),
    }
    if count_tokens:
        index["tokens"] = _token_stats(texts, manifest)
    return index, passages


_MANIFEST_KEYS = (
    "model_name",
    "chunk_size_tokens",
    "chunk_overlap_tokens",
    "created_at",
    "document_count",
    "chunk_count",
    "skipped_documents",
)


def _fingerprint(passage: dict) -> str:
    """Digest of a passage's text, followed by its page and document.

    The location stays readable so `--compare` can say where passages changed.
    """
    key = f"{passage['document_name']}|{passage['page_number']}|{passage['text']}"
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
    return f"{digest} {passage['page_number']} {passage['document_name']}"


def _group_by_document(passages: list[dict]) -> dict[str, list[dict]]:
    """Indexed passages grouped by document name, in index order."""
    grouped: dict[str, list[dict]] = defaultdict(list)
    for passage in passages:
        grouped[passage["document_name"]].append(passage)
    return dict(grouped)


def _token_stats(texts: list[str], manifest: dict[str, Any]) -> dict[str, Any]:
    """Count model tokens per passage; loads the embedding model."""
    from app.core.retrieval.embeddings import create_embedding_model

    settings = get_settings().model_copy(
        update={"embedding_model_name": manifest["model_name"]}
    )
    model = create_embedding_model(settings)
    counts = [model.count_tokens(text) for text in texts]
    budget = manifest["chunk_size_tokens"]
    return {
        "distribution": _distribution(counts),
        "budget": budget,
        "full_passages": sum(count >= FULL_PASSAGE_RATIO * budget for count in counts),
    }


def _summarize_corpus(documents: list[dict], index: dict[str, Any]) -> dict[str, Any]:
    """Aggregate the per-document figures, check file names and index freshness."""
    readable = [document for document in documents if document["readable"]]
    page_chars = [
        chars
        for document in readable
        for chars in document["chars_per_page"]
        if chars > 0
    ]
    names = [document["name"] for document in documents]
    folded = Counter(unicodedata.normalize("NFC", name).casefold() for name in names)
    built_at = index["manifest"]["created_at"] if index["present"] else None
    by_text: dict[str, list[str]] = defaultdict(list)
    for document in readable:
        if any(document["chars_per_page"]):
            by_text[document["text_digest"]].append(document["name"])
    skipped = set(index["manifest"]["skipped_documents"] or []) if built_at else set()
    return {
        "document_count": len(documents),
        "unreadable_documents": [
            {"name": document["name"], "error": document["error"]}
            for document in documents
            if not document["readable"]
        ],
        "page_count": sum(document["pages"] for document in readable),
        "pages_without_text": sum(d["pages_without_text"] for d in readable),
        "sparse_pages": sum(document["sparse_pages"] for document in readable),
        "image_pages": sum(document["image_pages"] for document in readable),
        "chars_per_page": _distribution(page_chars),
        "documents_with_removed_lines": sum(
            document["pages_with_removed_lines"] > 0 for document in readable
        ),
        "non_french_documents": [
            document["name"]
            for document in readable
            if document["french_share"] is not None and document["french_share"] < 0.5
        ],
        "non_ascii_names": [name for name in names if not name.isascii()],
        "case_insensitive_name_collisions": [
            name for name, count in folded.items() if count > 1
        ],
        "duplicate_documents": [names for names in by_text.values() if len(names) > 1],
        "documents_changed_since_indexing": [
            document["name"]
            for document in readable
            if document["matches_index"] is False
        ],
        "documents_missing_from_index": [
            document["name"]
            for document in documents
            if built_at
            and document["name"] not in index["passages_per_document"]
            and document["name"] not in skipped
            and any(document.get("chars_per_page", []))
        ],
        "indexed_documents_without_pdf": sorted(
            set(index.get("passages_per_document", {})) - set(names)
        ),
        "modified_after_build": [
            document["name"]
            for document in readable
            if _is_after(document["modified_at"], built_at)
        ],
    }


def _distribution(values: list[int]) -> dict[str, float | int | None]:
    """Min, 10th percentile, median, 90th percentile and max of `values`."""
    if not values:
        return {"count": 0, "min": None, "p10": None, "median": None, "p90": None}
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "min": ordered[0],
        "p10": _percentile(ordered, 0.10),
        "median": median(ordered),
        "p90": _percentile(ordered, 0.90),
        "max": ordered[-1],
    }


def _percentile(ordered: list[int], fraction: float) -> int:
    """Nearest-rank percentile of an already sorted list."""
    rank = max(1, round(fraction * len(ordered)))
    return ordered[rank - 1]


def _flat_metrics(corpus: dict[str, Any], index: dict[str, Any]) -> dict[str, Any]:
    """The numbers worth comparing between two runs, in one flat mapping."""
    metrics = {
        "documents": corpus["document_count"],
        "unreadable documents": len(corpus["unreadable_documents"]),
        "pages": corpus["page_count"],
        "pages without text": corpus["pages_without_text"],
        "sparse pages": corpus["sparse_pages"],
        "image pages with little text": corpus["image_pages"],
        "duplicate documents": sum(
            len(names) - 1 for names in corpus["duplicate_documents"]
        ),
        "median chars per page": corpus["chars_per_page"]["median"],
    }
    if index["present"]:
        manifest = index["manifest"]
        metrics |= {
            "indexed documents": manifest["document_count"],
            "skipped documents": len(manifest["skipped_documents"] or []),
            "documents changed since indexing": len(
                corpus["documents_changed_since_indexing"]
            ),
            "passages": index["passage_count"],
            "chunk size (tokens)": manifest["chunk_size_tokens"],
            "chunk overlap (tokens)": manifest["chunk_overlap_tokens"],
            "median chars per passage": index["chars_per_passage"]["median"],
            "p10 chars per passage": index["chars_per_passage"]["p10"],
            "short passages": index["short_passages"],
            "duplicate passages": index["duplicate_passages"],
        }
        if "tokens" in index:
            metrics["passages filling the token budget"] = index["tokens"][
                "full_passages"
            ]
    return metrics


def format_report(report: dict) -> str:
    """Render the report as Markdown, following the docs' open questions."""
    corpus, index = report["corpus"], report["index"]
    lines = [
        "# Corpus and index analysis",
        "",
        f"PDF folder: `{report['pdf_dir']}`. Index: `{report['storage_dir']}`.",
        "",
        "## Corpus",
        "",
        f"- Documents: {corpus['document_count']}, pages: {corpus['page_count']}",
        f"- Unreadable documents: {_names(corpus['unreadable_documents'])}",
        f"- Pages without text: {corpus['pages_without_text']}; "
        f"sparse pages (< {SPARSE_PAGE_LETTERS} letters): {corpus['sparse_pages']}; "
        f"pages with images and < {IMAGE_PAGE_LETTERS} letters: "
        f"{corpus['image_pages']}",
        f"- Characters per page with text: {_describe(corpus['chars_per_page'])}",
        "- Documents where repeated headers or footers were removed: "
        f"{corpus['documents_with_removed_lines']}",
        f"- Documents not mainly French: {_listing(corpus['non_french_documents'])}",
        "- Documents with the same text under another name: "
        + (
            "; ".join(
                " = ".join(f"`{_short(name)}`" for name in names)
                for names in corpus["duplicate_documents"]
            )
            or "none"
        ),
        f"- Non-ASCII file names: {len(corpus['non_ascii_names'])}; "
        "case-insensitive collisions: "
        f"{_listing(corpus['case_insensitive_name_collisions'])}",
        "",
        "## Index",
        "",
    ]
    lines += _format_index(index, corpus)
    lines += [
        "",
        "## Documents",
        "",
        f"| Document | Pages | Empty | Sparse (< {SPARSE_PAGE_LETTERS} letters) "
        f"| Images, < {IMAGE_PAGE_LETTERS} letters | Median chars/page "
        "| French | Passages | Matches index |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    lines += [_document_row(document) for document in report["documents"]]
    lines += _format_inspection_list(report)
    examples = [
        (document["name"], document["removed_line_examples"])
        for document in report["documents"]
        if document.get("removed_line_examples")
    ]
    if examples:
        lines += ["", "## Removed header and footer lines (examples)", ""]
        lines += [
            f"- `{_short(name)}`: " + "; ".join(f"`{line}`" for line in removed)
            for name, removed in examples
        ]
    return "\n".join(lines)


def _format_index(index: dict[str, Any], corpus: dict[str, Any]) -> list[str]:
    """Index section of the report."""
    if not index["present"]:
        return ["No index found: run the ingestion, then analyze again."]
    manifest = index["manifest"]
    lines = [
        f"- Built {manifest['created_at']} with `{manifest['model_name']}`, "
        f"chunks of {manifest['chunk_size_tokens']} tokens, "
        f"overlap {manifest['chunk_overlap_tokens']}",
        f"- Passages: {index['passage_count']} from "
        f"{manifest['document_count']} document(s); "
        f"skipped: {_listing(manifest['skipped_documents'] or [])}",
        f"- Characters per passage: {_describe(index['chars_per_passage'])}",
        f"- Short passages (< {SHORT_PASSAGE_CHARS} chars): {index['short_passages']}; "
        f"exact duplicates: {index['duplicate_passages']}",
    ]
    if "tokens" in index:
        tokens = index["tokens"]
        lines.append(
            f"- Tokens per passage: {_describe(tokens['distribution'])}; "
            f"passages filling the {tokens['budget']}-token budget: "
            f"{tokens['full_passages']}"
        )
    lines += _format_freshness(corpus)
    return lines


def _format_freshness(corpus: dict[str, Any]) -> list[str]:
    """Whether the index still matches the PDFs, judged on content, not dates."""
    changed = corpus["documents_changed_since_indexing"]
    missing = corpus["documents_missing_from_index"]
    orphans = corpus["indexed_documents_without_pdf"]
    if changed or missing or orphans:
        lines = [
            "- **Stale index:** the passages no longer match the PDFs; "
            "run the ingestion again.",
            f"  - Text changed since indexing: {_listing(changed)}",
            f"  - PDFs with text but no passage (not skipped): {_listing(missing)}",
            f"  - Indexed documents whose PDF is gone: {_listing(orphans)}",
        ]
    else:
        lines = ["- Index content matches the current text of every PDF."]
    # A date after the build alone is not staleness: a copy or `touch` changes it.
    date_only = [
        name
        for name in corpus["modified_after_build"]
        if name not in changed and name not in missing
    ]
    if date_only:
        lines.append(
            f"- Modified after the build by date only, text unchanged (a copy or "
            f"`touch`): {_listing(date_only)}. These need no rebuild."
        )
    return lines


def _format_inspection_list(report: dict) -> list[str]:
    """Pages and passages worth reading, with where to find them."""
    pages = [
        f"- `{_short(document['name'])}` p.{page['page']}: "
        f"{page['letters']} letters, {page['images']} image(s)"
        for document in report["documents"]
        if document["readable"]
        for page in document["pages_to_inspect"]
    ]
    passages = [
        f"- `{_short(item['name'])}` p.{item['page']}, {item['chars']} chars: "
        f"{item['text']}"
        for item in report["index"].get("shortest_passages", [])
    ]
    lines = []
    if pages:
        lines += ["", "## Pages to inspect (sparse, or images with little text)", ""]
        lines += pages
    if passages:
        lines += ["", "## Shortest passages", ""]
        lines += passages
    if pages or passages:
        lines += [
            "",
            "Read one document as ingestion sees it with `--document NAME`.",
        ]
    return lines


def _is_after(first: str | None, second: str | None) -> bool:
    """Whether ISO timestamp `first` is later than `second`; False if one is missing."""
    if not first or not second:
        return False
    return datetime.fromisoformat(first) > datetime.fromisoformat(second)


def _document_row(document: dict[str, Any]) -> str:
    """One row of the per-document table."""
    if not document["readable"]:
        return f"| `{_short(document['name'])}` | unreadable: {document['error']} |"
    pages_chars = [chars for chars in document["chars_per_page"] if chars > 0]
    share = document["french_share"]
    matches = {True: "yes", False: "**no**", None: "-"}[document["matches_index"]]
    cells = [
        f"`{_short(document['name'])}`",
        document["pages"],
        document["pages_without_text"],
        document["sparse_pages"],
        document["image_pages"],
        f"{median(pages_chars):g}" if pages_chars else "-",
        f"{share:.0%}" if share is not None else "?",
        document["passages"] if document["passages"] is not None else "-",
        matches,
    ]
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def format_document(name: str, pdf_dir: Path, storage_dir: Path) -> str:
    """One document's cleaned pages and indexed passages, as ingestion sees them."""
    paths = {get_document_name(path, pdf_dir): path for path in list_pdf_files(pdf_dir)}
    if name not in paths:
        raise ValueError(
            f"no PDF named '{name}' in {pdf_dir}; known names: {', '.join(paths)}"
        )
    read = _read_document(paths[name], name)
    _, passages = _analyze_index(storage_dir, count_tokens=False)
    own = [passage for passage in passages if passage["document_name"] == name]
    lines = [f"# `{name}`", ""]
    for number, text in enumerate(read["cleaned"], 1):
        lines += [
            f"## Page {number}: {read['letters'][number - 1]} letters, "
            f"{read['images'][number - 1]} image(s), cleaned text",
            "",
            text or "(no text)",
            "",
        ]
        for passage in (p for p in own if p["page_number"] == number):
            lines.append(
                f"- Passage {passage['chunk_index'] + 1} "
                f"({len(passage['text'])} chars): {_preview(passage['text'])}"
            )
        lines.append("")
    if not own:
        lines.append(f"No indexed passage for this document in `{storage_dir}`.")
    return "\n".join(lines)


def format_comparison(before: dict, after: dict) -> str:
    """Render the metrics of two reports side by side."""
    keys = list(dict.fromkeys([*before["metrics"], *after["metrics"]]))
    lines = [
        "# Analysis comparison",
        "",
        f"Before: `{before['storage_dir']}`. After: `{after['storage_dir']}`.",
        "",
        "| Metric | Before | After | Change |",
        "|---|---|---|---|",
    ]
    for key in keys:
        old, new = before["metrics"].get(key), after["metrics"].get(key)
        change = (
            f"{new - old:+g}"
            if isinstance(old, int | float) and isinstance(new, int | float)
            else ""
        )
        lines.append(f"| {key} | {_cell(old)} | {_cell(new)} | {change} |")
    old_prints = set(before["index"].get("passage_fingerprints", []))
    new_prints = set(after["index"].get("passage_fingerprints", []))
    if old_prints or new_prints:
        lines += [
            "",
            f"Passages only in before: {len(old_prints - new_prints)}; "
            f"only in after: {len(new_prints - old_prints)}; "
            f"unchanged: {len(old_prints & new_prints)}.",
        ]
        changed_pages = sorted(
            {
                (location[1], int(location[0]))
                for location in (
                    entry.split(" ", 2)[1:] for entry in old_prints ^ new_prints
                )
                if len(location) == 2
            }
        )
        if changed_pages:
            lines.append(
                "Pages with changed passages: "
                + "; ".join(
                    f"`{_short(name)}` p.{page}" for name, page in changed_pages
                )
            )
    return "\n".join(lines)


def _load_report(path: Path) -> dict:
    """Read a report saved with `--json`."""
    report = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or "metrics" not in report:
        raise ValueError(f"{path} is not a report saved with --json")
    return report


def _describe(distribution: dict[str, Any]) -> str:
    """Short text for a distribution."""
    if not distribution["count"]:
        return "none"
    return (
        f"median {distribution['median']:g} "
        f"(p10 {distribution['p10']}, p90 {distribution['p90']}, "
        f"min {distribution['min']}, max {distribution['max']})"
    )


def _preview(text: str) -> str:
    """The start of a text on one line."""
    flat = " ".join(text.split())
    return flat if len(flat) <= PREVIEW_CHARS else flat[: PREVIEW_CHARS - 1] + "…"


def _names(items: list[dict[str, str]]) -> str:
    """List of names with their error, or 'none'."""
    return "; ".join(f"`{i['name']}` ({i['error']})" for i in items) or "none"


def _listing(names: list[str]) -> str:
    """Comma-separated names, or 'none'."""
    return ", ".join(f"`{_short(name)}`" for name in names) or "none"


def _short(name: str, width: int = 60) -> str:
    """Shorten a long file name for a table cell."""
    return name if len(name) <= width else name[: width - 1] + "…"


def _cell(value: Any) -> str:
    """Table cell for a metric that may be missing."""
    if value is None:
        return "-"
    return f"{value:g}" if isinstance(value, float) else str(value)


if __name__ == "__main__":
    raise SystemExit(main())
