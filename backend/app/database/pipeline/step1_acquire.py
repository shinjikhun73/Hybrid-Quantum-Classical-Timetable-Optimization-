"""Step 1 - Acquire: get the raw UniTime files and prove they are the expected, unmodified ones.

Raw files are kept exactly as downloaded (zip) in data/unitime/raw/ and are never edited.
A SHA-256 checksum guards against a corrupted or silently changed download.
"""
from __future__ import annotations

import hashlib
import urllib.request

from backend.app.database.pipeline.common import StepLog
from backend.app.database.pipeline.config import RAW_DIR, SOURCES


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(log: StepLog, download: bool = True) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for source in SOURCES:
        if not source.path.exists():
            if not download:
                raise FileNotFoundError(f"Missing raw file {source.path}. Download {source.url} or run with --download.")
            log.note(f"Downloading {source.url}")
            with urllib.request.urlopen(source.url, timeout=60) as response:
                data = response.read()
            if sha256(data) != source.sha256:
                raise ValueError(f"Checksum mismatch for {source.url}; the file was not saved.")
            source.path.write_bytes(data)
        data = source.path.read_bytes()
        digest = sha256(data)
        if digest != source.sha256:
            raise ValueError(f"{source.path.name}: SHA-256 {digest} does not match the expected {source.sha256}.")
        log.note(f"{source.path.name} ({source.name}): {len(data):,} bytes, SHA-256 verified")
