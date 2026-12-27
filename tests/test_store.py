"""The persisted timeline file (plugin-data/version-usage/timeline.json)."""

import json
import tempfile
from pathlib import Path

import pytest

from version_usage.store import load_entries, read_json, save_entries, write_json
from version_usage.timeline import VersionEntry


def test_saved_entries_load_back(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "timeline.json"
    entries = [
        VersionEntry("v0.23.4", "ccc3333", 1795700000.0),
        VersionEntry("v0.24.0", "aaa111", 1796200000.0),
    ]

    save_entries(path, entries)

    assert load_entries(path) == entries


def test_saving_replaces_the_file_without_leaving_temporary_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The new file is written beside the old one: from another disk it could not replace it.
    monkeypatch.setattr(tempfile, "tempdir", "/another/disk")
    path = tmp_path / "timeline.json"
    save_entries(path, [VersionEntry("v1", "a", 1.0)])

    save_entries(path, [VersionEntry("v2", "b", 2.0)])

    assert load_entries(path) == [VersionEntry("v2", "b", 2.0)]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["timeline.json"]


def test_a_missing_or_corrupt_file_reads_as_empty(tmp_path: Path) -> None:
    corrupt = tmp_path / "timeline.json"
    corrupt.write_text("{not json")

    assert load_entries(tmp_path / "absent.json") == []
    assert load_entries(corrupt) == []


def test_read_json_gives_the_saved_value_and_nothing_for_a_missing_or_corrupt_file(
    tmp_path: Path,
) -> None:
    saved, corrupt = tmp_path / "saved.json", tmp_path / "corrupt.json"
    write_json(saved, {"state": "running"})
    corrupt.write_bytes(b'{"state": "\xff"}')

    assert read_json(saved) == {"state": "running"}
    assert read_json(corrupt) is None
    assert read_json(tmp_path / "absent.json") is None


def test_a_value_that_is_no_json_leaves_the_saved_file_as_it_was(tmp_path: Path) -> None:
    path = tmp_path / "job.json"
    write_json(path, {"done": 1})

    with pytest.raises(TypeError):
        write_json(path, {"done": object()})

    assert read_json(path) == {"done": 1}
    assert [p.name for p in tmp_path.iterdir()] == ["job.json"]


def test_write_json_replaces_the_file_atomically(tmp_path: Path) -> None:
    path = tmp_path / "lab" / "job.json"

    write_json(path, {"state": "running", "done": 1})
    write_json(path, {"state": "finished", "done": 6})

    assert json.loads(path.read_text()) == {"state": "finished", "done": 6}
    assert sorted(p.name for p in path.parent.iterdir()) == ["job.json"]
