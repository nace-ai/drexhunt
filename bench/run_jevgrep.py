"""jevgrep (github.com/dzhng/jevgrep) over one question set, as its README runs it: `jg "question" root` with its
defaults, `@dzhng/jevgrep` 0.8.5 from npm, on `typesafe/jev-1.13` through OpenRouter (key from OPENROUTER_API_KEY).

    python3 bench/run_jevgrep.py swe-verified|csb [--jobs 4] [--limit N] [--only ID ...]

Needs Node 22 or later and npm; jg is installed under <work>/tools/jevgrep the first time. jg reports no usage, so it
is pointed (`jg auth --provider custom`) at a pass-through on 127.0.0.1 that forwards each request to OpenRouter
unchanged and keeps the usage block of each answer: tokens, and the cost as OpenRouter billed it. Each of the --jobs
workers has its own jg configuration and its own path on the pass-through, so questions can run side by side, and
runs of both sets at once, and still be priced one by one. Each question starts with an empty jg cache, as a first
search does: a cache kept across questions answers asks of the same files from earlier searches, which would make a
search cost less than it does. A request the pass-through could not deliver (the network) makes the question an
error, asked once more on the next run.

One JSON line a question to <work>/results/<set>/jevgrep.jsonl:

    {id, attempt, exit, issues, files, places: [[path, start, end, null], ...], requests, in_tokens, out_tokens,
     usd, secs}

files are the list jg prints first, in its order, and places its source blocks, in order: the lines it chose to hand
over. Its "Declaration locations" section lists every declaration of a returned file, so it is not counted. issues
are the `Issue:` lines jg prints, by kind, such as resource_limit (it stopped at a limit) or source_inspection_limit
(a file over 1 MB it would not read). jg exits 2 when a search ends incomplete for a reason other than a resource
limit. What it printed is kept and scored either way.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from common import FILES_KEPT, PLACES_KEPT, QUESTION_CHARS, WORK, Rows, checkout, parser, tool

VERSION, MODEL = "0.8.5", "typesafe/jev-1.13"
UPSTREAM = "https://openrouter.ai/api/v1"
TOOLS = WORK / "tools" / "jevgrep"
JG = TOOLS / "node_modules" / ".bin" / "jg"
TIMEOUT_S = 1200
FILE_LINE = re.compile(r'^- ("(?:[^"\\]|\\.)*") — ')
BLOCK = re.compile(r'^Source block ("(?:[^"\\]|\\.)*") lines (\d+)-(\d+):$')
ISSUE = re.compile(r'^Issue: ("(?:[^"\\]|\\.)*"): (\d+)$')
usage: dict[str, list[dict]] = {}  # a worker's requests for the question it is on
lock = threading.Lock()


class Pass(BaseHTTPRequestHandler):
    """POST /<worker>/systemone, forwarded to OpenRouter as it came; the answer goes back as it came."""

    def do_POST(self) -> None:
        worker, _, path = self.path.lstrip("/").partition("/")
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        keep = {k: v for k, v in self.headers.items() if k.lower() in ("authorization", "content-type", "user-agent")}
        req = urllib.request.Request(f"{UPSTREAM}/{path}", data=body, headers=keep, method="POST")
        lost = False
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                status, data, ctype = r.status, r.read(), r.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as e:
            status, data, ctype = e.code, e.read(), e.headers.get("Content-Type", "application/json")
        except OSError as e:  # not delivered: jg sees a gateway error, and the question is asked again
            status, data, ctype = 502, json.dumps({"error": f"pass-through: {e}"}).encode(), "application/json"
            lost = True
        try:
            used = json.loads(data).get("usage") or {}
        except (ValueError, AttributeError):
            used = {}
        with lock:
            usage.setdefault(worker, []).append({"status": status, "lost": lost} | used)
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: object) -> None:
        pass


def install() -> None:
    have = subprocess.run([JG, "--version"], capture_output=True, text=True).stdout.strip() if JG.exists() else ""
    if have != VERSION:
        TOOLS.mkdir(parents=True, exist_ok=True)
        subprocess.run([tool("npm"), "install", "--silent", "--no-fund", "--no-audit", "--prefix", TOOLS,
                        f"@dzhng/jevgrep@{VERSION}"], check=True)  # fmt: skip


def env_of(run: Path, worker: str, cache: str) -> dict[str, str]:
    return os.environ | {"XDG_CONFIG_HOME": str(run / worker), "XDG_CACHE_HOME": cache}


def parse(out: str) -> tuple[list[str], list[list], dict[str, int]]:
    head, _, rest = out.partition("End file list.")
    files = [json.loads(m.group(1)) for line in head.splitlines() if (m := FILE_LINE.match(line))]
    issues = {json.loads(m.group(1)): int(m.group(2)) for line in head.splitlines() if (m := ISSUE.match(line))}
    body = rest.split("\nDeclaration locations:", 1)[0]
    places = [[json.loads(m.group(1)), int(m.group(2)), int(m.group(3)), None]
              for line in body.splitlines() if (m := BLOCK.match(line))]  # fmt: skip
    return list(dict.fromkeys(files))[:FILES_KEPT], places[:PLACES_KEPT], issues


def main() -> None:
    ap = parser("jevgrep")
    ap.add_argument("--jobs", type=int, default=1, help="questions at once (default: %(default)s)")
    a = ap.parse_args()
    key = os.environ.get("OPENROUTER_API_KEY") or ap.error("set OPENROUTER_API_KEY")
    rows = Rows(a, "jevgrep")
    install()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Pass)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    run = Path(tempfile.mkdtemp(prefix="run-", dir=TOOLS))  # this run's own jg configurations
    workers = [f"w{n}" for n in range(a.jobs)]
    for w in workers:
        base = f"http://127.0.0.1:{server.server_port}/{w}"
        subprocess.run([JG, "auth", "--provider", "custom", "--base-url", base, "--model", MODEL, "--stdin"],
                       input=key, env=env_of(run, w, str(run / "auth-cache")), capture_output=True, text=True,
                       check=True)  # fmt: skip
    free = list(workers)

    def one(q: dict) -> None:
        with lock:
            w = free.pop()
            usage[w] = []
        row = rows.row(q) | {"version": VERSION}
        t = time.perf_counter()
        try:
            text, root = q["text"][:QUESTION_CHARS], checkout(a.set, q)
            with tempfile.TemporaryDirectory(dir=run) as cache:
                done = subprocess.run([JG, text, root], env=env_of(run, w, cache), capture_output=True, text=True,
                                      timeout=TIMEOUT_S)  # fmt: skip
            row["exit"] = done.returncode
            row["files"], row["places"], row["issues"] = parse(done.stdout)
            if done.returncode not in (0, 2) or (done.returncode and not row["files"]):
                row["error"] = f"exit {done.returncode}: {(done.stderr or done.stdout)[-300:]}"
        except subprocess.TimeoutExpired:
            row["error"] = f"timeout after {TIMEOUT_S} s"
        row["secs"] = round(time.perf_counter() - t, 1)
        with lock:
            used = usage.pop(w, [])
            free.append(w)
        if any(u["lost"] for u in used):
            row["error"] = "a request was not delivered (network)"
        row |= {"requests": len(used), "failed_requests": sum(u["status"] != 200 for u in used),
                "in_tokens": sum(u.get("input_tokens", 0) for u in used),
                "out_tokens": sum(u.get("output_tokens", 0) for u in used),
                "usd": round(sum(u.get("cost", 0.0) for u in used), 6)}  # fmt: skip
        with lock:
            note = f"exit {row.get('exit')} {row['requests']:4d} req {row['in_tokens'] / 1e6:4.1f}M ${row['usd']:.3f}"
            rows.write(q, row, note)

    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(one, rows.todo))
    server.shutdown()
    shutil.rmtree(run, ignore_errors=True)
    rows.finish()


if __name__ == "__main__":
    main()
