"""Download and verify the Lichess puzzle database (CC0) for the detector evaluation (ADR 0009).

Writes the compressed file and the decompressed CSV into --dir (git-ignored: tools/detector-eval/cache/).
Fails, and keeps nothing it cannot verify, if the size or the SHA-256 differs from the pinned values: a new
monthly export of the database gets new values, set on purpose in this script and in the README.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

import zstandard

URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"
SIZE = 311_006_374
SHA256 = "5ca83388981ff2f480ebc2e18f532bef820ec89312ec0583cd5c19a9d52ef12a"
NAME = "lichess_db_puzzle.csv.zst"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, required=True, help="where to put the files (git-ignored)")
    args = parser.parse_args()
    args.dir.mkdir(parents=True, exist_ok=True)
    compressed = args.dir / NAME
    csv_path = args.dir / NAME.removesuffix(".zst")

    if not compressed.exists():
        partial = compressed.with_suffix(".zst.part")
        print(f"Downloading {URL} ...", flush=True)
        urllib.request.urlretrieve(URL, partial)
        partial.rename(compressed)
    size = compressed.stat().st_size
    digest = sha256_of(compressed)
    if size != SIZE or digest != SHA256:
        compressed.unlink()
        print(f"MISMATCH: got {size} bytes, SHA-256 {digest}; expected {SIZE} bytes, {SHA256}. "
              "Deleted the file. A new export needs new pinned values (README).", file=sys.stderr)
        return 1
    print(f"Verified {compressed.name}: {size} bytes, SHA-256 {digest}")

    if not csv_path.exists():
        with compressed.open("rb") as src, csv_path.with_suffix(".csv.part").open("wb") as dst:
            zstandard.ZstdDecompressor().copy_stream(src, dst)
        csv_path.with_suffix(".csv.part").rename(csv_path)
    with csv_path.open("rb") as f:
        puzzles = sum(1 for _ in f) - 1
    print(f"Decompressed {csv_path.name}: {puzzles} puzzles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
