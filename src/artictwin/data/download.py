"""Download openDD archives and verify them against recorded checksums."""

import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

import yaml

from artictwin.data.paths import CONFIGS, RAW


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url: str, target: Path, expected: str) -> bool:
    """Download url to target unless a verified copy exists. Returns True if it downloaded."""
    if target.exists() and sha256(target) == expected:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(target.suffix + ".part")
    with urllib.request.urlopen(url, timeout=60) as response, part.open("wb") as f:
        shutil.copyfileobj(response, f, 1 << 20)
    actual = sha256(part)
    if actual != expected:
        part.unlink()
        raise ValueError(f"Checksum mismatch for {url}: expected {expected}, got {actual}")
    part.replace(target)
    return True


def extract(archive: Path, folder: Path) -> None:
    """Extract an archive once; a marker file shows that extraction finished."""
    marker = folder / ".extracted"
    if marker.exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(folder)
    marker.touch()


def run() -> None:
    config = yaml.safe_load((CONFIGS / "opendd.yaml").read_text(encoding="utf-8"))
    for name, checksum in config["archives"].items():
        file = f"opendd_v3-{name}.zip"
        downloaded = fetch(f"{config['base_url']}/{file}", RAW / file, checksum)
        extract(RAW / file, RAW / name)
        print(f"{name}: {'downloaded' if downloaded else 'already present'}, checksum verified")
