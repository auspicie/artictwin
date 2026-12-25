import hashlib

import pytest

from artictwin.data.download import fetch


def test_fetch_downloads_once_then_reuses_the_file(tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(b"trajectories")
    checksum = hashlib.sha256(b"trajectories").hexdigest()
    target = tmp_path / "raw" / "copy.bin"

    assert fetch(source.as_uri(), target, checksum) is True
    source.unlink()
    assert fetch("file:///does-not-exist", target, checksum) is False


def test_fetch_rejects_a_corrupt_download(tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(b"corrupt")
    target = tmp_path / "copy.bin"

    with pytest.raises(ValueError, match="Checksum mismatch"):
        fetch(source.as_uri(), target, "0" * 64)
    assert list(tmp_path.iterdir()) == [source]
