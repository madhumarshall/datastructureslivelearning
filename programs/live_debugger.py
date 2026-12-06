from __future__ import annotations

import contextlib
import io
import linecache
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable


EventCallback = Callable[[dict[str, Any]], None]


def engine_trace_as_live(trace: dict[str, Any], *, tool: str) -> dict[str, Any]:
    events = []
    for step in trace.get("steps", []):
        state = step.get("state", [])
        highlights = set(step.get("highlights", []))
        events.append({
            "step": step.get("step", len(events) + 1),
            "kind": step.get("kind", "line"),
            "function": f"{trace.get('structure', 'structure')}_{trace.get('operation', 'operation')}",
            "line": 0,
            "source": step.get("explanation") or step.get("pseudocode") or step.get("description", ""),
            "explanation": step.get("explanation", step.get("description", "")),
            "locals": {
                "requested_value": str(trace.get("request", {}).get("value", "")),
                "requested_index": str(trace.get("request", {}).get("index", "")),
                "before_state": safe_value(step.get("before_state", [])),
                "after_state": safe_value(step.get("after_state", state)),
                "state": safe_value(state),
                "active_indexes": safe_value(sorted(highlights)),
                "comparisons": str(step.get("metrics", {}).get("comparisons", 0)),
                "allocations": str(step.get("metrics", {}).get("allocations", 0)),
            },
            "stack": [
                "main()",
                f"  {trace.get('structure', 'structure')}_operation()",
                "    Trace::add(step)",
            ],
            "heap": (
                f"{len(state)} logical elements; "
                f"{step.get('metrics', {}).get('logicalBytes', 0)} logical bytes"
            ),
        })
    return {
        "ok": True,
        "language": "cpp",
        "tool": tool,
        "events": events,
        "output": trace.get("summary", ""),
        "error": "",
        "fallback": True,
    }


def safe_value(value: Any, limit: int = 90) -> str:
    try:
        rendered = repr(value)
    except Exception:
        rendered = f"<{type(value).__name__}>"
    return rendered if len(rendered) <= limit else rendered[:limit] + "..."


def local_values(frame: Any) -> dict[str, str]:
    values: dict[str, str] = {}
    for name, value in frame.f_locals.items():
        if name.startswith("__") or callable(value) or isinstance(value, type):
            continue
        values[name] = safe_value(value)
        if len(values) >= 16:
            values["..."] = "additional locals omitted"
            break
    return values


def call_stack(frame: Any) -> list[str]:
    values = []
    current = frame
    while current and len(values) < 12:
        values.append(f"{current.f_code.co_name}() @ line {current.f_lineno}")
        current = current.f_back
    return list(reversed(values))


def run_python(
    source: str,
    *,
    callback: EventCallback | None = None,
    max_events: int = 1200,
) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    hits: dict[tuple[str, int], int] = {}
    output = io.StringIO()
    console_output = sys.stdout

    with tempfile.TemporaryDirectory(prefix="dsvl-python-live-") as temporary:
        path = Path(temporary) / "program.py"
        path.write_text(source, encoding="utf-8")
        namespace = {"__name__": "__main__", "__file__": str(path)}

        def trace(frame: Any, event: str, argument: Any) -> Any:
            if frame.f_code.co_filename != str(path):
                return trace
            if len(events) >= max_events:
                return trace
            key = (frame.f_code.co_name, frame.f_lineno)
            hits[key] = hits.get(key, 0) + 1
            if event in {"call", "line", "return"}:
                code = linecache.getline(str(path), frame.f_lineno).strip()
                detail = {
                    "step": len(events) + 1,
                    "kind": "loop" if event == "line" and hits[key] > 1 else event,
                    "function": frame.f_code.co_name,
                    "line": frame.f_lineno,
                    "source": code,
                    "locals": local_values(frame),
                    "stack": call_stack(frame),
                    "heap": f"{sum(1 for value in frame.f_locals.values() if not callable(value))} live local objects visible",
                }
                if event == "return":
                    detail["return_value"] = safe_value(argument)
                events.append(detail)
                if callback:
                    with contextlib.redirect_stdout(console_output):
                        callback(detail)
            return trace

        old_trace = sys.gettrace()
        sys.settrace(trace)
        try:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                compiled = compile(source, str(path), "exec")
                exec(compiled, namespace, namespace)
        except Exception as exc:
            events.append({
                "step": len(events) + 1,
                "kind": "error",
                "function": "<runtime>",
                "line": 0,
                "source": f"{type(exc).__name__}: {exc}",
                "locals": {},
                "stack": [],
                "heap": "",
            })
            if callback:
                with contextlib.redirect_stdout(console_output):
                    callback(events[-1])
            return {
                "ok": False,
                "language": "python",
                "tool": "sys.settrace",
                "events": events,
                "output": output.getvalue(),
                "error": f"{type(exc).__name__}: {exc}",
            }
        finally:
            sys.settrace(old_trace)

    return {
        "ok": True,
        "language": "python",
        "tool": "sys.settrace",
        "events": events,
        "output": output.getvalue(),
        "error": "",
    }


def java_debug_lines(folder: Path) -> list[tuple[str, int]]:
    points: set[tuple[str, int]] = set()
    javap = shutil.which("javap")
    if not javap:
        return [("Main", 1)]
    for class_file in sorted(folder.glob("*.class")):
        class_name = class_file.stem
        completed = subprocess.run(
            [javap, "-classpath", str(folder), "-c", "-l", "-p", class_name],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        if completed.returncode:
            continue
        for line_number in re.findall(r"line\s+(\d+):", completed.stdout):
            points.add((class_name, int(line_number)))
    return sorted(points)


def run_java(
    source: str,
    *,
    max_steps: int = 240,
    callback: EventCallback | None = None,
) -> dict[str, Any]:
    javac = shutil.which("javac")
    java = shutil.which("java")
    jdb = shutil.which("jdb")
    javap = shutil.which("javap")
    if not javac or not java:
        return {
            "ok": False, "language": "java", "tool": "javac/jdb", "events": [],
            "output": "", "error": "javac/java is not available on PATH.",
        }
    with tempfile.TemporaryDirectory(prefix="dsvl-java-live-") as temporary:
        folder = Path(temporary)
        source_path = folder / "Main.java"
        source_path.write_text(source, encoding="utf-8")
        compiled = subprocess.run(
            [javac, "-g", str(source_path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if compiled.returncode:
            return {
                "ok": False, "language": "java", "tool": "javac/jdb",
                "events": [], "output": compiled.stdout,
                "error": compiled.stderr,
            }
        if not jdb or not javap:
            executed = subprocess.run(
                [java, "-classpath", str(folder), "Main"],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            return {
                "ok": executed.returncode == 0,
                "language": "java",
                "tool": "java runtime (jdb unavailable)",
                "events": [{
                    "step": 1, "kind": "runtime", "function": "main",
                    "line": 0, "source": "Program executed; line debugging requires jdb.",
                    "locals": {}, "stack": [], "heap": "",
                }],
                "output": executed.stdout,
                "error": executed.stderr,
            }
        breakpoints = java_debug_lines(folder)
        process = subprocess.Popen(
            [jdb, "-classpath", str(folder), "Main"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=0,
        )
        assert process.stdin and process.stdout
        characters: queue.Queue[str] = queue.Queue()

        def read_output() -> None:
            while True:
                character = process.stdout.read(1)
                if not character:
                    break
                characters.put(character)

        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()
        transcript: list[str] = []

        def prompt(command: str | None = None, timeout: float = 20.0) -> str:
            if command is not None:
                process.stdin.write(command + "\n")
                process.stdin.flush()
            collected = []
            deadline = __import__("time").monotonic() + timeout
            while __import__("time").monotonic() < deadline:
                try:
                    remaining = max(0.01, deadline - __import__("time").monotonic())
                    character = characters.get(timeout=min(0.1, remaining))
                except queue.Empty:
                    if process.poll() is not None and characters.empty():
                        break
                    continue
                collected.append(character)
                current = "".join(collected)
                if (
                    re.search(r"(?:main\[\d+\]|>)\s*$", current)
                    or "The application exited" in current
                ):
                    break
            text = "".join(collected)
            transcript.append(text)
            return text

        def wait_for_debug_event(timeout: float = 30.0) -> str:
            collected = []
            deadline = __import__("time").monotonic() + timeout
            while __import__("time").monotonic() < deadline:
                try:
                    character = characters.get(timeout=0.1)
                except queue.Empty:
                    if process.poll() is not None and characters.empty():
                        break
                    continue
                collected.append(character)
                current = "".join(collected)
                if "Breakpoint hit:" in current or "The application exited" in current:
                    break
            text = "".join(collected)
            transcript.append(text)
            return text

        startup = prompt()
        for class_name, line in breakpoints:
            prompt(f"stop at {class_name}:{line}", timeout=5)
        prompt("run", timeout=10)
        current = wait_for_debug_event(timeout=30)
        while "VM Started:" in current and "Breakpoint hit:" not in current and process.poll() is None:
            current += wait_for_debug_event(timeout=10)
        step_count = 0
        streamed_events = 0
        while step_count < max_steps and process.poll() is None and "The application exited" not in current:
            where = prompt("where", timeout=10)
            locals_output = prompt("locals", timeout=10)
            current = where + "\n" + locals_output
            parsed = parse_debugger_output(current, "java", breakpoints)
            if parsed:
                for event in parsed:
                    event["step"] = streamed_events + 1
                    event["source"] = (
                        source.splitlines()[event["line"] - 1].strip()
                        if 1 <= event["line"] <= len(source.splitlines())
                        else event["source"]
                    )
                    streamed_events += 1
                    if callback:
                        callback(event)
            step_count += 1
            if "Nothing suspended" in current:
                break
            process.stdin.write("cont\n")
            process.stdin.flush()
            current = wait_for_debug_event(timeout=20)
        try:
            prompt("exit", timeout=3)
        except (BrokenPipeError, OSError):
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(timeout=5)
        try:
            process.stdin.close()
        except OSError:
            pass
        try:
            process.stdout.close()
        except OSError:
            pass
        reader.join(timeout=2)
        output = "".join(transcript).strip()
        events = parse_debugger_output(output, "java", breakpoints)
        for event in events:
            event["source"] = (
                source.splitlines()[event["line"] - 1].strip()
                if 1 <= event["line"] <= len(source.splitlines())
                else event["source"]
            )
        program_output = "\n".join(
            line.strip()
            for line in re.findall(r"main\[\d+\][ \t]*>[ \t]*([^\n\r]*)", output)
            if line.strip()
        )
        return {
            "ok": "The application exited" in output or bool(events),
            "language": "java",
            "tool": "jdb",
            "events": events or [{
                "step": 1, "kind": "debugger", "function": "main",
                "line": 0, "source": "jdb started; see raw output for breakpoint details.",
                "locals": {}, "stack": [], "heap": "",
            }],
            "output": output,
            "program_output": program_output,
            "error": "" if "The application exited" in output or events else "JDB did not reach a breakpoint.",
        }


def parse_debugger_output(
    output: str,
    language: str,
    breakpoints: list[tuple[str, int]],
) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for block in re.split(r"(?=Breakpoint hit:|Thread .* at )", output):
        location = re.search(
            r"\b([A-Za-z0-9_$]+)\.([A-Za-z0-9_$<>]+)\([^)]*\),\s*line=(\d+)",
            block,
        )
        if not location:
            location = re.search(r"\b([\w$]+)\.(\w+)\([^)]*\).*\(.*?:(\d+)\)", block)
        if not location:
            continue
        class_name, function, line = location.groups()
        stack = [line.strip() for line in re.findall(r"^\s+\[?\d*\]?\s+.*$", block, re.M)][:8]
        locals_match = re.search(r"(?s)Method arguments:(.*?)(?:Local variables:|The application exited|Breakpoint hit:|$)", block)
        local_lines = locals_match.group(1).strip().splitlines() if locals_match else []
        events.append({
            "step": len(events) + 1,
            "kind": "loop" if len(events) > 0 and int(line) == events[-1].get("line") else "line",
            "function": function,
            "line": int(line),
            "source": f"{class_name}:{line}",
            "locals": {
                item.split("=", 1)[0].strip(): item.split("=", 1)[1].strip()
                for item in local_lines if "=" in item
            },
            "stack": stack,
            "heap": f"JVM process breakpoint ({language}); use jdb local values below",
        })
    return events


def compile_cpp(source: str, folder: Path) -> tuple[Path | None, str]:
    source_path = folder / "program.cpp"
    executable = folder / ("program.exe" if sys.platform == "win32" else "program")
    source_path.write_text(source, encoding="utf-8")
    for compiler in ("g++", "clang++", "c++"):
        path = shutil.which(compiler)
        if path:
            completed = subprocess.run(
                [path, "-std=c++17", "-O0", "-g", str(source_path), "-o", str(executable)],
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
            return (executable, "") if completed.returncode == 0 else (None, completed.stderr)
    return None, "No C++17 g++/clang++ compiler is available."


def run_cpp(
    source: str,
    *,
    max_steps: int = 200,
) -> dict[str, Any]:
    gdb = shutil.which("gdb")
    with tempfile.TemporaryDirectory(prefix="dsvl-cpp-live-") as temporary:
        folder = Path(temporary)
        executable, error = compile_cpp(source, folder)
        if not executable:
            return {
                "ok": False, "language": "cpp", "tool": "gdb",
                "events": [], "output": "", "error": error,
            }
        if not gdb:
            executed = subprocess.run(
                [str(executable)],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            return {
                "ok": executed.returncode == 0,
                "language": "cpp",
                "tool": "native runtime (gdb unavailable)",
                "events": [{
                    "step": 1, "kind": "runtime", "function": "main",
                    "line": 0, "source": "Program executed; line debugging requires gdb.",
                    "locals": {}, "stack": [], "heap": "",
                }],
                "output": executed.stdout,
                "error": executed.stderr,
            }
        command_file = folder / "gdb_commands.txt"
        source_path = folder / "program.cpp"
        lines = source.splitlines()
        breakpoints = [
            line_number
            for line_number, line in enumerate(lines, 1)
            if line.strip() and not line.lstrip().startswith("#")
        ]
        commands = [
            "set pagination off",
            "set confirm off",
            *(f"break {source_path}:{line}" for line in breakpoints),
            "run",
        ]
        for _ in range(max_steps):
            commands.extend(["bt 4", "info args", "info locals", "continue"])
        commands.append("quit")
        command_file.write_text("\n".join(commands) + "\n", encoding="utf-8")
        completed = subprocess.run(
            [gdb, "-q", "-batch", "-x", str(command_file), "--args", str(executable)],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        output = (completed.stdout + "\n" + completed.stderr).strip()
        events = parse_debugger_output(output, "cpp", [])
        return {
            "ok": completed.returncode == 0 or "exited normally" in output,
            "language": "cpp",
            "tool": "gdb",
            "events": events or [{
                "step": 1, "kind": "debugger", "function": "main",
                "line": 0, "source": "gdb started; see raw output for line/local details.",
                "locals": {}, "stack": [], "heap": "",
            }],
            "output": output,
            "error": "" if completed.returncode == 0 else completed.stderr,
        }
