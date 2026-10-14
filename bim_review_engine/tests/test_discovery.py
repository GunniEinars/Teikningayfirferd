"""Tests for source discovery, hashing and manifest diffing."""

from __future__ import annotations

from bim_engine import discovery
from tests._pdfgen import make_pdf, marker_text


def test_recursive_discovery_and_counts(tmp_path):
    src = tmp_path / "drawings"
    (src / "sub" / "deep").mkdir(parents=True)
    make_pdf(src / "a.pdf", [{"text": marker_text(1)}])
    make_pdf(src / "sub" / "b.pdf", [{"text": marker_text(2)}])
    make_pdf(src / "sub" / "deep" / "c.pdf", [{"text": marker_text(3)}])
    (src / "notes.txt").write_text("not a drawing", encoding="utf-8")

    result = discovery.discover(src)
    assert result.pdf_count == 3
    assert result.readable_count == 3
    assert result.error_count == 0
    assert result.non_pdf_count == 1
    rels = [f.rel_path for f in result.files]
    assert rels == sorted(rels, key=str.lower)
    assert "sub/deep/c.pdf" in rels  # forward slashes, recursive
    assert all("\\" not in r for r in rels)


def test_hash_is_stable_and_content_sensitive(tmp_path):
    a = tmp_path / "a.pdf"
    b = tmp_path / "b.pdf"
    make_pdf(a, [{"text": marker_text(1)}])
    make_pdf(b, [{"text": "different content entirely"}])
    h1 = discovery.sha256_file(a)
    h2 = discovery.sha256_file(a)
    assert h1 == h2
    assert len(h1) == 64
    assert discovery.sha256_file(b) != h1


def test_more_pages_changes_hash(tmp_path):
    one = tmp_path / "one.pdf"
    two = tmp_path / "two.pdf"
    make_pdf(one, [{"text": marker_text(1)}])
    make_pdf(two, [{"text": marker_text(1)}, {"text": marker_text(2)}])
    assert discovery.sha256_file(one) != discovery.sha256_file(two)


def test_manifest_diff_added_removed_changed():
    stored = {"a.pdf": "1", "b.pdf": "2", "c.pdf": "3"}
    current = {"a.pdf": "1", "b.pdf": "9", "d.pdf": "4"}
    diff = discovery.diff_manifest(stored, current)
    assert diff.added == ["d.pdf"]
    assert diff.removed == ["c.pdf"]
    assert diff.changed == ["b.pdf"]
    assert not diff.identical


def test_manifest_diff_identical():
    m = {"a.pdf": "1", "b.pdf": "2"}
    diff = discovery.diff_manifest(dict(m), dict(m))
    assert diff.identical
    assert diff.describe() == "identical"


def test_missing_source_raises(tmp_path):
    import pytest

    with pytest.raises(FileNotFoundError):
        discovery.discover(tmp_path / "does_not_exist")
