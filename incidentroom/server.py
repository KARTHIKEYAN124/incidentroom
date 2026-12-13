"""Local-only dashboard. Build web/ before starting."""
import argparse
import base64
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
import json
import mimetypes
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from urllib.parse import urlsplit

from incidentroom import workspace as ws

DIST = (Path(__file__).resolve().parents[1] / "web/dist").resolve()
API_LOCK = Lock()


def dispatch(db, body):
    command = body["command"]
    if command == "list":
        cases = []
        for (raw,) in db.execute("SELECT state FROM cases ORDER BY rowid DESC"):
            state = json.loads(raw)
            first = next((e for e in state["events"] if e["id"] in set(state["timeline"][:1])),
                         state["events"][0])
            cases.append(dict(id=state["id"], status=state["status"], service=first["service"],
                              date=first["timestamp"][:10]))
        return cases
    if command == "import":
        with TemporaryDirectory() as directory:
            path = Path(directory) / "upload.log"
            if body.get("sample"):
                path = Path(__file__).resolve().parents[1] / "examples/dashboard.log"
            else:
                path.write_bytes(base64.b64decode(body["file"], validate=True))
            return ws.import_case(db, path, body.get("start"), body.get("end"),
                                  body.get("offset"), True, body.get("dependencies"))
    case = body["case"]
    if command in ("show", "export"):
        state = ws.load(db, case)
        return state if command == "show" else ws.export_report(state)
    if command not in ("review", "note", "investigate"):
        raise ValueError("Invalid command")
    note = body.get("note", "").strip()
    if command != "investigate" and not 1 <= len(note) <= 2000:
        raise ValueError("Enter a note of 1 to 2000 characters")
    action = body.get("action")
    if command == "review" and action not in ("accept", "reject", "revise", "false-alert"):
        raise ValueError("Invalid review action")
    args = SimpleNamespace(command=command, case=case, line=body.get("line"), note=note,
                           action=action, evidence=body.get("evidence", []), hypothesis=body.get("hypothesis"))
    return ws.run(db, args)


class Handler(BaseHTTPRequestHandler):
    def send(self, data, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def valid(self):
        host = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == host and self.headers.get("Origin", "http://" + host) == "http://" + host

    def do_GET(self):
        name = urlsplit(self.path).path.lstrip("/") or "index.html"
        file = (DIST / name).resolve()
        if not self.valid() or not file.is_relative_to(DIST) or not file.is_file():
            return self.send_error(404)
        self.send(file.read_bytes(), "text/javascript" if file.suffix == ".js" else
                  mimetypes.guess_type(file)[0] or "application/octet-stream")

    def do_POST(self):
        if not self.valid() or self.path != "/api" or self.headers.get_content_type() != "application/json":
            return self.send_error(403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 15 * 1024 * 1024:
                raise ValueError("Request exceeds limit")
            body = json.loads(self.rfile.read(length))
            with API_LOCK, closing(ws.open_workspace(self.server.database)) as db:
                result = dispatch(db, body)
            self.send(json.dumps(result).encode())
        except (ValueError, KeyError, TypeError, AttributeError, OSError, sqlite3.Error,
                ImportError, RuntimeError, OverflowError) as error:
            self.send(json.dumps({"error": str(error)}).encode(), status=400)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="incidentroom.sqlite3")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not (DIST / "index.html").exists():
        parser.error("Build the dashboard with npm --prefix web run build")
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.database = args.db
        print(f"http://127.0.0.1:{args.port}", flush=True)
        server.serve_forever()
