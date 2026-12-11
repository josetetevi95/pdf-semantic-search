"""Tests for the relevance evaluation command."""

import io
import json
import runpy
import sys
from pathlib import Path
from unittest.mock import Mock
from urllib.error import URLError

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "evaluate_relevance.py"


def test_main_reports_rank_and_metrics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    references = tmp_path / "references.json"
    references.write_text(
        json.dumps(
            [
                {"query": "Question sur le délai", "document_name": "guide.pdf"},
                {
                    "query": "Documents requis",
                    "document_name": "guide.pdf",
                    "page_number": 4,
                },
                {"query": "Formulaire", "document_name": "form.pdf"},
            ]
        ),
        encoding="utf-8",
    )
    results = [
        {"document_name": "guide.pdf", "page_number": 2},
        {"document_name": "guide.pdf", "page_number": 4},
        {"document_name": "form.pdf", "page_number": 1},
    ]
    response = json.dumps({"results": results}).encode()
    urlopen = Mock(side_effect=[io.BytesIO(response) for _ in range(3)])
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(SCRIPT),
            str(references),
            "--base-url",
            "http://api.test/v1/",
            "--top-k",
            "2",
        ],
    )

    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")

    assert exit_info.value.code == 0
    requests = [call.args[0] for call in urlopen.call_args_list]
    assert [request.full_url for request in requests] == [
        "http://api.test/v1/search"
    ] * 3
    assert [request.get_method() for request in requests] == ["POST"] * 3
    assert [json.loads(request.data) for request in requests] == [
        {"query": "Question sur le délai", "top_k": 2},
        {"query": "Documents requis", "top_k": 2},
        {"query": "Formulaire", "top_k": 2},
    ]
    output = capsys.readouterr().out
    assert "Rank 1" in output
    assert "Rank 2" in output
    assert "Miss" in output
    assert "Hit@2: 2/3 (66.7%)" in output
    assert "MRR@2: 0.500" in output


@pytest.mark.parametrize("page_number", [None, 0, True, "1"])
def test_main_rejects_invalid_page_before_sending_requests(
    page_number: object,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    references = tmp_path / "references.json"
    references.write_text(
        json.dumps(
            [
                {"query": "First question", "document_name": "guide.pdf"},
                {
                    "query": "Second question",
                    "document_name": "guide.pdf",
                    "page_number": page_number,
                },
            ]
        ),
        encoding="utf-8",
    )
    urlopen = Mock()
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(references)])

    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")

    assert exit_info.value.code == 2
    output = capsys.readouterr().err
    assert "Case 2" in output
    assert "page_number must be a positive integer" in output
    urlopen.assert_not_called()


def test_main_reports_unreachable_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    references = tmp_path / "references.json"
    references.write_text(
        '[{"query": "Question", "document_name": "guide.pdf"}]', encoding="utf-8"
    )
    urlopen = Mock(side_effect=URLError("connection refused"))
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(references)])

    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")

    assert exit_info.value.code == 1
    captured = capsys.readouterr()
    assert "Case 1" in captured.err
    assert "http://127.0.0.1:8000/search" in captured.err
    assert "connection refused" in captured.err
    assert "Hit@" not in captured.out
