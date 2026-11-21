import json
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from clipcite.evals.cli import load_suite, main
from clipcite.evals.metrics import is_hit, recall_at_k, tiou

REPO = Path(__file__).resolve().parents[3]
MINI = REPO / "py" / "tests" / "fixtures" / "mini"
GOLDEN_FIELDS = {
    "id",
    "corpus",
    "split",
    "type",
    "paraphrase_level",
    "question",
    "video",
    "gold_spans",
    "gold_slide_idx",
    "reference_answer",
    "labeled_on",
    "notes",
}
# Delay of the fake service, far above the `usage.ms` it reports.
SERVICE_DELAY_S = 0.05


def _span() -> st.SearchStrategy[tuple[float, float]]:
    starts = st.floats(min_value=0.0, max_value=7200.0)
    lengths = st.floats(min_value=0.01, max_value=600.0)
    return st.tuples(starts, lengths).map(lambda pair: (pair[0], pair[0] + pair[1]))


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ((10.0, 20.0), (10.0, 20.0), 1.0),
        ((0.0, 10.0), (5.0, 15.0), 5.0 / 15.0),
        ((0.0, 10.0), (2.0, 4.0), 0.2),
        ((0.0, 10.0), (10.0, 20.0), 0.0),
        ((0.0, 10.0), (30.0, 40.0), 0.0),
    ],
)
def test_tiou_is_intersection_over_union(
    a: tuple[float, float], b: tuple[float, float], expected: float
) -> None:
    assert tiou(a, b) == pytest.approx(expected)


@pytest.mark.parametrize("bad", [(5.0, 5.0), (8.0, 3.0)])
def test_tiou_rejects_a_span_without_positive_length(bad: tuple[float, float]) -> None:
    with pytest.raises(ValueError, match="positive length"):
        tiou(bad, (0.0, 10.0))
    with pytest.raises(ValueError, match="positive length"):
        tiou((0.0, 10.0), bad)


@given(_span(), _span())
def test_tiou_is_symmetric_and_within_unit_interval(
    a: tuple[float, float], b: tuple[float, float]
) -> None:
    assert tiou(a, b) == tiou(b, a)
    assert 0.0 <= tiou(a, b) <= 1.0


def test_a_hit_needs_overlap_of_at_least_three_tenths_with_some_gold_span() -> None:
    assert is_hit((0.0, 3.0), [(0.0, 10.0)])
    assert not is_hit((0.0, 2.9), [(0.0, 10.0)])
    assert is_hit((50.0, 60.0), [(0.0, 10.0), (52.0, 61.0)])
    assert not is_hit((0.0, 10.0), [])


def test_recall_at_k_counts_questions_with_a_hit_among_the_first_k() -> None:
    hits = [[False, True], [True], [False, False]]

    assert recall_at_k(hits, 1) == pytest.approx(1 / 3)
    assert recall_at_k(hits, 2) == pytest.approx(2 / 3)


def test_recall_at_k_counts_a_question_with_no_results_as_a_miss() -> None:
    assert recall_at_k([[], [True]], 1) == 0.5


def test_recall_at_k_rejects_an_empty_question_list() -> None:
    with pytest.raises(ValueError, match="at least one question"):
        recall_at_k([], 1)


@given(st.lists(st.lists(st.booleans(), max_size=12), min_size=1), st.integers(1, 11))
def test_recall_at_k_never_decreases_with_k(hits: list[list[bool]], k: int) -> None:
    assert recall_at_k(hits, k) <= recall_at_k(hits, k + 1)


def test_smoke_suite_has_three_questions_on_the_mini_fixture(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lines = (REPO / "evals" / "golden" / "smoke.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines]

    assert len(rows) == 3
    assert len({row["id"] for row in rows}) == 3
    for row in rows:
        assert set(row) == GOLDEN_FIELDS
        assert row["corpus"] == "mini"
        video = json.loads((MINI / row["video"] / "video.json").read_text(encoding="utf-8"))
        for start, end in row["gold_spans"]:
            assert 0.0 <= start < end <= video["duration_s"]
            assert end - start >= 10.0
    monkeypatch.chdir(REPO)
    suite = load_suite("smoke")
    assert suite.corpus == "mini"
    assert suite.gate == {"recall_at_1": 1.0}
    assert [q.question for q in suite.questions] == [row["question"] for row in rows]


class _FakeService(ThreadingHTTPServer):
    """Answers POST /v1/ask with the citations scripted for each question."""

    def __init__(self, answers: dict[str, list[tuple[str, float, float]]]) -> None:
        super().__init__(("127.0.0.1", 0), _AskHandler)
        self.answers = answers
        self.bodies: list[dict[str, Any]] = []
        self.status = 200
        self.body: bytes | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"


class _AskHandler(BaseHTTPRequestHandler):
    server: _FakeService

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.bodies.append(body)
        time.sleep(SERVICE_DELAY_S)
        citations = [
            {"video_slug": slug, "t_start_s": start, "t_end_s": end}
            for slug, start, end in self.server.answers.get(body["question"], [])
        ]
        payload = json.dumps({"citations": citations, "usage": {"cost_usd": 0, "ms": 1}})
        self.send_response(self.server.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(self.server.body or payload.encode())

    def log_message(self, format: str, *args: Any) -> None:
        """Silent: the tests read stderr, which must hold only what the harness writes."""


@contextmanager
def _service_for(answers: dict[str, list[tuple[str, float, float]]]) -> Iterator[_FakeService]:
    service = _FakeService(answers)
    thread = threading.Thread(target=service.serve_forever, daemon=True)
    thread.start()
    try:
        yield service
    finally:
        service.shutdown()
        service.server_close()


def _question(qid: str, text: str, kind: str = "factual") -> dict[str, Any]:
    spans = [] if kind == "sin_respuesta" else [[10.0, 30.0]]
    return {"id": qid, "type": kind, "question": text, "video": "v1", "gold_spans": spans}


QUESTIONS = [
    _question("q1", "uno"),
    _question("q2", "dos"),
    _question("q3", "tres", "sin_respuesta"),
]
RIGHT = [("v1", 12.0, 28.0)]


@pytest.fixture
def suite_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A working directory with an `evals/suites.yaml` holding the suite `tiny`."""
    golden = tmp_path / "evals" / "golden" / "tiny.jsonl"
    golden.parent.mkdir(parents=True)
    golden.write_text("".join(json.dumps(q) + "\n" for q in QUESTIONS), encoding="utf-8")
    (tmp_path / "evals" / "suites.yaml").write_text(
        "suites:\n  tiny:\n    file: golden/tiny.jsonl\n    corpus: c1\n"
        "    gate:\n      recall_at_1: 1.0\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_run_prints_recall_at_1_and_client_latency(
    suite_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with _service_for({"uno": RIGHT, "dos": RIGHT}) as service:
        code = main(["run", "--suite", "tiny", "--target", service.url])

    out = capsys.readouterr().out
    assert code == 0
    assert "recall@1 (tIoU >= 0.3) 1.000" in out
    client_ms = float(out.split("p50 client ")[1].split(" ms")[0])
    assert client_ms >= SERVICE_DELAY_S * 1000
    assert "p50 service 1.0 ms" in out
    assert [body["corpus"] for body in service.bodies] == ["c1", "c1", "c1"]
    assert all("pipeline" not in body for body in service.bodies)


def test_recall_ignores_lower_ranks_other_videos_and_unanswerable_questions(
    suite_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # q1 hits only at rank 2, q2 cites the right span of another video; q3 has no answer.
    answers = {"uno": [("v1", 100.0, 120.0), *RIGHT], "dos": [("v2", 12.0, 28.0)], "tres": RIGHT}
    with _service_for(answers) as service:
        code = main(["run", "--suite", "tiny", "--target", service.url])

    assert code == 0
    assert "recall@1 (tIoU >= 0.3) 0.000" in capsys.readouterr().out


def test_gate_exits_non_zero_when_the_suite_threshold_is_missed(
    suite_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with _service_for({"uno": RIGHT}) as service:
        code = main(["run", "--suite", "tiny", "--target", service.url, "--gate"])

    captured = capsys.readouterr()
    assert code == 1
    assert "recall@1 (tIoU >= 0.3) 0.500" in captured.out
    assert "served: recall_at_1 0.500 < 1.0" in captured.err


def test_gate_passes_when_every_variant_meets_the_threshold(
    suite_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with _service_for({"uno": RIGHT, "dos": RIGHT}) as service:
        code = main(["run", "--suite", "tiny", "--target", service.url, "--gate"])

    assert code == 0
    assert "gate passed" in capsys.readouterr().out


def test_report_writes_one_markdown_row_per_variant(suite_dir: Path) -> None:
    report = suite_dir / "docs" / "eval" / "smoke.md"
    argv = ["run", "--suite", "tiny", "--pipeline", "served,lexical-moments"]
    with _service_for({"uno": RIGHT, "dos": RIGHT}) as service:
        code = main([*argv, "--target", service.url, "--report", str(report)])

    assert code == 0
    rows = [line for line in report.read_text(encoding="utf-8").splitlines() if line[:2] == "| "]
    assert rows[0].startswith("| Variante |")
    assert [row.split(" | ")[0] for row in rows[1:]] == ["| served", "| lexical-moments"]
    assert all("| 1,000 |" in row for row in rows[1:])
    assert f"uv run clipcite-eval {' '.join(argv)} --target {service.url}" in report.read_text(
        encoding="utf-8"
    )
    pipelines = [body.get("pipeline") for body in service.bodies]
    assert pipelines == [None] * 3 + ["lexical-moments"] * 3


def test_a_failing_service_is_reported_without_question_text(
    suite_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with _service_for({}) as service:
        service.status = 503
        code = main(["run", "--suite", "tiny", "--target", service.url])

    err = capsys.readouterr().err
    assert code == 2
    assert "503" in err
    assert "uno" not in err


def test_a_body_off_the_contract_is_reported(
    suite_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with _service_for({}) as service:
        service.body = b'{"citations": [{"video_slug": "v1"}]}'
        code = main(["run", "--suite", "tiny", "--target", service.url])

    assert code == 2
    assert "unexpected body" in capsys.readouterr().err


def test_an_unreachable_service_is_reported(
    suite_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        closed_port = probe.getsockname()[1]

    code = main(["run", "--suite", "tiny", "--target", f"http://127.0.0.1:{closed_port}"])

    assert code == 2
    assert "could not reach" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("suites_yaml", "message"),
    [
        ("suites: {}\n", "no suite 'tiny'"),
        ("suites:\n  tiny:\n    file: golden/tiny.jsonl\n", "is malformed"),
        (
            "suites:\n  tiny:\n    file: golden/tiny.jsonl\n    corpus: c1\n"
            "    gate:\n      mrr: 0.5\n",
            "unknown gate metric 'mrr'",
        ),
        ("suites:\n  tiny:\n    file: golden/missing.jsonl\n    corpus: c1\n", "missing.jsonl"),
        ("suites: [\n", "suites.yaml"),
    ],
)
def test_a_broken_suite_is_a_clear_error(
    suite_dir: Path, capsys: pytest.CaptureFixture[str], suites_yaml: str, message: str
) -> None:
    (suite_dir / "evals" / "suites.yaml").write_text(suites_yaml, encoding="utf-8")

    code = main(["run", "--suite", "tiny", "--target", "http://127.0.0.1:9"])

    assert code == 2
    assert message in capsys.readouterr().err


def test_a_malformed_golden_line_names_its_line(
    suite_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    golden = suite_dir / "evals" / "golden" / "tiny.jsonl"
    golden.write_text(json.dumps(QUESTIONS[0]) + '\n{"id": "q2"}\n', encoding="utf-8")

    code = main(["run", "--suite", "tiny", "--target", "http://127.0.0.1:9"])

    assert code == 2
    assert "tiny.jsonl:2" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv",
    [
        ["run", "--suite", "tiny", "--target", "file:///etc/passwd"],
        ["run", "--suite", "tiny", "--target", "http://127.0.0.1:9", "--pipeline", "a,,b"],
    ],
)
def test_invalid_arguments_are_usage_errors(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(argv)
    assert exit_info.value.code == 2
