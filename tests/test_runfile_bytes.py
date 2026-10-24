"""``write_bytes``: whole or not at all, never through a name an attacker can guess."""

import os
import stat

import pytest

from valor.runfile import write_bytes


def test_a_link_at_the_old_temporary_name_is_not_followed(tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("mine", encoding="utf-8")
    (tmp_path / "n.pdf.tmp").symlink_to(victim)
    write_bytes(tmp_path / "n.pdf", b"%PDF")
    assert victim.read_text(encoding="utf-8") == "mine" and (tmp_path / "n.pdf").read_bytes() == b"%PDF"


def test_a_failed_replace_leaves_the_old_file_and_no_temporary(tmp_path, monkeypatch):
    target = tmp_path / "n.pdf"
    target.write_bytes(b"old")

    def refuse(src, dst):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", refuse)
    with pytest.raises(OSError):
        write_bytes(target, b"new")
    assert target.read_bytes() == b"old" and sorted(p.name for p in tmp_path.iterdir()) == ["n.pdf"]


def test_the_temporary_is_in_the_same_folder_and_the_mode_follows_the_target(tmp_path):
    seen = []
    real = os.replace
    os.replace = lambda s, d: (seen.append(s), real(s, d))[1]
    try:
        target = tmp_path / "n.pdf"
        write_bytes(target, b"1")
        mask = os.umask(0)
        os.umask(mask)
        assert stat.S_IMODE(target.stat().st_mode) == 0o666 & ~mask
        target.chmod(0o640)
        write_bytes(target, b"2")
    finally:
        os.replace = real
    assert stat.S_IMODE(target.stat().st_mode) == 0o640 and target.read_bytes() == b"2"
    assert all(os.path.dirname(s) == str(tmp_path) for s in seen) and len(set(seen)) == 2
