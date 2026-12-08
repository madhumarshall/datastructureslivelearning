#!/usr/bin/env python3
"""Interactive command-line debugger for every Data Structures Visual Learning topic."""
from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from programs.catalog import line_numbered
from programs.languages import LANGUAGE_LABELS, language_program
from programs.live_debugger import engine_trace_as_live, run_cpp, run_java, run_python
from latest_updates import check_latest_updates, format_latest_updates

ROOT = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("dsvl_runtime", ROOT / "run.py")
if not SPEC or not SPEC.loader:
    raise RuntimeError("Could not load run.py")
RUNTIME = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNTIME)

BACK = "__back__"
EXIT = "__exit__"

COLORS = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "cyan": "\033[96m",
    "blue": "\033[94m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "red": "\033[91m",
    "magenta": "\033[95m",
}


def color_enabled() -> bool:
    return bool(sys.stdout.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb")


USE_COLOR = color_enabled()


def paint(value: str, *styles: str) -> str:
    if not USE_COLOR:
        return value
    return "".join(COLORS.get(style, "") for style in styles) + value + COLORS["reset"]


def heading(title: str) -> None:
    width = min(92, max(48, len(title) + 8))
    print("\n" + paint("=" * width, "cyan", "dim"))
    print(paint(title, "cyan", "bold"))
    print(paint("=" * width, "cyan", "dim"))


def menu(title: str, choices: list[tuple[str, Any]], *, back: bool = True) -> Any:
    heading(title)
    for index, (label, _) in enumerate(choices, 1):
        print(f"{paint(str(index), 'green', 'bold')}. {label}")
    if back:
        print(f"{paint('B', 'yellow', 'bold')}. Back")
    print(f"{paint('0', 'red', 'bold')}. Exit")
    while True:
        try:
            value = input(paint("Select: ", "bold")).strip()
        except (EOFError, KeyboardInterrupt):
            return EXIT
        if value == "0":
            return EXIT
        if back and value.lower() in {"b", "back"}:
            return BACK
        if value.isdigit() and 1 <= int(value) <= len(choices):
            return choices[int(value) - 1][1]
        print(paint("Enter a listed number, B, or 0.", "yellow"))


def prompt_int(label: str, default: int) -> int | str:
    try:
        value = input(f"{label} [{default}]: ").strip()
    except (EOFError, KeyboardInterrupt):
        return EXIT
    if value == "0":
        return 0
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        print(paint("Expected an integer; using the default.", "yellow"))
        return default


def prompt_initial(default: list[int]) -> list[int] | str:
    text_default = ", ".join(str(item) for item in default)
    try:
        raw = input(f"Initial values [{text_default}]: ").strip()
    except (EOFError, KeyboardInterrupt):
        return EXIT
    if raw == "0":
        return EXIT
    if not raw:
        return list(default)
    try:
        values = [int(item.strip()) for item in raw.split(",") if item.strip()]
        if len(values) > 100:
            raise ValueError
        return values
    except ValueError:
        print(paint("Expected comma-separated integers; using the default.", "yellow"))
        return list(default)


def collect_custom_inputs(item: dict[str, Any], operation: str) -> dict[str, Any] | str:
    heading(f"{item['name']} - understand the inputs")
    print("1. The list of values is the current container state.")
    print("2. The data value is the item to store/find/remove.")
    print("3. An index is a position, not a value and not a vertex.")
    initial = prompt_initial([3, 7, 12, 18, 25])
    if initial == EXIT:
        return EXIT
    print(paint("Current values", "cyan", "bold") + f": {initial}")

    kind = item["kind"]
    value = 42
    index = -1
    graph_kind = kind in {"graph", "graph_matrix"} or item["id"] in {"bfs", "dfs"}
    linear_kind = kind in {
        "array", "linked", "circular", "stack", "queue", "skip_list"
    }
    value_needed = operation in {
        "insert", "push", "push_front", "push_back", "enqueue", "search",
        "peek", "union", "find", "update",
    }
    if graph_kind:
        value_needed = True
    if value_needed:
        label = "Start vertex ID" if graph_kind else "Data value to process"
        value = prompt_int(label, 42)
        if value == EXIT:
            return EXIT

    index_needed = (
        operation in {"insert", "remove", "update", "union", "find"}
        and (
            linear_kind
            or item["id"] in {"segment_tree", "fenwick_tree", "union_find"}
        )
    )
    if index_needed:
        if operation == "insert":
            print(paint("\nInsertion positions (0-based)", "green", "bold"))
            print(f"  0 = before the first value {initial[0] if initial else '(empty list)'}")
            for position, current in enumerate(initial):
                if position:
                    print(f"  {position} = before value {current}")
            print(f"  {len(initial)} = after the last value (append)")
        prompt = (
            "Second element/representative index"
            if operation in {"union", "find"} and item["id"] == "union_find"
            else "Index / position to use"
        )
        index = prompt_int(prompt, min(2, len(initial)))
        if index == EXIT:
            return EXIT

    if operation in {"insert", "push_front", "push_back", "push", "enqueue"}:
        if index_needed:
            actual_index = min(max(index, 0), len(initial))
            if index < 0:
                explanation = f"Negative position {index} is treated as the structure's end position {actual_index}."
            elif index > len(initial):
                explanation = (
                    f"Position {index} is outside the valid range 0..{len(initial)}. "
                    f"The visualizer will use position {actual_index}, which means append."
                )
            else:
                explanation = (
                    f"Position {index} is valid: insert value {value} at that position."
                )
        else:
            explanation = "This structure operation chooses its end/top automatically; no position is required."
        print(paint("\nWhat will happen", "yellow", "bold") + f": {explanation}")
    elif graph_kind:
        vertex_count = max(4, len(initial))
        if value < 0 or value >= vertex_count:
            safe_vertex = min(max(value, 0), vertex_count - 1)
            print(
                paint("\nWhat will happen", "yellow", "bold")
                + f": vertex ID {value} is outside 0..{vertex_count - 1}; the start is clamped to {safe_vertex}."
            )
    elif index_needed:
        print(
            paint("\nWhat will happen", "yellow", "bold")
            + f": use index {index} to update or remove the selected logical position."
        )
    else:
        print(
            paint("\nWhat will happen", "yellow", "bold")
            + f": process data value {value} using the selected {operation} operation."
        )
    return {"value": value, "index": index, "initial": initial}
    try:
        values = [int(item.strip()) for item in raw.split(",") if item.strip()]
        if len(values) > 100:
            raise ValueError
        return values
    except ValueError:
        print(paint("Expected comma-separated integers; using the default.", "yellow"))
        return list(default)


def handler_for(item: dict[str, Any]) -> tuple[str, str, list[str], list[str]]:
    structure = item["id"]
    kind = item["kind"]
    if kind in {"graph", "graph_matrix"} or structure in {"bfs", "dfs"}:
        return (
            "graph_operation",
            "Build adjacency, choose BFS queue or DFS stack behavior, then visit and mark every reachable vertex.",
            ["frontier", "visited", "current vertex", "neighbor edge"],
            ["while frontier is not empty", "for each neighbor", "if not visited"],
        )
    if structure in {"hash_set", "hash_map", "hash_table", "bloom_filter"}:
        return (
            "hash_operation",
            "Hash the key into a bucket, probe a collision chain, then insert/remove/read the selected entry.",
            ["key", "hash value", "bucket index", "chain node", "result"],
            ["for each chain entry", "if entry key matches target"],
        )
    if kind in {"tree", "heap", "trie"}:
        return (
            "tree_operation",
            "Traverse parent/child links, compare keys or priorities, allocate/detach a node, and restore the invariant.",
            ["root", "parent", "child", "height or priority", "branch"],
            ["while child exists", "if key/prio comparison changes branch", "bubble or rebalance upward"],
        )
    if structure in {"segment_tree", "fenwick_tree", "union_find"} or kind in {"tree_array", "disjoint"}:
        return (
            "range_operation",
            "Initialize compact aggregate/parent storage, follow an index or parent chain, and propagate or union the change.",
            ["node/index", "parent", "left/right segment", "root", "aggregate"],
            ["while index/root is not complete", "for each covered segment", "propagate to parent"],
        )
    if structure == "stack":
        return (
            "linear_operation",
            "Use the top index only: push inserts at the end, pop removes the end, and peek reads without changing size.",
            ["state", "top index", "value", "capacity"],
            ["if stack is empty", "optional capacity growth"],
        )
    if structure in {"queue", "deque"}:
        return (
            "linear_operation",
            "Maintain front/back positions, insert at one permitted end, remove from the matching end, and update size.",
            ["state", "front", "back", "value", "size"],
            ["if queue is empty", "optional shift/rewrap loop"],
        )
    return (
        "linear_operation",
        "Read contiguous or linked storage, locate an index, allocate/attach when inserting, shift/rewire, and restore size invariants.",
        ["state", "current index", "previous/next", "value", "size", "capacity"],
        ["for i from current index to target", "shift/link each remaining element"],
    )


def source_location(handler: str) -> str:
    source = (ROOT / "engine" / "main.cpp")
    try:
        for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
            if f"void {handler}(" in line:
                return f"engine/main.cpp:{number} ({handler})"
    except OSError:
        pass
    return f"engine/main.cpp ({handler})"


def call_stack(item: dict[str, Any], step: dict[str, Any]) -> list[str]:
    handler = handler_for(item)[0]
    operation = step.get("kind", "operation")
    return [
        "main()                                      [program stack]",
        "  dispatch_structure(operation)",
        f"    {handler}()                            {item['id']}",
        f"      Trace::add({operation!r})",
    ]


def format_bytes(value: int) -> str:
    amount = float(value)
    units = ["B", "KiB", "MiB", "GiB"]
    index = 0
    while amount >= 1024 and index < len(units) - 1:
        amount /= 1024
        index += 1
    if index:
        return f"{amount:.1f} {units[index]}"
    return f"{int(amount)} B"


def show_program_card(item: dict[str, Any], operation: str, payload: dict[str, Any]) -> None:
    handler, logic, variables, loops = handler_for(item)
    heading(f"PROGRAM DEBUG: {item['name']} / {operation}")
    print(paint("Purpose", "magenta", "bold") + f": {item['summary']}")
    print(paint("Source", "cyan", "bold") + f":  {source_location(handler)}")
    print(paint("Main logic", "cyan", "bold") + f": {logic}")
    print(paint("Functions/methods", "cyan", "bold") + ":")
    for function in (
        "main() - parse request and dispatch",
        f"{handler}() - execute this structure family",
        "Trace::add() - capture state and performance metrics",
        f"{operation} branch - perform the selected operation",
    ):
        print("  - " + function)
    print(paint("Loop/branch points", "cyan", "bold") + ":")
    for point in loops:
        print("  - " + point)
    print(paint("Variables watched", "cyan", "bold") + ": " + ", ".join(variables))
    print(paint("Input", "cyan", "bold") + f": value={payload['value']}, index={payload['index']}, "
          f"initial={payload['initial']}")
    if item["kind"] in {"graph", "graph_matrix"}:
        print(
            paint("Input meaning", "cyan", "bold")
            + f": value={payload['value']} is a graph vertex ID; index is optional start metadata."
        )
    else:
        actual = min(max(payload["index"], 0), len(payload["initial"])) if payload["index"] >= 0 else len(payload["initial"])
        bounds = (
            f"Requested index {payload['index']} is outside 0..{len(payload['initial'])}; "
            f"the insertion position is clamped to {actual}."
            if payload["index"] < 0 or payload["index"] > len(payload["initial"])
            else f"Index {payload['index']} is the requested 0-based position."
        )
        print(
            paint("Input meaning", "cyan", "bold")
            + f": value={payload['value']} is the data being processed; it is not a vertex or address. {bounds}"
        )
    print(paint("Invariant", "cyan", "bold") + ": " + invariant_for(item))
    print(paint("Complexity", "cyan", "bold") + ": " + ", ".join(
        f"{key}={value}" for key, value in item["complexity"].items()
    ))
    print(paint("Engine", "cyan", "bold") + ": " + (
        "C++ native" if RUNTIME.AppState.engine else "Python reference (native compiler unavailable)"
    ))


def invariant_for(item: dict[str, Any]) -> str:
    values = {
        "stack": "Only the top changes; push then pop returns the previous size and last value.",
        "queue": "Oldest value is removed first unless using an explicitly chosen end.",
        "hash": "Equal keys map to the same bucket; collisions remain retrievable in the chain.",
        "tree": "Every child remains reachable from its parent and key ordering is preserved.",
        "heap": "Every parent has priority over its children and the shape remains complete.",
        "graph": "Visited entries appear once; every emitted neighbor comes from a real edge.",
        "graph_matrix": "A matrix cell [u][v] represents whether edge u->v exists.",
        "tree_array": "The parent aggregate equals the combination of its child segments.",
        "disjoint": "Each element eventually reaches a stable representative root.",
        "trie": "Every character path shares a common prefix and valid terminal nodes mark complete keys.",
        "linked": "No nonterminal node is detached; previous/next links form one intended sequence.",
        "circular": "The final next pointer returns to the head.",
        "skip_list": "Every higher lane remains ordered and references a node in the base lane.",
    }
    return values.get(item["kind"], "Storage order and size remain consistent after every operation.")


def show_heap_and_stack(step: dict[str, Any]) -> None:
    metrics = step["metrics"]
    highlights = set(step.get("highlights", []))
    print(paint("\nCALL STACK", "blue", "bold"))
    for index, frame in enumerate(call_stack(CURRENT_ITEM, step)):
        prefix = " " * index
        print(f"{prefix}{frame}")
    print(
        paint("  stack telemetry: ", "dim")
        + f"{len(call_stack(CURRENT_ITEM, step))} visible frames, "
        + f"RSS={format_bytes(int(metrics.get('rssBytes', 0)))}"
    )
    print(paint("\nLOGICAL HEAP / STORAGE", "blue", "bold"))
    print(f"{'slot':<6} {'address':<12} {'value':<12} {'state':<18}")
    print("-" * 54)
    state = step.get("state", [])
    if not state:
        print("(no visible logical elements)")
    for index, value in enumerate(state):
        status = step["kind"] if index in highlights else "idle"
        address = f"0x{0x1000 + index * 8:X}"
        if index in highlights:
            value_text = paint(str(value), "cyan", "bold")
            status_text = paint(status, "cyan")
        else:
            value_text = str(value)
            status_text = status
        print(f"{index:<6} {address:<12} {value_text:<12} {status_text:<18}")
    print(
        f"estimated logical bytes={format_bytes(int(metrics.get('logicalBytes', 0)))} | "
        f"allocations={metrics.get('allocations', 0)} | "
        f"comparisons={metrics.get('comparisons', 0)} | "
        f"CPU={float(metrics.get('cpuMs', 0)):.2f} ms"
    )


CURRENT_ITEM: dict[str, Any] = {}


def play_debug_trace(item: dict[str, Any], payload: dict[str, Any], *, auto: bool, delay: float) -> str:
    global CURRENT_ITEM
    CURRENT_ITEM = item
    show_program_card(item, payload["operation"], payload)
    trace = RUNTIME.execute_trace(payload)
    heading(f"LIVE TRACE: {trace['engine']} / {len(trace['steps'])} steps")
    auto_play = auto
    for step in trace["steps"]:
        heading(f"STEP {step['step']}/{len(trace['steps'])}: {step['title']}")
        print(paint(step["kind"].upper(), "yellow", "bold") + " - " + step["description"])
        if step.get("explanation"):
            print(paint("WHY / WHAT CHANGED", "green", "bold"))
            print(step["explanation"])
        if "before_state" in step:
            print(paint("Before", "cyan", "bold") + f": {step['before_state']}")
            print(paint("After ", "cyan", "bold") + f": {step['after_state']}")
        print(paint("PSEUDOCODE", "magenta", "bold"))
        for line in step["pseudocode"].splitlines():
            print("  " + line)
        show_heap_and_stack(step)
        if auto_play:
            time.sleep(max(0.0, delay))
        else:
            try:
                command = input(
                    paint("\nEnter=next  a=auto  B=stop trace  0=exit: ", "bold")
                ).strip().lower()
            except (EOFError, KeyboardInterrupt):
                return EXIT
            if command == "0":
                return EXIT
            if command in {"b", "back"}:
                return BACK
            if command in {"a", "auto"}:
                auto_play = True
    heading("FINAL STATE AND USE CASES")
    print(paint("Final state", "green", "bold") + f": {trace.get('finalState', [])}")
    print(paint("Summary", "green", "bold") + f": {trace.get('summary', '')}")
    print(paint("Use cases", "green", "bold") + ":")
    for use_case in item["useCases"]:
        print("  - " + use_case)
    return BACK


def show_complete_program(
    item: dict[str, Any], language: str, *, save_to: Path | None = None
) -> None:
    label = LANGUAGE_LABELS[language]
    program = language_program(language, item["id"])
    heading(f"COMPLETE {label.upper()} PROGRAM: {item['name']}")
    print(paint("Purpose", "magenta", "bold") + f": {item['summary']}")
    print(paint("Use cases", "green", "bold") + ":")
    for use_case in item["useCases"]:
        print("  - " + use_case)
    print(paint("Invariant", "green", "bold") + ": " + invariant_for(item))
    print(paint("Complexity", "green", "bold") + ": " + ", ".join(
        f"{key}={value}" for key, value in item["complexity"].items()
    ))
    print(paint("\nFULL PROGRAM", "cyan", "bold"))
    print(line_numbered(program))
    if save_to:
        save_to.parent.mkdir(parents=True, exist_ok=True)
        save_to.write_text(program, encoding="utf-8")
        print(paint(f"\nSaved complete program to: {save_to}", "green"))


def program_pause() -> str:
    try:
        value = input(
            paint("\nEnter=back to structure menu  B=previous  0=exit: ", "bold")
        ).strip()
    except (EOFError, KeyboardInterrupt):
        return EXIT
    if value == "0":
        return EXIT
    if value.lower() in {"b", "back"}:
        return BACK
    return BACK


def show_live_event(event: dict[str, Any]) -> None:
    if USE_COLOR and sys.stdout.isatty():
        sys.stdout.write("\033[2J\033[H")
    heading(f"LIVE STEP {event.get('step', '?')}: {event.get('kind', 'event').upper()}")
    print(paint("Function", "cyan", "bold") + f": {event.get('function', '')}")
    print(paint("Line", "cyan", "bold") + f": {event.get('line', '')}")
    print(paint("Source", "magenta", "bold") + f": {event.get('source', '')}")
    if event.get("explanation"):
        print(paint("Why", "green", "bold") + f": {event['explanation']}")
    print(paint("Call stack", "blue", "bold"))
    for frame in event.get("stack", []):
        print("  " + frame)
    print(paint("Live locals / data", "green", "bold"))
    locals_value = event.get("locals", {})
    if not locals_value:
        print("  (none visible)")
    for name, value in locals_value.items():
        print(f"  {name:<18} = {value}")
    if event.get("heap"):
        print(paint("Heap/state", "green", "bold") + f": {event['heap']}")
    print(
        paint("Process RSS", "green", "bold")
        + f": {format_bytes(RUNTIME.process_rss_bytes())}"
    )


def live_execute(
    item: dict[str, Any],
    language: str,
    *,
    delay: float = 0.75,
    manual: bool = False,
    show_raw: bool = False,
) -> dict[str, Any]:
    label = LANGUAGE_LABELS[language]
    source = language_program(language, item["id"])
    heading(f"LIVE {label.upper()} EXECUTION: {item['name']}")
    print(
        paint("What is traced", "cyan", "bold")
        + ": function calls, source lines, repeated loop lines, local data, "
          "returns, call stack, and process memory."
    )

    callback_events = 0
    auto_pacing = not manual
    display_enabled = True

    def callback(event: dict[str, Any]) -> None:
        nonlocal callback_events, auto_pacing, display_enabled
        if not display_enabled:
            return
        callback_events += 1
        show_live_event(event)
        if not auto_pacing:
            try:
                command = input(
                    paint("Enter=next instruction  A=auto  0=stop live display: ", "bold")
                ).strip().lower()
            except (EOFError, KeyboardInterrupt):
                command = "a"
            if command == "a":
                auto_pacing = True
            if command == "0":
                display_enabled = False
                auto_pacing = True
        elif delay:
            time.sleep(delay)

    if language == "python":
        result = run_python(source, callback=callback)
    elif language == "java":
        print(paint("Launching javac + JDB breakpoints...", "yellow"))
        result = run_java(source, callback=callback)
    else:
        print(paint("Launching C++ compiler + debugger...", "yellow"))
        result = run_cpp(source)
        if not result.get("ok") and "No C++17" in result.get("error", ""):
            operation = next(
                (candidate for candidate in ("insert", "push", "run", "build")
                 if candidate in item["operations"]),
                item["operations"][0],
            )
            trace = RUNTIME.reference_trace({
                "structure": item["id"],
                "operation": operation,
                "value": 42,
                "index": 2,
                "initial": [3, 7, 12, 18, 25],
            })
            result = engine_trace_as_live(
                trace,
                tool="C++ conceptual live trace (native compiler unavailable)",
            )
        if language == "cpp":
            for event in result.get("events", []):
                callback(event)

    heading("LIVE PROGRAM RESULT")
    print(paint("Language", "green", "bold") + f": {label}")
    print(paint("Tool", "green", "bold") + f": {result.get('tool', '')}")
    print(
        paint("Success", "green" if result.get("ok") else "red", "bold")
        + f": {result.get('ok', False)}"
    )
    print(
        paint("Events", "green", "bold")
        + f": {len(result.get('events', [])) or callback_events}"
    )
    output = result.get("program_output") or result.get("output")
    if result.get("program_output"):
        print(paint("\nPROGRAM OUTPUT", "cyan", "bold"))
        print(result["program_output"])
    elif output and (
        language == "python" or not result.get("events") or show_raw or not result.get("ok")
    ):
        print(paint("\nPROGRAM / DEBUGGER OUTPUT", "cyan", "bold"))
        print(output)
    if result.get("error"):
        print(paint("\nERROR / TOOL DIAGNOSTIC", "red", "bold"))
        print(result["error"])
    return result


def interactive_language(language: str) -> str:
    label = LANGUAGE_LABELS[language]
    while True:
        selected_group = menu(
            f"{label} Manual Data Structure Programs",
            [
                (f"{group['name']} ({len(group['items'])} programs)", group)
                for group in RUNTIME.CATALOG["groups"]
            ],
        )
        if selected_group == EXIT:
            return EXIT
        if selected_group == BACK:
            return BACK
        while True:
            item = menu(
                selected_group["name"],
                [
                    (f"{structure['name']} [{structure['kind']}]", structure)
                    for structure in selected_group["items"]
                ],
            )
            if item == EXIT:
                return EXIT
            if item == BACK:
                break
            while True:
                mode = menu(
                    f"{item['name']} - choose how to learn",
                    [
                        (f"View complete {label} program and use cases", "program"),
                        (f"Live execute the complete {label} sample line-by-line", "live"),
                        ("Run and debug with custom value/index inputs", "debug"),
                    ],
                )
                if mode == EXIT:
                    return EXIT
                if mode == BACK:
                    break
                if mode == "program":
                    show_complete_program(item, language)
                    result = program_pause()
                    if result == EXIT:
                        return EXIT
                    continue
                if mode == "live":
                    pace = menu(
                        "Live instruction speed",
                        [
                            ("One line at a time - press Enter for next", "manual"),
                            ("Slow - 0.8 seconds per instruction", 0.8),
                            ("Medium - 0.35 seconds per instruction", 0.35),
                            ("Fast - no delay", 0.0),
                        ],
                    )
                    if pace == EXIT:
                        return EXIT
                    if pace == BACK:
                        continue
                    live_execute(
                        item,
                        language,
                        delay=0.0 if pace == "manual" else float(pace),
                        manual=pace == "manual",
                    )
                    result = program_pause()
                    if result == EXIT:
                        return EXIT
                    continue
                operation = menu(
                    f"{item['name']} - choose operation",
                    [(value.replace("_", " ").title(), value) for value in item["operations"]],
                )
                if operation == EXIT:
                    return EXIT
                if operation == BACK:
                    break
                custom = collect_custom_inputs(item, operation)
                if custom == EXIT:
                    return EXIT
                auto = menu(
                    "Trace playback",
                    [
                        ("Pause after every step (recommended for learning)", False),
                        ("Auto-play at 0.4 seconds per step", True),
                    ],
                )
                if auto == EXIT:
                    return EXIT
                if auto == BACK:
                    break
                payload = RUNTIME.validate_payload({
                    "structure": item["id"],
                    "operation": operation,
                    "value": custom["value"],
                    "index": custom["index"],
                    "initial": custom["initial"],
                })
                result = play_debug_trace(item, payload, auto=bool(auto), delay=0.4)
                if result == EXIT:
                    return EXIT
                action = menu(
                    "Program complete",
                    [
                        ("Run this program again", "rerun"),
                        ("Choose another operation", "operations"),
                        ("Back to this structure group", "structures"),
                    ],
                )
                if action == EXIT:
                    return EXIT
                if action == BACK or action == "structures":
                    break
                if action == "operations":
                    continue
                if action == "rerun":
                    result = play_debug_trace(item, payload, auto=bool(auto), delay=0.4)
                    if result == EXIT:
                        return EXIT


def interactive() -> int:
    while True:
        language = menu(
            "Choose program language",
            [
                ("Latest Updates - official docs and release notes", "latest"),
                ("C++ (25 complete programs)", "cpp"),
                ("Java (25 complete programs)", "java"),
                ("Python (25 complete programs)", "python"),
            ],
            back=False,
        )
        if language == EXIT:
            return 0
        if language == "latest":
            print(format_latest_updates(check_latest_updates()))
            input("\nEnter to return to the menu: ")
            continue
        result = interactive_language(str(language))
        if result == EXIT:
            return 0


def list_programs(language: str) -> None:
    heading(f"All {LANGUAGE_LABELS[language]} manual programs")
    for group in RUNTIME.CATALOG["groups"]:
        print(paint(f"\n[{group['name']}]", "cyan", "bold"))
        for item in group["items"]:
            print(f"  {item['id']:<22} {item['name']:<28} operations: {', '.join(item['operations'])}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List every manual program.")
    parser.add_argument("--language", choices=sorted(LANGUAGE_LABELS), default="cpp",
                        help="Language for complete-program display.")
    parser.add_argument("--structure", choices=sorted(RUNTIME.STRUCTURES), help="Run one structure directly.")
    parser.add_argument("--operation", help="Operation to execute with --structure.")
    parser.add_argument("--value", type=int, default=42)
    parser.add_argument("--index", type=int, default=2)
    parser.add_argument("--initial", default="3,7,12,18,25", help="Comma-separated integers.")
    parser.add_argument("--auto", action="store_true", help="Do not pause between steps.")
    parser.add_argument("--live", action="store_true",
                        help="Execute the complete selected-language program with live tracing.")
    parser.add_argument("--live-delay", type=float, default=0.75,
                        help="Seconds between live source-line events (default: 0.75).")
    parser.add_argument("--live-manual", action="store_true",
                        help="Wait for Enter after every live source line.")
    parser.add_argument("--raw-debug", action="store_true",
                        help="Print raw JDB/GDB output after live tracing.")
    parser.add_argument("--delay", type=float, default=0.15, help="Seconds between auto-play steps.")
    parser.add_argument("--show-program", action="store_true", help="Print the complete C++ program for --structure.")
    parser.add_argument("--save-program", type=Path, help="Save the complete C++ program to this path.")
    parser.add_argument("--latest", action="store_true",
                        help="Check a bounded set of official updates with cache fallback.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if sys.version_info < (3, 10):
        print(
            f"Python 3.10+ is required; found {sys.version.split()[0]}. "
            "Use a user-local Python installation.",
            file=sys.stderr,
        )
        return 2
    if args.latest:
        print(format_latest_updates(check_latest_updates()))
        return 0
    if args.list:
        list_programs(args.language)
        return 0
    if args.structure:
        item = RUNTIME.STRUCTURES[args.structure]
        if args.show_program or args.save_program:
            show_complete_program(item, args.language, save_to=args.save_program)
            return 0
        if args.live:
            result = live_execute(
                item,
                args.language,
                delay=max(0.0, args.live_delay),
                manual=args.live_manual,
                show_raw=args.raw_debug,
            )
            return 0 if result.get("ok") else 3
        RUNTIME.AppState.engine, RUNTIME.AppState.warning = RUNTIME.build_native()
        if RUNTIME.AppState.warning:
            print(paint("Notice: " + RUNTIME.AppState.warning, "yellow"))
        operation = args.operation or item["operations"][0]
        try:
            initial = [int(value.strip()) for value in args.initial.split(",") if value.strip()]
            payload = RUNTIME.validate_payload({
                "structure": args.structure,
                "operation": operation,
                "value": args.value,
                "index": args.index,
                "initial": initial,
            })
        except ValueError as exc:
            print(paint(f"Error: {exc}", "red"), file=sys.stderr)
            return 2
        result = play_debug_trace(
            item, payload, auto=True if args.auto else False, delay=max(0.0, args.delay)
        )
        return 130 if result == EXIT else 0
    if args.show_program or args.save_program:
        print(paint("Error: --show-program and --save-program require --structure.", "red"),
              file=sys.stderr)
        return 2
    RUNTIME.AppState.engine, RUNTIME.AppState.warning = RUNTIME.build_native()
    if RUNTIME.AppState.warning:
        print(paint("Notice: " + RUNTIME.AppState.warning, "yellow"))
    return interactive()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nGoodbye.")
        raise SystemExit(130)
