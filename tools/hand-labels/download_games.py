"""Download and verify the real-game month for the hand labels (ADR 0009, test set 2): February 2013.

Lichess open database, CC0. Writes the compressed file and the decompressed PGN into --dir (git-ignored:
tools/hand-labels/cache/). Fails, and deletes the download, if the size or the SHA-256 differs from the
values Lichess publishes in https://database.lichess.org/standard/sha256sums.txt.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

import zstandard

MONTH = "2013-02"
NAME = f"lichess_db_standard_rated_{MONTH}.pgn.zst"
URL = f"https://database.lichess.org/standard/{NAME}"
SIZE = 18_151_480
SHA256 = "c136acdf343293c45252906fee91e3b561fb26a936979f52dbe04bb649a2fd86"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, required=True)
    args = parser.parse_args()
    args.dir.mkdir(parents=True, exist_ok=True)
    compressed = args.dir / NAME
    pgn = args.dir / NAME.removesuffix(".zst")
    if not compressed.exists():
        partial = compressed.with_suffix(".zst.part")
        print(f"Downloading {URL} ...", flush=True)
        urllib.request.urlretrieve(URL, partial)
        partial.rename(compressed)
    size, digest = compressed.stat().st_size, sha256_of(compressed)
    if size != SIZE or digest != SHA256:
        compressed.unlink()
        print(f"MISMATCH: got {size} bytes, SHA-256 {digest}; expected {SIZE}, {SHA256}. Deleted the file.",
              file=sys.stderr)
        return 1
    print(f"Verified {compressed.name}: {size} bytes, SHA-256 {digest}")
    if not pgn.exists():
        with compressed.open("rb") as src, pgn.with_suffix(".pgn.part").open("wb") as dst:
            zstandard.ZstdDecompressor().copy_stream(src, dst)
        pgn.with_suffix(".pgn.part").rename(pgn)
    print(f"Decompressed {pgn.name}: {pgn.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
