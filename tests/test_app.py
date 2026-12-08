from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from unittest import mock
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SPEC = importlib.util.spec_from_file_location("dsvl_run", ROOT / "run.py")
assert SPEC and SPEC.loader
APP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(APP)
from programs.catalog import PROGRAMS
from programs.languages import LANGUAGE_PROGRAMS
from programs.live_debugger import run_java, run_python

MANUAL_SPEC = importlib.util.spec_from_file_location("dsvl_manual", ROOT / "runManually.py")
assert MANUAL_SPEC and MANUAL_SPEC.loader
MANUAL = importlib.util.module_from_spec(MANUAL_SPEC)
MANUAL_SPEC.loader.exec_module(MANUAL)


class DataStructuresVisualLearningTests(unittest.TestCase):
    def test_catalog_has_complete_groups(self) -> None:
        structures = [
            item for group in APP.CATALOG["groups"] for item in group["items"]
        ]
        self.assertEqual(len(APP.CATALOG["groups"]), 7)
        self.assertEqual(len(structures), 25)
        self.assertEqual(len({item["id"] for item in structures}), 25)
        for item in structures:
            self.assertTrue(item["summary"])
            self.assertTrue(item["useCases"])
            self.assertTrue(item["operations"])
            self.assertTrue(item["complexity"])

    def test_every_operation_produces_trace(self) -> None:
        for structure in APP.STRUCTURES.values():
            for operation in structure["operations"]:
                with self.subTest(structure=structure["id"], operation=operation):
                    payload = {
                        "structure": structure["id"],
                        "operation": operation,
                        "value": 9,
                        "index": 2,
                        "initial": [3, 7, 12, 18, 25],
                    }
                    trace = APP.reference_trace(payload)
                    self.assertTrue(trace["steps"])
                    self.assertIn("metrics", trace["steps"][0])
                    self.assertIn("state", trace["steps"][-1])
                    json.dumps(trace)
        heap_trace = APP.reference_trace({
            "structure": "heap",
            "operation": "insert",
            "value": 4,
            "index": -1,
            "initial": [3, 7, 12],
        })
        self.assertGreater(heap_trace["totals"]["comparisons"], 0)
        self.assertTrue(any(step["kind"] == "compare" for step in heap_trace["steps"]))

    def test_out_of_range_insert_explains_actual_index(self) -> None:
        trace = APP.reference_trace({
            "structure": "vector",
            "operation": "insert",
            "value": 42,
            "index": 67,
            "initial": [3, 7, 12, 18, 25],
        })
        self.assertEqual(trace["finalState"], [3, 7, 12, 18, 25, 42])
        explanations = " ".join(step["explanation"] for step in trace["steps"])
        self.assertIn("index 67", explanations)
        self.assertIn("index 5", explanations)
        self.assertIn("append to the end", explanations)
        self.assertTrue(all(
            "before_state" in step and "after_state" in step
            for step in trace["steps"]
        ))

    def test_custom_input_prompt_explains_vector_positions(self) -> None:
        with mock.patch(
            "builtins.input",
            side_effect=["3,7,12,18,25", "42", "67"],
        ):
            payload = MANUAL.collect_custom_inputs(
                APP.STRUCTURES["vector"], "insert"
            )
        self.assertEqual(payload["initial"], [3, 7, 12, 18, 25])
        self.assertEqual(payload["value"], 42)
        self.assertEqual(payload["index"], 67)

    def test_payload_rejects_invalid_structure_and_types(self) -> None:
        with self.assertRaises(ValueError):
            APP.validate_payload({"structure": "unknown", "operation": "insert"})
        with self.assertRaises(ValueError):
            APP.validate_payload({
                "structure": "array",
                "operation": "insert",
                "value": "9",
                "initial": [],
            })

    def test_port_fallback_is_dynamic(self) -> None:
        occupied = ThreadingHTTPServer(("127.0.0.1", 0), APP.Handler)
        occupied_port = occupied.server_address[1]
        try:
            server = None
            try:
                server, selected = APP.create_server(occupied_port, strict=False)
                self.assertNotEqual(selected, occupied_port)
            finally:
                if server:
                    server.server_close()
            with self.assertRaises(RuntimeError):
                APP.create_server(occupied_port, strict=True)
        finally:
            occupied.server_close()

    def test_environment_report_has_portability_details(self) -> None:
        report = APP.environment_report()
        self.assertIn("python_supported", report)
        self.assertIn("build_directory_writable", report)
        self.assertIn("installation_hints", report)
        self.assertTrue(report["build_directory_writable"])

    def test_local_http_api(self) -> None:
        previous_engine = APP.AppState.engine
        APP.AppState.engine = None
        server = ThreadingHTTPServer(("127.0.0.1", 0), APP.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with urllib.request.urlopen(f"{base}/api/status", timeout=5) as response:
                status = json.load(response)
            self.assertIn(status["engine"], {"cplusplus", "python-reference"})
            with urllib.request.urlopen(f"{base}/api/catalog", timeout=5) as response:
                catalog = json.load(response)
            catalog_items = [
                item for group in catalog["groups"] for item in group["items"]
            ]
            expected_ids = {
                item["id"]
                for group in APP.CATALOG["groups"]
                for item in group["items"]
            }
            self.assertEqual({item["id"] for item in catalog_items}, expected_ids)
            with mock.patch.object(APP, "check_latest_updates", return_value={
                "academy": "test", "checked_at": "now", "status": "fallback",
                "online": False, "sources": [], "limitation": "test",
            }):
                with urllib.request.urlopen(f"{base}/api/latest-updates", timeout=5) as response:
                    self.assertEqual(json.load(response)["status"], "fallback")
            with urllib.request.urlopen(
                f"{base}/api/program?language=java&structure=singly_linked_list",
                timeout=5,
            ) as response:
                program = json.load(response)
            self.assertEqual(program["label"], "Java")
            self.assertIn("class Main", program["source"])
            live_request = urllib.request.Request(
                f"{base}/api/live",
                data=json.dumps({
                    "language": "python",
                    "structure": "queue",
                }).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(live_request, timeout=20) as response:
                live = json.load(response)
            self.assertTrue(live["ok"])
            self.assertGreater(len(live["events"]), 5)
            self.assertTrue(any(event["kind"] == "loop" for event in live["events"]))
            cpp_live_request = urllib.request.Request(
                f"{base}/api/live",
                data=json.dumps({
                    "language": "cpp",
                    "structure": "vector",
                }).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(cpp_live_request, timeout=20) as response:
                cpp_live = json.load(response)
            self.assertTrue(cpp_live["ok"])
            self.assertTrue(cpp_live["events"])
            request = urllib.request.Request(
                f"{base}/api/execute",
                data=json.dumps({
                    "structure": "singly_linked_list",
                    "operation": "insert",
                    "value": 9,
                    "index": 2,
                    "initial": [3, 7, 12],
                }).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=5) as response:
                trace = json.load(response)
            self.assertTrue(trace["steps"])
            self.assertEqual(trace["structure"], "singly_linked_list")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
            APP.AppState.engine = previous_engine

    def test_manual_debugger_direct_trace(self) -> None:
        completed = subprocess.run(
            [
                sys.executable, str(ROOT / "runManually.py"),
                "--structure", "singly_linked_list",
                "--operation", "insert",
                "--value", "42",
                "--index", "1",
                "--initial", "3,7,12",
                "--auto",
                "--delay", "0",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("PROGRAM DEBUG:", completed.stdout)
        self.assertIn("CALL STACK", completed.stdout)
        self.assertIn("LOGICAL HEAP / STORAGE", completed.stdout)
        self.assertIn("Rewire pointers", completed.stdout)
        self.assertIn("Final state", completed.stdout)

    def test_browser_launcher_delegates_to_existing_app(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(ROOT / "runManuallyUi.py"), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report["groups"], 7)
        self.assertEqual(report["structures"], 25)

    def test_cpp_live_mode_never_returns_error_without_compiler(self) -> None:
        completed = subprocess.run(
            [
                sys.executable, str(ROOT / "runManually.py"),
                "--language", "cpp",
                "--structure", "vector",
                "--live",
                "--live-delay", "0",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("Success: True", completed.stdout)
        self.assertNotIn("No C++17 g++/clang++ compiler is available.", completed.stdout)

    def test_manual_debugger_lists_all_programs(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(ROOT / "runManually.py"), "--list"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("All C++ manual programs", completed.stdout)
        self.assertIn("bloom_filter", completed.stdout)
        self.assertIn("singly_linked_list", completed.stdout)

    def test_every_structure_has_complete_cpp_program(self) -> None:
        self.assertEqual(set(PROGRAMS), set(APP.STRUCTURES))
        for structure_id, program in PROGRAMS.items():
            with self.subTest(structure=structure_id):
                self.assertIn("int main", program)
                self.assertIn("#include", program)
                self.assertGreater(program.count("\n"), 8)
                self.assertNotIn("cout << '\n';", program)

    def test_every_language_has_all_complete_programs(self) -> None:
        for language, programs in LANGUAGE_PROGRAMS.items():
            self.assertEqual(set(programs), set(APP.STRUCTURES))
            for structure_id, program in programs.items():
                with self.subTest(language=language, structure=structure_id):
                    self.assertTrue(program.strip())
                    if language == "python":
                        compile(program, f"{structure_id}.py", "exec")
                    elif language == "java":
                        self.assertIn("class Main", program)
                    else:
                        self.assertIn("int main()", program)

    def test_all_python_programs_execute(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for structure_id, program in LANGUAGE_PROGRAMS["python"].items():
                with self.subTest(structure=structure_id):
                    source = root / f"{structure_id}.py"
                    source.write_text(program, encoding="utf-8")
                    completed = subprocess.run(
                        [sys.executable, str(source)],
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=10,
                    )
                    self.assertEqual(
                        completed.returncode,
                        0,
                        completed.stderr or completed.stdout,
                    )

    def test_python_live_tracer_reports_lines_locals_and_loops(self) -> None:
        result = run_python(LANGUAGE_PROGRAMS["python"]["queue"])
        self.assertTrue(result["ok"])
        self.assertTrue(any(event["kind"] == "loop" for event in result["events"]))
        self.assertTrue(any(event["locals"] for event in result["events"]))
        self.assertIn("parse", result["output"])

    def test_java_jdb_reports_breakpoint_events_when_available(self) -> None:
        if not APP.shutil.which("jdb") or not APP.shutil.which("javac"):
            self.skipTest("JDB/JDK is not available on this machine")
        result = run_java(LANGUAGE_PROGRAMS["java"]["stack"], max_steps=20)
        self.assertTrue(result["ok"], result["error"])
        self.assertGreater(len(result["events"]), 1)
        self.assertTrue(any(event["function"] == "main" for event in result["events"]))
        self.assertTrue(any(event["locals"] for event in result["events"]))
        self.assertIn("12", result.get("program_output", ""))
        self.assertNotIn("Breakpoint hit:", result.get("program_output", ""))

    def test_all_java_programs_compile_when_javac_exists(self) -> None:
        javac = APP.shutil.which("javac")
        java = APP.shutil.which("java")
        if not javac or not java:
            self.skipTest("javac/java is not available on this machine")
        with tempfile.TemporaryDirectory() as temporary:
            for structure_id, program in LANGUAGE_PROGRAMS["java"].items():
                with self.subTest(structure=structure_id):
                    folder = Path(temporary) / structure_id
                    folder.mkdir()
                    source = folder / "Main.java"
                    source.write_text(program, encoding="utf-8")
                    completed = subprocess.run(
                        [javac, str(source)],
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=30,
                    )
                    self.assertEqual(
                        completed.returncode,
                        0,
                        completed.stderr or completed.stdout,
                    )
                    executed = subprocess.run(
                        [java, "-cp", str(folder), "Main"],
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=10,
                    )
                    self.assertEqual(
                        executed.returncode,
                        0,
                        executed.stderr or executed.stdout,
                    )

    def test_manual_debugger_prints_and_saves_program(self) -> None:
        completed = subprocess.run(
            [
                sys.executable, str(ROOT / "runManually.py"),
                "--structure", "singly_linked_list",
                "--show-program",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("COMPLETE C++ PROGRAM:", completed.stdout)
        self.assertIn("Use cases", completed.stdout)
        self.assertIn("int main()", completed.stdout)
        with tempfile.TemporaryDirectory() as temporary:
            saved = Path(temporary) / "linked.cpp"
            completed = subprocess.run(
                [
                    sys.executable, str(ROOT / "runManually.py"),
                    "--structure", "singly_linked_list",
                    "--show-program",
                    "--save-program", str(saved),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(saved.exists())
            self.assertIn("int main()", saved.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
