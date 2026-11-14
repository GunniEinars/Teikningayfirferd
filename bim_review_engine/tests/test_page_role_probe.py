"""Tests for the EV-9D-M read-only page-role probe (synthetic fixtures only).

No dev identifier, title, drawing number or family code appears as a literal in
the tool or in this file; the fixtures are synthetic.
"""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ENGINE_ROOT = Path(__file__).resolve().parents[1]
TOOLS = ENGINE_ROOT / "tools"

sys.path.insert(0, str(TOOLS.parent))

import tools.page_role_probe as probe  # noqa: E402


def _make_database(directory: Path) -> tuple[str, dict[str, object]]:
    """Create a synthetic run database and return its path plus page facts."""
    directory.mkdir(parents=True, exist_ok=True)
    database = directory / "bim_review.sqlite3"
    connection = sqlite3.connect(database)
    connection.executescript(
        """
        CREATE TABLE pages (
            page_uid TEXT PRIMARY KEY, sha256 TEXT, page_index INTEGER,
            width_pt REAL, height_pt REAL, char_count INTEGER,
            text_block_count INTEGER, text_line_count INTEGER,
            span_count INTEGER, image_block_count INTEGER
        );
        CREATE TABLE runs (run_id TEXT PRIMARY KEY, created_at TEXT);
        CREATE TABLE drawing_identities (
            identity_id INTEGER PRIMARY KEY, run_id TEXT, page_uid TEXT,
            drawing_title TEXT
        );
        CREATE TABLE dimension_annotations (
            annotation_key TEXT PRIMARY KEY, run_id TEXT, page_uid TEXT,
            comparison_eligible INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE dimension_candidates (
            candidate_key TEXT PRIMARY KEY, run_id TEXT, page_uid TEXT
        );
        CREATE TABLE findings (finding_id INTEGER PRIMARY KEY, run_id TEXT, rule_id TEXT);
        CREATE TABLE finding_drawings (finding_id INTEGER, page_uid TEXT);
        CREATE TABLE finding_evidence (finding_id INTEGER, page_uid TEXT);
        CREATE TABLE analysis_run_completeness (
            page_uid TEXT PRIMARY KEY, identity_applicability TEXT, identity_status TEXT
        );
        CREATE TABLE run_pages (run_id TEXT, page_uid TEXT);
        """
    )
    connection.execute("INSERT INTO runs VALUES ('run-1', '2026-01-01T00:00:00Z')")
    # Text pages: prose lines in few blocks, plus one annotation and one finding.
    # Drawing pages: many short blocks, so the prose signals do not fire.
    specs = [
        ("text-a", "sha-text", 0, "", 1200, 100, 2, 100, 0, 1),
        ("text-b", "sha-text", 1, "", 5000, 60, 2, 60, 0, 0),
        ("draw-a", "sha-draw", 0, "PLAN", 1000, 100, 80, 100, 2, 2),
        ("draw-b", "sha-draw", 1, "PLAN", 800, 60, 50, 60, 0, 0),
    ]
    for uid, sha, index, title, chars, lines, blocks, spans, images, annotations in specs:
        connection.execute(
            "INSERT INTO pages VALUES (?,?,?,?,?,?,?,?,?,?)",
            (uid, sha, index, 1190.0, 842.0, chars, blocks, lines, spans, images),
        )
        connection.execute(
            "INSERT INTO drawing_identities VALUES (NULL, 'run-1', ?, ?)", (uid, title)
        )
        connection.execute(
            "INSERT INTO analysis_run_completeness VALUES (?, 'applicable', 'resolved')",
            (uid,),
        )
        connection.execute("INSERT INTO run_pages VALUES ('run-1', ?)", (uid,))
        for number in range(annotations):
            connection.execute(
                "INSERT INTO dimension_annotations VALUES "
                "('annot-' || ?, 'run-1', ?, 0)",
                (f"{uid}-{number}", uid),
            )
    connection.execute(
        "INSERT INTO findings VALUES (1, 'run-1', 'RULE_ONE')"
    )
    connection.execute("INSERT INTO finding_drawings VALUES (1, 'text-a')")
    connection.execute("INSERT INTO finding_evidence VALUES (1, 'text-a')")
    connection.commit()
    connection.close()
    facts = {
        "text_pages": 2,
        "drawing_pages": 2,
        "text_annotations": 1,
        "text_findings": 1,
    }
    return str(database), facts


def _write_map(path: Path, data_dir: Path) -> None:
    """Write a two-page map that names `data_dir`."""
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(
            ("sample_id", "family", "data_dir", "page_uid", "file_index", "page_index")
        )
        writer.writerow(("S-1", "synth", str(data_dir), "text-a", 0, 0))
        writer.writerow(("S-2", "synth", str(data_dir), "text-b", 0, 1))
        writer.writerow(("S-3", "synth", str(data_dir), "draw-a", 1, 0))
        writer.writerow(("S-4", "synth", str(data_dir), "draw-b", 1, 1))


def _write_labels(path: Path) -> None:
    """Write synthetic truth labels for the mapped pages."""
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(
            ("sample_id", "family", "truth_number", "truth_title", "truth_revision",
             "truth_project", "truth_is_drawing")
        )
        writer.writerow(("S-1", "synth", "ABSENT", "ABSENT", "ABSENT", "ABSENT", "no"))
        writer.writerow(("S-2", "synth", "ABSENT", "ABSENT", "ABSENT", "ABSENT", "register"))
        writer.writerow(("S-3", "synth", "ABSENT", "ABSENT", "ABSENT", "ABSENT", "yes"))
        writer.writerow(("S-4", "synth", "ABSENT", "ABSENT", "ABSENT", "ABSENT", "yes"))


def _run(tmp_path: Path) -> tuple[Path, Path, dict[str, object]]:
    """Build the fixture and run the probe; returns (json, tsv, facts)."""
    database, facts = _make_database(tmp_path / "data")
    mapping = tmp_path / "map.tsv"
    labels = tmp_path / "labels.tsv"
    _write_map(mapping, tmp_path / "data")
    _write_labels(labels)
    json_out = tmp_path / "result.json"
    pages_out = tmp_path / "pages.tsv"
    assert (
        probe.main(
            [
                "--map",
                str(mapping),
                "--labels",
                str(labels),
                "--json-out",
                str(json_out),
                "--pages-out",
                str(pages_out),
            ]
        )
        == 0
    )
    return json_out, pages_out, facts


def test_read_only_and_byte_deterministic(tmp_path):
    database, _facts = _make_database(tmp_path / "data")
    before = hashlib.sha256(Path(database).read_bytes()).hexdigest()
    mapping = tmp_path / "map.tsv"
    labels = tmp_path / "labels.tsv"
    _write_map(mapping, tmp_path / "data")
    _write_labels(labels)
    first_json = tmp_path / "a.json"
    second_json = tmp_path / "b.json"
    first_tsv = tmp_path / "a.tsv"
    second_tsv = tmp_path / "b.tsv"
    args = ["--map", str(mapping), "--labels", str(labels)]
    assert probe.main(args + ["--json-out", str(first_json), "--pages-out", str(first_tsv)]) == 0
    assert probe.main(args + ["--json-out", str(second_json), "--pages-out", str(second_tsv)]) == 0
    assert first_json.read_bytes() == second_json.read_bytes()
    assert first_tsv.read_bytes() == second_tsv.read_bytes()
    assert hashlib.sha256(Path(database).read_bytes()).hexdigest() == before


def test_refuses_a_directory_it_was_not_given(tmp_path):
    _make_database(tmp_path / "data")
    mapping = tmp_path / "map.tsv"
    _write_map(mapping, tmp_path / "data")
    allowed = probe.allowed_dirs(probe.read_map(str(mapping)))
    with pytest.raises(SystemExit):
        probe.checked_dir(str(tmp_path / "other"), allowed)
    assert probe.checked_dir(str(tmp_path / "data"), allowed)


def test_current_rule_cross_tab_and_cost(tmp_path):
    json_out, _pages_out, facts = _run(tmp_path)
    result = json.loads(json_out.read_text(encoding="utf-8"))
    assert result["current_rule"]["cross_tab"] == {
        "text_schedule_or_notes": 0,
        "text_drawing": int(facts["text_pages"]),
        "drawing_schedule_or_notes": 0,
        "drawing_drawing": int(facts["drawing_pages"]),
    }
    cost = result["misclassified_text_cost"]
    assert cost["pages"] == int(facts["text_pages"])
    assert cost["annotation_rows"] == int(facts["text_annotations"])
    assert cost["findings"] == int(facts["text_findings"])
    assert cost["findings_by_rule"] == {"RULE_ONE": 1}


def test_prose_signals_separate_the_synthetic_classes(tmp_path):
    json_out, _pages_out, _facts = _run(tmp_path)
    result = json.loads(json_out.read_text(encoding="utf-8"))
    chosen = result["best_rule"]
    assert chosen is not None
    assert chosen["text_captured"] == 2
    assert chosen["drawing_called_text"] == 0
    assert chosen["qualifies"] is True
    assert result["signals"]["lines_per_block"]["qualifies"] is True


def test_census_counts_candidate_effect_per_family(tmp_path):
    json_out, _pages_out, facts = _run(tmp_path)
    result = json.loads(json_out.read_text(encoding="utf-8"))
    census = result["census"]["candidate_rule"]["synth"]
    assert census["pages"] == 4
    assert census["called_text"] == int(facts["text_pages"])
    assert census["annotation_rows"] == int(facts["text_annotations"])
    assert census["findings"] == int(facts["text_findings"])
    assert result["census"]["current_title_rule"]["synth"]["called_text"] == 0


def test_page_tsv_carries_no_title_text(tmp_path):
    _json_out, pages_out, facts = _run(tmp_path)
    with open(pages_out, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    assert len(rows) == int(facts["text_pages"]) + int(facts["drawing_pages"])
    assert "drawing_title" not in rows[0]
    assert all("title" not in value.lower() for value in rows[0].values())
    assert {row["role"] for row in rows} == {"drawing"}


def test_mode_without_labels_is_measurement_only(tmp_path):
    database, _facts = _make_database(tmp_path / "data")
    mapping = tmp_path / "map.tsv"
    _write_map(mapping, tmp_path / "data")
    json_out = tmp_path / "result.json"
    assert probe.main(["--map", str(mapping), "--json-out", str(json_out)]) == 0
    result = json.loads(json_out.read_text(encoding="utf-8"))
    assert result["labelled_pages"] == 0
    assert result["text_pages"] == 0
    assert result["pages_total"] == 4


def test_tool_and_test_contain_no_identifier_shaped_literal():
    """No dev identifier, drawing number or family code is hard-coded."""
    identifier = re.compile(r"^[A-Za-z]{1,4}-\d{2,5}$")
    family_code = re.compile(r"^i\d-f\d{2}$")
    paths = [TOOLS / "page_role_probe.py", Path(__file__)]
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert not identifier.match(node.value), node.value
                assert not family_code.match(node.value), node.value


def test_no_bim_engine_module_imports_the_tool():
    """The probe is a DEV tool: production modules never import it."""
    for path in (ENGINE_ROOT / "bim_engine").rglob("*.py"):
        if path.name == "page_role_probe.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: set[str] = set()
            if isinstance(node, ast.Import):
                names = {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                names = {node.module or ""}
            assert not any("page_role_probe" in name for name in names), (path, names)

