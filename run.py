#!/usr/bin/env python3
"""Build the C++ engine if possible, serve the browser app, and open it."""
from __future__ import annotations

import argparse
import ctypes
import json
import mimetypes
import os
import shutil
import platform
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from latest_updates import check_latest_updates, format_latest_updates

ROOT = Path(__file__).resolve().parent
ENGINE_SOURCE = ROOT / "engine" / "main.cpp"
WEB_DIR = ROOT / "web"
CATALOG_PATH = ROOT / "data" / "catalog.json"


def writable_build_dir() -> Path:
    candidates = [ROOT / ".build"]
    if os.name == "nt":
        candidates.append(
            Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
            / "DataStructuresVisualLearning" / "build"
        )
    else:
        candidates.append(
            Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
            / "DataStructuresVisualLearning" / "build"
        )
    candidates.append(Path(tempfile.gettempdir()) / "DataStructuresVisualLearning" / "build")
    last_error: OSError | None = None
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write-test"
            probe.write_text("ok", encoding="ascii")
            probe.unlink()
            return candidate
        except OSError as exc:
            last_error = exc
    raise RuntimeError(f"No writable user build directory is available: {last_error}")


try:
    BUILD_DIR = writable_build_dir()
except RuntimeError as exc:
    print(f"Build-directory warning: {exc}", file=sys.stderr)
    BUILD_DIR = Path(tempfile.gettempdir()) / "DataStructuresVisualLearning"


def load_catalog() -> dict[str, Any]:
    try:
        value = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not load catalog: {exc}") from exc
    seen: set[str] = set()
    for group in value.get("groups", []):
        for item in group.get("items", []):
            if not item.get("id") or item["id"] in seen:
                raise RuntimeError(f"Invalid or duplicate structure ID: {item.get('id')!r}")
            if not item.get("operations"):
                raise RuntimeError(f"Structure {item['id']} has no operations")
            seen.add(item["id"])
    if not seen:
        raise RuntimeError("Catalog contains no structures")
    return value


CATALOG = load_catalog()
STRUCTURES = {
    item["id"]: item
    for group in CATALOG["groups"]
    for item in group["items"]
}


def engine_path() -> Path:
    name = "dsvl_engine.exe" if os.name == "nt" else "dsvl_engine"
    return BUILD_DIR / name


def compiler_path() -> tuple[str, str] | None:
    for name in ("g++", "clang++", "c++"):
        executable = shutil.which(name)
        if executable:
            return executable, "gnu"
    cl = shutil.which("cl")
    if cl:
        return cl, "msvc"
    return None


def native_is_current() -> bool:
    binary = engine_path()
    return binary.exists() and binary.stat().st_mtime >= ENGINE_SOURCE.stat().st_mtime


def build_native() -> tuple[Path | None, str]:
    if native_is_current():
        return engine_path(), ""
    compiler = compiler_path()
    if not compiler:
        return None, (
            "No C++17 compiler found. The app will use reference Python traces; install "
            "a user-scoped C++ compiler to enable native CPU/RAM measurements."
        )
    executable, family = compiler
    binary = engine_path()
    if family == "msvc":
        command = [
            executable, "/nologo", "/EHsc", "/std:c++17", "/O2",
            str(ENGINE_SOURCE), f"/Fe:{binary}", "Psapi.lib",
        ]
    else:
        command = [
            executable, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic",
            str(ENGINE_SOURCE), "-o", str(binary),
        ]
        if os.name == "nt":
            command.append("-lpsapi")
    result = subprocess.run(command, cwd=BUILD_DIR, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return None, (
            f"C++ build failed (using {executable}):\n"
            f"{result.stdout or result.stderr}"
            "The app will use reference Python traces."
        )
    return binary, ""


def validate_program_sources() -> tuple[bool, list[dict[str, str]]]:
    compiler = compiler_path()
    if not compiler:
        return False, [{"structure": "*", "error": "No C++17 compiler is on PATH."}]
    from programs.catalog import PROGRAMS

    executable, family = compiler
    results: list[dict[str, str]] = []
    with tempfile.TemporaryDirectory(prefix="dsvl-program-check-") as temporary:
        for structure_id, source in PROGRAMS.items():
            source_path = Path(temporary) / f"{structure_id}.cpp"
            source_path.write_text(source, encoding="utf-8")
            if family == "msvc":
                command = [
                    executable, "/nologo", "/EHsc", "/std:c++17", "/W4", "/Zs",
                    str(source_path),
                ]
            else:
                command = [
                    executable, "-std=c++17", "-Wall", "-Wextra", "-Wpedantic",
                    "-fsyntax-only", str(source_path),
                ]
            completed = subprocess.run(
                command, capture_output=True, text=True, check=False, timeout=30,
                cwd=temporary,
            )
            if completed.returncode:
                results.append({
                    "structure": structure_id,
                    "error": (completed.stderr or completed.stdout).strip(),
                })
    return not results, results


def installation_hints() -> list[str]:
    compiler = compiler_path()
    if compiler:
        return [f"C++17 compiler detected: {compiler[0]}"]
    if os.name == "nt":
        return [
            "Native mode is optional; reference mode needs only Python 3.10+.",
            "For native mode, place user-accessible g++, clang++, or an MSVC developer-shell cl.exe on PATH.",
            "The project never installs or elevates a compiler automatically.",
        ]
    if sys.platform.startswith("linux"):
        return [
            "Native mode is optional; reference mode needs only Python 3.10+.",
            "If permitted, install build-essential with the system package manager; otherwise keep reference mode.",
            "For a user-only toolchain, use a portable g++/clang++ and add its bin directory to the current user's PATH.",
        ]
    return [
        "Native mode is optional; reference mode needs only Python 3.10+.",
        "Place a C++17 g++ or clang++ executable on the current user's PATH for native metrics.",
    ]


def process_rss_bytes() -> int:
    if os.name == "nt":
        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        try:
            kernel32 = ctypes.windll.kernel32
            psapi = ctypes.windll.psapi
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            psapi.GetProcessMemoryInfo.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ProcessMemoryCounters),
                ctypes.c_ulong,
            ]
            psapi.GetProcessMemoryInfo.restype = ctypes.c_int
            result = psapi.GetProcessMemoryInfo(
                kernel32.GetCurrentProcess(),
                ctypes.byref(counters),
                counters.cb,
            )
            return int(counters.WorkingSetSize) if result else 0
        except (AttributeError, OSError):
            return 0
    try:
        parts = Path("/proc/self/statm").read_text(encoding="ascii").split()
        return int(parts[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, IndexError, ValueError):
        return 0


def make_step(
    number: int,
    kind: str,
    title: str,
    description: str,
    pseudocode: str,
    state: list[int],
    highlights: list[int],
    counters: dict[str, int],
    started: float,
) -> dict[str, Any]:
    return {
        "step": number,
        "kind": kind,
        "title": title,
        "description": description,
        "pseudocode": pseudocode,
        "state": list(state),
        "highlights": highlights,
        "metrics": {
            "elapsedMs": max(0.001, (time.perf_counter() - started) * 1000),
            "cpuMs": time.process_time() * 1000,
            "rssBytes": process_rss_bytes(),
            "logicalBytes": max(0, len(state) * 8),
            "comparisons": counters["comparisons"],
            "allocations": counters["allocations"],
        },
    }


def reference_trace(payload: dict[str, Any]) -> dict[str, Any]:
    structure = payload["structure"]
    operation = payload["operation"]
    value = payload["value"]
    index = payload["index"]
    state = list(payload["initial"])
    steps: list[dict[str, Any]] = []
    counters = {"comparisons": 0, "allocations": 0}
    started = time.perf_counter()

    def add(kind: str, title: str, description: str, code: str, highlights: list[int] | None = None) -> None:
        steps.append(make_step(
            len(steps) + 1, kind, title, description, code, state, highlights or [],
            counters, started,
        ))

    add("read", "Read current state", "The selected structure is copied into a traceable state.",
        "state = current_elements")
    if structure in {"bfs", "dfs", "graph_list", "graph_matrix"}:
        count = max(4, len(state))
        vertices = list(range(count))
        order = []
        frontier = [max(0, min(value, count - 1))] if count else []
        seen: set[int] = set()
        while frontier:
            current = frontier.pop(0) if operation == "bfs" or structure == "bfs" else frontier.pop()
            if current in seen:
                continue
            counters["comparisons"] += 1
            seen.add(current)
            order.append(current)
            add("visit", f"Visit vertex {current}",
                "Discover the vertex and record it in traversal order.",
                "visit(vertex); mark_seen(vertex)", [current])
            next_vertices = [item for item in ((current + 1) % count, (current + 2) % count) if item not in seen]
            frontier.extend(next_vertices if operation == "bfs" else list(reversed(next_vertices)))
        state = order
        add("complete", "Traversal complete", "Every reachable vertex in the sample graph was visited.",
            "return visited_order", state[:1] if state else [])
    elif structure in {"hash_set", "hash_map", "hash_table", "bloom_filter"}:
        bucket = abs(hash((structure, value))) % 8
        add("hash", f"Hash to bucket {bucket}", "The key maps to a bucket through the hash function.",
            "bucket = hash(key) % bucket_count", [bucket])
        if operation == "search":
            for position, item in enumerate(state):
                counters["comparisons"] += 1
                add("compare", "Probe key", "Compare the requested key with a bucket-chain entry.",
                    "compare(entry.key, target)", [position])
                if item == value:
                    add("found", "Key found", "The matching key is in the selected chain.", "return entry", [position])
                    break
            else:
                add("missing", "Key absent", "No matching key remained after probing the chain.", "return not_found")
        elif operation == "remove":
            if value in state:
                position = state.index(value)
                state.pop(position)
                add("unlink", "Unlink entry", "Remove the key from its collision chain.", "bucket.remove(key)", [position])
            else:
                add("missing", "Key absent", "The key did not exist.", "return not_found")
        else:
            counters["allocations"] += 1
            state.append(value)
            add("insert", "Insert into bucket", "Create an entry and append it to the collision chain.",
                "bucket.append(key, value)", [len(state) - 1, bucket])
    elif structure in {"binary_tree", "bst", "avl", "heap", "trie"}:
        if operation == "remove" and state:
            target = state.index(value) if value in state else 0
            state.pop(target)
            add("unlink", "Detach node", "Reconnect the affected branch after removal.",
                "replace_or_relink(node)", [target])
        elif operation in {"search", "peek"}:
            ordered = sorted(state)
            for item in ordered:
                counters["comparisons"] += 1
                position = ordered.index(item)
                add("compare", "Compare node", "Follow left/right or stop after a key comparison.",
                    "compare(target, node.key)", [position])
                if item == value:
                    add("found", "Node found", "The search reached the requested key.", "return node", [position])
                    break
        elif structure == "heap" and operation == "insert":
            counters["allocations"] += 1
            state.append(value)
            add("insert", "Append leaf", "Preserve the complete-tree shape by appending the node.",
                "heap.append(value)", [len(state) - 1])
            child = len(state) - 1
            while child > 0:
                parent = (child - 1) // 2
                counters["comparisons"] += 1
                add("compare", "Compare with parent",
                    "Check whether the parent still has higher priority than the inserted node.",
                    "if parent <= child: stop", [parent, child])
                if state[parent] <= state[child]:
                    break
                state[parent], state[child] = state[child], state[parent]
                add("bubble", "Swap toward root",
                    "Move the stronger-priority node upward and continue from its parent.",
                    "swap(parent, child); child = parent", [parent, child])
                child = parent
            add("complete", "Restore heap order",
                "The min-heap parent/child invariant now holds.", "return heap")
        else:
            counters["allocations"] += 1
            state.append(value)
            add("insert", "Attach node", "Place the node into the selected branch.",
                "insert(root, key)", [len(state) - 1])
            if structure == "avl" or operation == "balance":
                state.sort()
                add("rotate", "Rebalance tree", "Use a local rotation if the height difference exceeds one.",
                    "rotate(node)", list(range(min(3, len(state)))))
    elif structure == "union_find":
        count = max(6, len(state))
        state = list(range(count))
        add("build", "Initialize disjoint sets", "Each element starts as its own representative.",
            "parent[i] = i")
        left = max(0, min(value, count - 1))
        right = max(0, min(index if index >= 0 else 1, count - 1))
        add("find", "Find representatives", "Follow parent links to identify both roots.",
            "rootA = find(a); rootB = find(b)", [left, right])
        state[right] = left
        add("union", "Join sets", "Point one root at the other; later finds can compress the path.",
            "parent[rootB] = rootA", [left, right])
    elif structure in {"segment_tree", "fenwick_tree"}:
        if operation == "update" and state:
            position = max(0, min(index, len(state) - 1)) if index >= 0 else len(state) - 1
            state[position] = value
            add("update", "Update leaf", "Change the base value and start aggregate propagation.",
                "base[index] = value", [position])
            while position > 0:
                position //= 2
                add("propagate", "Recompute aggregate", "Combine child ranges as the update reaches the root.",
                    "tree[node] = combine(left, right)", [position])
        elif operation == "search":
            for position in range(len(state)):
                counters["comparisons"] += 1
                add("query", "Read covered segment", "Add the selected segment contribution to the aggregate.",
                    "result += segment_value", [position])
        else:
            add("build", "Build aggregate index", "Combine leaves bottom-up into compact range nodes.",
                "build(node, left, right)")
    else:
        if operation in {"search", "peek"}:
            for position, item in enumerate(state):
                counters["comparisons"] += 1
                add("compare", "Compare element", "Compare the current value with the requested value.",
                    "if state[i] == target", [position])
                if item == value:
                    add("found", "Match found", "The target value is present.", "return i", [position])
                    break
            else:
                add("missing", "Value absent", "The complete structure was checked.", "return not_found")
        elif operation in {"remove", "pop", "dequeue", "pop_front", "pop_back"}:
            if state:
                if operation in {"pop", "pop_back"}:
                    position = len(state) - 1
                elif operation == "remove" and index >= 0:
                    position = min(index, len(state) - 1)
                else:
                    position = 0
                add("select", "Select removal point", "Mark the node or slot that will be removed.",
                    "node = state[index]", [position])
                state.pop(position)
                add("complete", "Removal complete", "Shift or relink neighboring storage and reduce the size.",
                    "size--", [min(position, max(0, len(state) - 1))])
            else:
                add("warning", "Underflow", "There is no value to remove.", "if empty: stop")
        else:
            if operation == "push_front":
                position = 0
            elif operation in {"push", "push_back", "enqueue"} or index < 0:
                position = len(state)
            else:
                position = min(index, len(state))
            counters["allocations"] += 1
            add("allocate", "Allocate storage", "Reserve a new slot or node for the incoming value.",
                "allocate node/slot")
            state.insert(position, value)
            add("write", "Write value", "Store the value at the selected logical position.",
                "state[index] = value", [position])
            if "list" in structure:
                add("link", "Rewire pointers", "Update next/previous links around the inserted node.",
                    "previous.next = node; node.next = next", [position])

    if not steps:
        add("complete", "No operation steps", "The operation did not produce a state transition.",
            "return")
    initial_state = list(payload["initial"])
    previous = initial_state
    for step in steps:
        current = list(step["state"])
        step["before_state"] = list(previous)
        step["after_state"] = list(current)
        step["explanation"] = explain_reference_step(
            payload, step, previous, current, initial_state
        )
        previous = current
    return {
        "engine": "python-reference",
        "structure": structure,
        "operation": operation,
        "request": {
            "value": value,
            "index": index,
            "initial": initial_state,
        },
        "summary": f"{structure} {operation} completed in reference trace mode.",
        "finalState": state,
        "totals": {
            "comparisons": counters["comparisons"],
            "allocations": counters["allocations"],
            "rssBytes": process_rss_bytes(),
            "cpuMs": time.process_time() * 1000,
        },
        "steps": steps,
    }


def explain_reference_step(
    payload: dict[str, Any],
    step: dict[str, Any],
    before: list[int],
    after: list[int],
    initial: list[int],
) -> str:
    structure = payload["structure"]
    operation = payload["operation"]
    value = int(payload["value"])
    requested_index = int(payload["index"])
    insertion_operations = {
        "insert", "push", "push_front", "push_back", "enqueue", "add"
    }
    graph = structure in {"graph_list", "graph_matrix", "bfs", "dfs"}

    if graph:
        return (
            f"{value} is a graph vertex identifier, not a storage index. "
            f"The traversal starts at a valid vertex within the graph's 0-based range."
        )
    if step["kind"] == "read":
        index_note = (
            f"The requested index {requested_index} is 0-based."
            if requested_index >= 0 else
            "No explicit index was supplied, so the operation's default end/start applies."
        )
        return (
            f"The initial values are {initial}. The input {value} is data to process; "
            f"it is not itself a vertex or memory address. {index_note}"
        )
    if operation in insertion_operations and step["kind"] == "allocate":
        actual_index = (
            0 if operation == "push_front"
            else len(initial) if operation in {"push", "push_back", "enqueue"} or requested_index < 0
            else min(max(requested_index, 0), len(initial))
        )
        if requested_index > len(initial):
            location = (
                f"Requested index {requested_index} is beyond the current size {len(initial)}. "
                f"It is clamped to index {actual_index}, which means append to the end."
            )
        elif requested_index < 0:
            location = f"The operation uses its default position: index {actual_index}."
        else:
            location = f"The insertion target is index {actual_index}."
        return (
            f"{location} No data is changed yet; one logical slot/node is prepared for value {value}."
        )
    if operation in insertion_operations and step["kind"] in {"write", "insert"}:
        return (
            f"Before: {before}. The data value {value} is stored. "
            f"After: {after}. Any values at or after the insertion position shift right "
            f"for contiguous storage or links are rewired for linked storage."
        )
    if step["kind"] in {"link"}:
        return (
            f"Pointers are relationship fields, not data values. The inserted value {value} "
            f"is linked to neighboring nodes: {after}."
        )
    if step["kind"] == "compare":
        target = (
            step.get("highlights", [None])[0]
            if step.get("highlights") else "the current position"
        )
        return (
            f"Compare the requested data value {value} with element {target}. "
            f"The comparison does not create a new value or move memory."
        )
    if step["kind"] in {"select", "unlink", "complete"} and operation in {"remove", "pop", "dequeue", "pop_front", "pop_back"}:
        return f"Before: {before}. The selected slot/node changes or is detached. After: {after}."
    return step.get("description", f"State changes from {before} to {after}.")


def validate_payload(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("Request body must be a JSON object.")
    structure = str(raw.get("structure", ""))
    operation = str(raw.get("operation", ""))
    if structure not in STRUCTURES:
        raise ValueError("Unknown structure.")
    if operation not in STRUCTURES[structure]["operations"]:
        raise ValueError("Operation is not supported for this structure.")
    initial = raw.get("initial", [3, 7, 12, 18, 25])
    if not isinstance(initial, list) or len(initial) > 100:
        raise ValueError("initial must be a list with at most 100 values.")
    if any(isinstance(item, bool) or not isinstance(item, int) for item in initial):
        raise ValueError("initial values must be integers.")
    value = raw.get("value", 8)
    index = raw.get("index", -1)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("value must be an integer.")
    if isinstance(index, bool) or not isinstance(index, int):
        raise ValueError("index must be an integer.")
    return {
        "structure": structure,
        "operation": operation,
        "value": value,
        "index": index,
        "initial": [int(item) for item in initial],
    }


class AppState:
    engine: Path | None = None
    warning = ""
    stop_requested = threading.Event()


def execute_trace(payload: dict[str, Any]) -> dict[str, Any]:
    if AppState.engine is None:
        return reference_trace(payload)
    command = [
        str(AppState.engine),
        "--structure", payload["structure"],
        "--operation", payload["operation"],
        "--value", str(payload["value"]),
        "--index", str(payload["index"]),
        "--initial", ",".join(str(item) for item in payload["initial"]),
    ]
    completed = subprocess.run(
        command, capture_output=True, text=True, check=False, timeout=10
    )
    if completed.returncode != 0:
        raise RuntimeError(f"Native engine failed: {completed.stderr.strip()}")
    try:
        result = json.loads(completed.stdout)
        result["request"] = {
            "value": payload["value"],
            "index": payload["index"],
            "initial": payload["initial"],
        }
        previous = list(payload["initial"])
        for step in result.get("steps", []):
            after = list(step.get("state", []))
            step["before_state"] = list(previous)
            step["after_state"] = after
            step["explanation"] = explain_reference_step(
                payload, step, previous, after, payload["initial"]
            )
            previous = after
        return result
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Native engine returned invalid JSON: {exc}") from exc


class Handler(BaseHTTPRequestHandler):
    server_version = "DataStructuresVisualLearning/1.0"

    def log_message(self, message: str, *args: Any) -> None:
        print(f"[{self.log_date_time_string()}] {message % args}")

    def send_json(self, status: int, value: Any) -> None:
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/api/catalog":
            self.send_json(200, CATALOG)
            return
        if path == "/api/latest-updates":
            self.send_json(200, check_latest_updates())
            return
        if path == "/api/program":
            query = urllib.parse.parse_qs(parsed.query)
            language = query.get("language", ["cpp"])[0]
            structure = query.get("structure", [""])[0]
            if structure not in STRUCTURES:
                self.send_json(400, {"error": "Unknown structure."})
                return
            try:
                from programs.languages import LANGUAGE_LABELS, language_program
                source = language_program(language, structure)
                self.send_json(200, {
                    "language": language,
                    "label": LANGUAGE_LABELS[language],
                    "structure": structure,
                    "source": source,
                })
            except (KeyError, ValueError) as exc:
                self.send_json(400, {"error": str(exc)})
            return
        if path == "/api/status":
            self.send_json(200, {
                "engine": "cplusplus" if AppState.engine else "python-reference",
                "native": AppState.engine is not None,
                "warning": AppState.warning,
                "python": sys.version.split()[0],
            })
            return
        if path == "/health":
            self.send_json(200, {"ok": True})
            return
        relative = "index.html" if path in {"", "/"} else path.lstrip("/")
        target = (WEB_DIR / relative).resolve()
        try:
            target.relative_to(WEB_DIR.resolve())
        except ValueError:
            self.send_error(403)
            return
        if not target.is_file():
            self.send_error(404)
            return
        body = target.read_bytes()
        mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", f"{mime}; charset=utf-8" if mime.startswith("text/") else mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/exit":
            AppState.stop_requested.set()
            self.send_json(200, {"stopping": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if path not in {"/api/execute", "/api/live"}:
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1024 * 1024:
                raise ValueError("Request body is empty or too large.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if path == "/api/live":
                language = str(payload.get("language", "cpp"))
                structure = str(payload.get("structure", ""))
                if structure not in STRUCTURES:
                    raise ValueError("Unknown structure.")
                from programs.languages import language_program
                from programs.live_debugger import run_cpp, run_java, run_python

                source = language_program(language, structure)
                runners = {"cpp": run_cpp, "java": run_java, "python": run_python}
                if language not in runners:
                    raise ValueError("Unknown language.")
                result = runners[language](source)
                if language == "cpp" and not result.get("ok") and "No C++17" in result.get("error", ""):
                    item = STRUCTURES[structure]
                    operation = next(
                        (candidate for candidate in ("insert", "push", "run", "build")
                         if candidate in item["operations"]),
                        item["operations"][0],
                    )
                    trace = reference_trace({
                        "structure": structure,
                        "operation": operation,
                        "value": 42,
                        "index": 2,
                        "initial": [3, 7, 12, 18, 25],
                    })
                    from programs.live_debugger import engine_trace_as_live
                    result = engine_trace_as_live(
                        trace,
                        tool="C++ conceptual live trace (native compiler unavailable)",
                    )
                self.send_json(200, result)
                return
            trace = execute_trace(validate_payload(payload))
            self.send_json(200, trace)
        except (
            ValueError, json.JSONDecodeError, RuntimeError, OSError,
            subprocess.TimeoutExpired, subprocess.CalledProcessError
        ) as exc:
            self.send_json(400, {"error": str(exc)})


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="Localhost port (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser.")
    parser.add_argument("--build-only", action="store_true", help="Build/check the native engine and exit.")
    parser.add_argument("--require-native", action="store_true", help="Fail if the C++ engine cannot be built.")
    parser.add_argument("--strict-port", action="store_true", help="Fail instead of selecting the next localhost port.")
    parser.add_argument("--validate-programs", action="store_true",
                        help="Compile-check every complete C++ example with the detected compiler.")
    parser.add_argument("--doctor", action="store_true", help="Show portable environment and setup diagnostics.")
    parser.add_argument("--check", action="store_true", help="Print catalog and toolchain status.")
    parser.add_argument("--latest", action="store_true",
                        help="Check a bounded set of official updates with cache fallback.")
    return parser.parse_args()


def create_server(port: int, strict: bool) -> tuple[LocalServer, int]:
    candidates = [port] if strict else list(range(port, min(port + 20, 65535)))
    last_error: OSError | None = None
    for candidate in candidates:
        try:
            return LocalServer(("127.0.0.1", candidate), Handler), candidate
        except OSError as exc:
            last_error = exc
    raise RuntimeError(f"No localhost port is available near {port}: {last_error}")


def environment_report() -> dict[str, Any]:
    compiler = compiler_path()
    browser = bool(os.environ.get("BROWSER")) or os.name == "nt" or sys.platform.startswith("linux")
    try:
        build_writable = True
        probe = BUILD_DIR / ".doctor-write"
        probe.write_text("ok", encoding="ascii")
        probe.unlink()
    except OSError:
        build_writable = False
    return {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "python_supported": sys.version_info >= (3, 10),
        "executable": sys.executable,
        "build_directory": str(BUILD_DIR),
        "build_directory_writable": build_writable,
        "browser_detection": browser,
        "compiler": compiler[0] if compiler else None,
        "cmake": shutil.which("cmake"),
        "debuggers": {
            "python": "sys.settrace (built in)",
            "java": shutil.which("jdb"),
            "cpp": shutil.which("gdb"),
        },
        "native_engine": str(AppState.engine) if AppState.engine else None,
        "mode": "cplusplus" if AppState.engine else "python-reference",
        "groups": len(CATALOG["groups"]),
        "structures": len(STRUCTURES),
        "installation_hints": installation_hints(),
    }


def main() -> int:
    args = parse_args()
    if sys.version_info < (3, 10):
        print(
            f"Python 3.10+ is required; found {sys.version.split()[0]}. "
            "Use a user-local Python installation.",
            file=sys.stderr,
        )
        return 2
    if not 1024 <= args.port <= 65535:
        print("--port must be between 1024 and 65535.", file=sys.stderr)
        return 2
    if args.latest:
        print(format_latest_updates(check_latest_updates()))
        return 0
    try:
        catalog = load_catalog()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    AppState.engine, AppState.warning = build_native()
    compiler = compiler_path()
    if args.check or args.doctor:
        report = environment_report()
        report["warning"] = AppState.warning
        print(json.dumps(report, indent=2))
        return 0
    if args.validate_programs:
        valid, failures = validate_program_sources()
        print(json.dumps({
            "valid": valid,
            "checked": len(STRUCTURES),
            "compiler": compiler[0] if compiler else None,
            "failures": failures,
        }, indent=2))
        return 0 if valid else 3
    if args.require_native and not AppState.engine:
        print(AppState.warning, file=sys.stderr)
        return 3
    if args.build_only:
        if not AppState.engine:
            print(AppState.warning, file=sys.stderr)
            return 3
        print(f"Native engine ready: {AppState.engine}")
        return 0
    if AppState.warning:
        print(f"Warning: {AppState.warning}")
    try:
        server, selected_port = create_server(args.port, args.strict_port)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 4
    if selected_port != args.port:
        print(f"Port {args.port} is busy; selected localhost port {selected_port}.")
    url = f"http://127.0.0.1:{selected_port}/"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"Data Structures Visual Learning: {url}")
    print(f"Trace engine: {'C++ native' if AppState.engine else 'Python reference mode'}")
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        try:
            if not webbrowser.open(url, new=2):
                print(f"Could not open a browser automatically. Open: {url}")
        except webbrowser.Error as exc:
            print(f"Browser launch failed ({exc}). Open: {url}")
    try:
        while not AppState.stop_requested.wait(1):
            pass
    except KeyboardInterrupt:
        print("\nStopping localhost server...")
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
