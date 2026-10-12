import pytest

from kenya_lakehouse.common.fs import staged_dir


def test_publishes_on_success(tmp_path):  # type: ignore[no-untyped-def]
    final = tmp_path / "run"
    with staged_dir(final) as tmp:
        (tmp / "a.txt").write_text("x")
    assert (final / "a.txt").read_text() == "x"
    assert [p.name for p in tmp_path.iterdir()] == ["run"]  # no temp leftovers


def test_failure_leaves_nothing(tmp_path):  # type: ignore[no-untyped-def]
    final = tmp_path / "run"
    with pytest.raises(RuntimeError), staged_dir(final) as tmp:
        (tmp / "a.txt").write_text("x")
        raise RuntimeError("boom")
    assert list(tmp_path.iterdir()) == []
