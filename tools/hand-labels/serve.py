"""The local helper of the blind labelling page (ADR 0009, "Labelling protocol"). Offline, 127.0.0.1 only.

Serves the page (page/), the blind positions file, and four small endpoints:
- GET  /api/positions: the blind file (position, move, order; nothing else);
- GET  /api/progress and PUT /api/progress: the labels so far, saved after every answer;
- POST /api/move: plays a move on the try-out board with python-chess, so the page needs no chess library;
- POST /api/export: writes the label file in ADR 0009's format.

It never reads the verdicts file. It makes no network calls.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import chess

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lablib import SET, validate  # noqa: E402

PAGE = HERE / "page"
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


def write_atomically(path: Path, text: str) -> None:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        tmp.write(text)
    Path(tmp.name).replace(path)


def make_handler(positions_file: Path, progress_file: Path, export_file: Path, labeller_id: str):
    positions = json.loads(positions_file.read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in positions["positions"]}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # quiet
            pass

        def send(self, status: int, body: bytes, content_type: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def json_body(self) -> dict:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")

        def do_GET(self) -> None:
            if self.path in STATIC:
                name, content_type = STATIC[self.path]
                self.send(200, (PAGE / name).read_bytes(), content_type)
            elif self.path == "/api/positions":
                self.send(200, positions_file.read_bytes())
            elif self.path == "/api/progress":
                body = progress_file.read_bytes() if progress_file.exists() else b'{"labels": {}}'
                self.send(200, body)
            else:
                self.send(404, b'{"error": "not found"}')

        def do_PUT(self) -> None:
            if self.path != "/api/progress":
                self.send(404, b'{"error": "not found"}')
                return
            body = self.json_body()
            write_atomically(progress_file, json.dumps(body, indent=1) + "\n")
            self.send(200, b'{"saved": true}')

        def do_POST(self) -> None:
            if self.path == "/api/move":
                body = self.json_body()
                board = chess.Board(body["fen"])
                try:
                    move = board.parse_uci(body["uci"])
                except ValueError:
                    # A pawn reaching the last rank without a piece: promote to a queen.
                    try:
                        move = board.parse_uci(body["uci"] + "q")
                    except ValueError:
                        self.send(200, json.dumps({"legal": False}).encode())
                        return
                san = board.san(move)
                board.push(move)
                self.send(200, json.dumps({"legal": True, "fen": board.fen(), "san": san}).encode())
            elif self.path == "/api/export":
                progress = json.loads(progress_file.read_text(encoding="utf-8")) if progress_file.exists() else {}
                labels = progress.get("labels", {})
                out = {"set": SET, "seed": positions["orderSeed"], "positions": []}
                for pid, label in sorted(labels.items(), key=lambda kv: by_id[kv[0]]["order"]):
                    p = by_id[pid]
                    out["positions"].append({"id": pid, "fen": p["fen"], "moveUci": p["moveUci"], "label": {
                        "labeller": {"type": "human", "id": labeller_id}, "answers": label["answers"],
                        "reasons": label.get("reasons", {}), "note": label.get("note", ""), "order": p["order"],
                        "labelledAt": label["labelledAt"]}})
                errors = validate(out)
                if errors:
                    self.send(HTTPStatus.UNPROCESSABLE_ENTITY, json.dumps({"errors": errors[:20]}).encode())
                    return
                write_atomically(export_file, json.dumps(out, indent=1, ensure_ascii=False) + "\n")
                self.send(200, json.dumps({"written": str(export_file), "labels": len(out["positions"]),
                                           "of": len(by_id)}).encode())
            else:
                self.send(404, b'{"error": "not found"}')

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--positions", type=Path, required=True, help="the blind positions file")
    parser.add_argument("--progress", type=Path, required=True, help="where every answer is saved")
    parser.add_argument("--export", type=Path, required=True, help="the label file written by Export")
    parser.add_argument("--labeller", default="gergo")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port),
                                 make_handler(args.positions, args.progress, args.export, args.labeller))
    print(f"Labelling page on http://127.0.0.1:{args.port}/ (Ctrl+C to stop; every answer is saved)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
