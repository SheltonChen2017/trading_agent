"""Redirect synthetic caller scratch without changing the pinned caller."""

from types import SimpleNamespace


def redirect_runtime(monkeypatch, caller, tmp_path, *prefixes):
    original_mkdtemp = caller.tempfile.mkdtemp
    support = tmp_path / "runtime"
    support.mkdir()

    def synthetic_runtime(*, dir, prefix: str):
        assert dir == caller.ROOT / ".pytest_cache" and prefix in prefixes
        return original_mkdtemp(dir=support, prefix=prefix)

    monkeypatch.setattr(caller, "tempfile", SimpleNamespace(mkdtemp=synthetic_runtime))
