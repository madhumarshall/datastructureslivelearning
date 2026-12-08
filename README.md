# Data Structures Visual Learning

A dark-mode browser visualizer for learning data structures in C++. It contains 25 structures across seven groups, including arrays, linked lists, stacks, queues, hash tables, trees, heaps, tries, graphs, range trees, union-find, Bloom filters, and skip lists.

## One command

Run everything from the project folder:

```bash
python run.py
```

Windows PowerShell/Git Bash:

```powershell
cd C:\Agents\DataStructuresVisualLearning
python run.py
```

The normalized browser launcher names are also supported:

```powershell
python .\runManuallyUi.py
```

```bash
./runManuallyUi.sh
```

Both commands delegate to the existing `run.py` launcher, including its native
engine build, fallback mode, catalog, server, and browser behavior. The shell
entry point invokes the Python file through Python, avoiding direct execution
permission errors. For a headless or startup-only check:

```bash
python runManuallyUi.py --check
python runManuallyUi.py --port 8765 --no-browser
```

Ubuntu:

```bash
cd /mnt/c/Agents/DataStructuresVisualLearning
./run.py
./runManually.py
./runManuallyUi.sh
# Permission-safe fallback:
bash ./runManuallyUi.sh
```

`run.py` (and the thin `runManuallyUi.py` wrapper):

1. Validates the catalog.
2. Detects a user-accessible C++17 compiler.
3. Builds the native engine into `.build/` when possible.
4. Starts a server bound only to `127.0.0.1`.
5. Opens the default browser.
6. Stops cleanly with **Exit / End session** or `Ctrl+C`.

No third-party Python or JavaScript package is required. The app uses only the Python standard library and browser APIs.

## Latest Updates

Choose **Latest Updates** in the browser, choose it in the terminal manual, or
run either direct command:

```bash
python run.py --latest
python runManually.py --latest
```

The checker uses only the Python standard library and a bounded set of three
official/current C++, Python collections, and Java utility collections sources.
It records checked-at UTC time, distinguishes online from cached/local fallback,
and explains verified changes, why they matter, and what to learn next. If a
source does not provide structured release information, no release or feature
is inferred.

## Native C++ mode and reference mode

The preferred mode is a native C++ trace engine. On a machine with `g++`, `clang++`, `c++`, or an MSVC `cl` developer environment available on `PATH`, `run.py` compiles `engine/main.cpp` automatically into `.build/`.

If no compiler is available, the single command still works in clearly labeled **Python reference mode**. That mode follows the same step schema and browser animations but cannot report C++ process metrics. Native CPU/RSS measurements become available after a compiler is added and the application is restarted.

Check the selected mode:

```bash
python run.py --check
```

For complete environment/version diagnostics:

```bash
python run.py --doctor
```

The doctor report includes operating system, architecture, Python version, compiler/CMake
availability, native/reference mode, writable build directory, and OS-specific setup guidance.
The application has no pip/npm packages to install.

Check every displayed standalone C++ example with the detected C++17 compiler:

```bash
python run.py --validate-programs
```

Require native C++:

```bash
python run.py --require-native
```

Build without starting the browser server:

```bash
python run.py --build-only
```

Start the server without opening a browser:

```bash
python run.py --no-browser
```

The server command remains local-only and never installs packages automatically.

## Portability behavior

- The requested localhost port is used when available; otherwise `run.py` selects the next free port unless `--strict-port` is supplied.
- Build output is written under the project `.build/` directory. If that location is not writable, the launcher automatically tries the user's AppData/XDG cache and then a user temp directory.
- Native compilation is optional. Missing or failing C++ toolchains fall back to a clearly labeled reference trace engine, so the browser remains usable.
- Browser launch failure is not fatal; the command prints the localhost URL.
- Python 3.10+ is checked explicitly with a clear setup message.
- User paths are resolved at runtime and no administrator-only path is written.
- Windows, Git Bash, and Ubuntu use the same Python entry point and catalog.

## Manual command-line debugger

To inspect the main logic without the browser:

```bash
python runManually.py
```

The CLI begins with a language menu:

1. C++ - 25 complete programs
2. Java - 25 complete programs
3. Python - 25 complete programs

After selecting a language, it shows the same seven groups and 25 data structures. For each
structure, choose:

1. Complete language-specific program and use cases.
2. Live execution with real function/line/loop/local tracing for the selected language.
3. The shared operation visualizer trace.

After selecting an operation, the trace shows:

- Main logic, dispatch handler, watched variables, loops, invariant, and complexity.
- Complete standalone C++ program with line numbers and practical use cases.
- Live-execute the complete selected C++/Java/Python program and trace functions, source lines,
  repeated loops, local data, stack frames, returns, heap state, and debugger output.
- C++ source handler location.
- Live pseudocode and state for every step.
- Conceptual call stack and logical heap/storage addresses.
- Comparison, allocation, logical-byte, process RSS, and CPU metrics.
- Final state and practical use cases.
- Back and Exit at every menu level.

Direct single-program mode is useful for repeatable debugging:

```bash
python runManually.py --list --language cpp
python runManually.py --list --language java
python runManually.py --list --language python
python runManually.py --language cpp --structure singly_linked_list --show-program
python runManually.py --language java --structure heap --show-program
python runManually.py --language python --structure bfs --show-program --save-program C:\temp\bfs_demo.py
python runManually.py --language python --structure queue --live
python runManually.py --language java --structure stack --live
python runManually.py --language cpp --structure heap --live
python runManually.py --language python --structure queue --live --live-delay 0.8
python runManually.py --language java --structure stack --live --live-manual
python runManually.py --structure singly_linked_list --operation insert --value 42 --index 2 --auto
python runManually.py --structure heap --operation insert --initial 3,7,12 --value 4 --auto --delay 0
```

The manual runner uses the same C++ engine as the browser when available and clearly labels reference mode otherwise.

## Browser experience

For every selected topic:

- Dark default theme with responsive cards and SVG/DOM visuals.
- Overview, Visualizer, Memory & CPU, and Complexity & Use Cases tabs.
- C++/Java/Python complete-program selector and copyable source in the Overview tab.
- Live execute and trace button for the selected complete program language.
- Browser live traces display one instruction at a time (about 0.6 seconds each) instead of dumping all events together.
- Dynamic list, pointer, stack, queue, hash bucket, tree, heap, graph, matrix, range-tree, and disjoint-set views.
- Play, pause, previous, next, reset, and speed controls.
- Highlighted allocations, comparisons, active/freed slots, and pointer transitions.
- Current operation step, narration, pseudocode, and operation history.
- Conceptual logical addresses and estimated element memory.
- Actual native process CPU/RAM when using the C++ engine.
- Audio descriptions through the browser Speech Synthesis API.
- Breadcrumbs, catalog Back navigation, and Exit / End session controls.

Audio is opt-in and all narration is generated locally by the browser.

## Structure groups

1. Linear Structures
2. Stacks and Queues
3. Hashing and Lookup
4. Trees and Heaps
5. Graphs and Traversal
6. Range Queries and Disjoint Sets
7. Probabilistic and Advanced

The catalog currently contains 25 structures. Group and topic descriptions, complexity, operations, and use cases are maintained in `data/catalog.json`.

## Architecture

- `run.py`: the single build/server/browser launcher.
- `runManually.py`: interactive command-line logic, call-stack, heap, and loop debugger.
- `engine/main.cpp`: C++ trace engine.
- `data/catalog.json`: grouped curriculum and metadata.
- `web/index.html`: dark-mode application shell.
- `web/styles.css`: visual system and responsive layout.
- `web/app.js`: animation, tabs, audio, and controls.
- `tests/test_app.py`: catalog, trace, validation, and localhost API tests.
- `programs/catalog.py`: complete standalone C++ examples for every structure.
- `programs/java_catalog.py`: complete standalone Java examples for every structure.
- `programs/python_catalog.py`: complete standalone Python examples for every structure.
- `programs/languages.py`: language-to-program catalog routing.
- `programs/live_debugger.py`: Python `sys.settrace`, Java JDB, and C++ GDB live execution adapters.

The browser sends approved numeric state to `/api/execute`. `run.py` validates the structure/operation and runs either the C++ executable or reference implementation. No remote API is called.

Live complete-program execution uses the language's available local tooling:

- Python: built-in `sys.settrace`; no optional debugger is needed.
- Java: `javac` plus `jdb` for line breakpoints, stack, and locals. Without `jdb`, the
  program still runs normally and reports that line tracing is unavailable.
- C++: g++/clang++ plus GDB for line breakpoints, stack, and locals. Without the
  compiler/debugger, the UI reports the exact missing tool instead of failing silently.

## Requirements

- Python 3.10 or newer.
- A modern browser supporting JavaScript.
- Optional C++17 compiler for native C++ metrics.
- Ubuntu/Git Bash/PowerShell terminal.

## Tests

```bash
python -m unittest discover -s tests -v
node --check web/app.js
python run.py --check
python run.py --doctor
python run.py --validate-programs
```
