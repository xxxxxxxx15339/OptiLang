#!/usr/bin/env python3
"""OptiLang web demo.

A tiny local web server (Python standard library only) that:
  1. sends a problem written in natural language to an LLM through OpenRouter,
  2. shows the generated OptiLang program so the user can review and edit it,
  3. compiles and solves it with the real optilang binary, phase by phase.

Run from the repository root:
    python3 web/server.py
then open http://localhost:8000
"""

import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent
REPO_DIR = WEB_DIR.parent


# ---------------------------------------------------------------- settings

def load_env_file(path):
    """Read KEY=VALUE lines from web/.env (keeps the API key out of git)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file(WEB_DIR / ".env")

API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
MODEL = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-sonnet-5")
MOCK_LLM = os.environ.get("OPTILANG_MOCK_LLM") == "1"
PORT = int(os.environ.get("PORT", "8000"))
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
SYSTEM_PROMPT = (WEB_DIR / "system_prompt.md").read_text(encoding="utf-8")


def find_compiler():
    configured = os.environ.get("OPTILANG_BIN")
    candidates = [Path(configured)] if configured else []
    candidates += [
        REPO_DIR / "build" / "cmake" / "optilang",
        REPO_DIR / "build" / "optilang",
        REPO_DIR / "build" / "cmake" / "optilang.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


COMPILER = find_compiler()


# ---------------------------------------------------------------- LLM

def call_llm(messages):
    if MOCK_LLM:
        return "```optilang\n" + (WEB_DIR / "mock_output.opt").read_text(encoding="utf-8") + "```"
    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set. Put it in web/.env (see web/.env.example).")

    body = json.dumps({"model": MODEL, "messages": messages, "temperature": 0}).encode("utf-8")
    request = urllib.request.Request(
        OPENROUTER_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "X-Title": "OptiLang demo",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"OpenRouter returned HTTP {error.code}: {detail}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not reach OpenRouter: {error.reason}") from None

    if "error" in data:
        raise RuntimeError(f"OpenRouter error: {data['error']}")
    return data["choices"][0]["message"]["content"]


def extract_code(reply):
    """Take the program out of a ```optilang ... ``` block (or the whole reply)."""
    match = re.search(r"```[a-zA-Z]*\s*\n(.*?)```", reply, re.DOTALL)
    code = match.group(1) if match else reply
    return code.strip() + "\n"


def generate(problem):
    reply = call_llm([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": problem},
    ])
    return extract_code(reply)


def repair(problem, code, error):
    reply = call_llm([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": problem},
        {"role": "assistant", "content": "```optilang\n" + code + "```"},
        {"role": "user", "content":
            "The OptiLang compiler rejected this program with:\n\n" + error +
            "\n\nReturn the corrected complete program. If the problem cannot be expressed "
            "in OptiLang, keep the program as close as possible to the exercise and explain "
            "why in a # comment at the top."},
    ])
    return extract_code(reply)


# ---------------------------------------------------------------- compiler

STAGES = [
    ("lexer", "Lexer (Flex)", "Splits the text into tokens: keywords, names, numbers, operators."),
    ("parser", "Parser (Bison) and AST", "Checks the grammar and builds the syntax tree."),
    ("symtab", "Symbol table", "Registers every name and computes the parameter values."),
    ("semantic", "Semantic analysis", "Checks every name is declared and every expression is linear."),
    ("ir", "Linear IR", "Rewrites each constraint as a row: sum of a·x  ≤ / ≥ / =  b."),
    ("solver", "GLPK solver", "Simplex for real variables, branch-and-cut when there are int variables."),
]


def compile_program(code):
    if not COMPILER:
        raise RuntimeError("optilang binary not found. Build it first (see web/README.md) or set OPTILANG_BIN.")

    with tempfile.NamedTemporaryFile("w", suffix=".opt", delete=False, encoding="utf-8") as handle:
        handle.write(code)
        path = handle.name
    try:
        run = subprocess.run([COMPILER, path], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return {"exitCode": None, "stdout": "", "stderr": "The compiler took more than 30 seconds.",
                "stages": [], "error": {"message": "Timeout after 30 seconds."}, "solution": None}
    finally:
        os.unlink(path)

    out, err, exit_code = run.stdout, run.stderr, run.returncode
    reached = {n: f"[{n}/5]" in out for n in range(1, 6)}

    # Which phase is the first one that did not finish?
    if not reached[1]:
        failed = "lexer" if "Lexical error" in err else "parser"
    elif not reached[2]:
        failed = "symtab"
    elif not reached[3]:
        failed = "semantic"
    elif not reached[4]:
        failed = "ir"
    elif reached[5] and exit_code != 0:
        failed = "solver"
    else:
        failed = None

    stages = []
    passed = True
    for key, name, explain in STAGES:
        if key == failed:
            status = "warn" if (key == "solver" and exit_code == 2) else "fail"
            passed = False
        elif not passed:
            status = "skip"
        elif key == "solver" and not reached[5]:
            status = "skip"
        else:
            status = "ok"
        stages.append({"key": key, "name": name, "explain": explain, "status": status})

    error = None
    if failed and failed != "solver":
        lines = [l for l in err.splitlines() if l.strip() and l.strip() != "Parsing failed!"]
        message = lines[0].strip() if lines else (err.strip() or "Compilation failed.")
        message = re.sub(r"^Semantic error:\s*", "", message)
        error = {"message": message, "all": "\n".join(lines)}
        position = re.search(r"at (\d+):(\d+)", message)
        if position:
            line, column = int(position.group(1)), int(position.group(2))
            source_lines = code.split("\n")
            error.update({"line": line, "column": column,
                          "sourceLine": source_lines[line - 1] if 0 < line <= len(source_lines) else ""})

    solution = None
    if reached[5]:
        method = re.search(r"Method:\s*(\S+)", out)
        status = re.search(r"Status:\s*(\S+)", out)
        tail = out.split("===== GLPK Solution =====", 1)[-1]
        values = re.findall(r"^(\w+)\s*=\s*(\S+)\s*$", tail, re.MULTILINE)
        solution = {"method": method.group(1) if method else "?",
                    "status": status.group(1) if status else "?",
                    "values": values}

    return {"exitCode": exit_code, "stdout": out, "stderr": err,
            "stages": stages, "error": error, "solution": solution}


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("  " + fmt % args)

    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = (WEB_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/info":
            self.send_json(200, {"model": "mock (no API call)" if MOCK_LLM else MODEL,
                                 "hasKey": bool(API_KEY) or MOCK_LLM,
                                 "compiler": COMPILER})
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/generate":
                self.send_json(200, {"code": generate(data.get("problem", ""))})
            elif self.path == "/api/repair":
                self.send_json(200, {"code": repair(data.get("problem", ""), data.get("code", ""),
                                                    data.get("error", ""))})
            elif self.path == "/api/compile":
                self.send_json(200, compile_program(data.get("code", "")))
            else:
                self.send_json(404, {"error": "Not found"})
        except Exception as error:  # shown to the user in the page
            self.send_json(500, {"error": str(error)})


if __name__ == "__main__":
    print(f"OptiLang demo on http://localhost:{PORT}")
    print(f"  model:    {'mock (no API call)' if MOCK_LLM else MODEL}")
    print(f"  API key:  {'set' if API_KEY else 'MISSING (put it in web/.env)'}")
    print(f"  compiler: {COMPILER or 'NOT FOUND (build the project first)'}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
