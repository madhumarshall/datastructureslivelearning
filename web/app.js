"use strict";

const state = {
  catalog: null,
  structure: null,
  group: null,
  trace: null,
  step: -1,
  timer: null,
  audio: false,
  status: null,
  language: "cpp"
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));
const escapeHtml = (value) => String(value).replace(/[&<>"']/g, character => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[character]));
const bytes = (value) => {
  if (!value) return "0 B";
  const units = ["B", "KiB", "MiB", "GiB"];
  let amount = Number(value);
  let unit = 0;
  while (amount >= 1024 && unit < units.length - 1) { amount /= 1024; unit += 1; }
  return `${amount.toFixed(unit ? 1 : 0)} ${units[unit]}`;
};

function toast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(toast.timeout);
  toast.timeout = setTimeout(() => element.classList.remove("show"), 3600);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: options.body ? {"Content-Type": "application/json"} : undefined,
    ...options
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

async function boot() {
  try {
    [state.catalog, state.status] = await Promise.all([api("/api/catalog"), api("/api/status")]);
    $("#engine-badge").textContent = state.status.native ? "C++ native engine" : "Python reference engine";
    if (state.status.warning) toast(state.status.warning);
    renderCatalog();
    const first = state.catalog.groups[0].items[0];
    selectStructure(state.catalog.groups[0], first);
  } catch (error) {
    toast(`Could not start: ${error.message}`);
  }
}

function renderCatalog(filter = "") {
  const container = $("#catalog");
  container.innerHTML = "";
  const query = filter.trim().toLowerCase();
  for (const group of state.catalog.groups) {
    const items = group.items.filter(item =>
      !query || `${group.name} ${item.name} ${item.summary} ${item.useCases.join(" ")}`.toLowerCase().includes(query)
    );
    if (!items.length) continue;
    const wrapper = document.createElement("section");
    wrapper.className = "catalog-group";
    wrapper.innerHTML = `<button class="group-title"><span>${group.name}</span><span>${items.length}</span></button>`;
    for (const item of items) {
      const button = document.createElement("button");
      button.className = "catalog-item";
      button.dataset.structure = item.id;
      button.innerHTML = `${item.name}<small>${item.operations.length}</small>`;
      button.addEventListener("click", () => selectStructure(group, item));
      wrapper.appendChild(button);
    }
    container.appendChild(wrapper);
  }
}

function selectStructure(group, item) {
  stopPlayback();
  state.group = group;
  state.structure = item;
  state.trace = null;
  state.step = -1;
  $("#welcome").hidden = true;
  $("#workspace").hidden = false;
  $("#breadcrumbs").textContent = `${group.name} / ${item.name}`;
  $("#topic-group").textContent = group.name;
  $("#topic-name").textContent = item.name;
  $("#topic-summary").textContent = item.summary;
  $("#overview-description").textContent = item.summary;
  $("#primary-complexity").textContent = `${Object.keys(item.complexity)[0]}: ${Object.values(item.complexity)[0]}`;
  $("#operation-list").innerHTML = item.operations.map(value => `<span class="chip">${value.replaceAll("_", " ")}</span>`).join("");
  $("#use-case-list").innerHTML = item.useCases.map(value => `<li>${value}</li>`).join("");
  $("#complexity-grid").innerHTML = complexityMarkup(item.complexity);
  $("#learn-complexity").innerHTML = complexityMarkup(item.complexity);
  $("#visual-kind").textContent = item.kind.replaceAll("_", " ");
  const graph = item.kind === "graph" || item.kind === "graph_matrix";
  $("#value-label").textContent = graph ? "Start vertex / data value" : "Data value";
  $("#index-label").textContent = graph ? "Optional traversal metadata" : "Position (0 = first; size = end)";
  loadProgram();
  $("#operation").innerHTML = item.operations.map(value => `<option value="${value}">${value.replaceAll("_", " ")}</option>`).join("");
  updateInputGuide();
  $("#learning-points").innerHTML = [
    `Watch ${item.kind.replaceAll("_", " ")} state transition and invariant preservation.`,
    "Compare active cells, allocations, and logical memory between steps.",
    "Use Previous/Next to inspect pointer, parent/child, or bucket changes slowly.",
    "Enable narration to hear each transition while watching it."
  ].map(value => `<li>${value}</li>`).join("");
  $("#walkthrough").innerHTML = [
    "Choose an operation and initial values.",
    "Run the operation on the selected C++ structure model.",
    "Play, pause, or step through the emitted trace.",
    "Inspect highlighted memory and pseudocode.",
    "Compare the final state with complexity and use cases."
  ].map(value => `<li>${value}</li>`).join("");
  $$(".catalog-item").forEach(element => element.classList.toggle("active", element.dataset.structure === item.id));
  clearTrace();
  switchTab("overview");
  document.title = `${item.name} - Data Structures Visual Learning`;
}

async function loadProgram() {
  if (!state.structure) return;
  $("#program-title").textContent = `Complete ${state.language === "cpp" ? "C++" : state.language === "java" ? "Java" : "Python"} program`;
  $("#complete-program").textContent = "Loading...";
  try {
    const result = await api(
      `/api/program?language=${encodeURIComponent(state.language)}&structure=${encodeURIComponent(state.structure.id)}`
    );
    $("#complete-program").textContent = result.source;
  } catch (error) {
    $("#complete-program").textContent = `Could not load program: ${error.message}`;
  }
}

function complexityMarkup(complexity) {
  return Object.entries(complexity).map(([key, value]) =>
    `<div class="complexity-item"><span>${key}</span><strong>${value}</strong></div>`
  ).join("");
}

function switchTab(name) {
  $$(".tab").forEach(button => button.classList.toggle("active", button.dataset.tab === name));
  $$(".tab-panel").forEach(panel => panel.classList.toggle("active", panel.id === `tab-${name}`));
}

async function runTrace() {
  if (!state.structure) return;
  const initial = $("#initial-input").value.split(",").map(value => value.trim()).filter(Boolean).map(Number);
  if (initial.some(Number.isNaN) || initial.length > 100) {
    toast("Initial values must be a comma-separated list of at most 100 integers.");
    return;
  }
  const value = Number($("#value-input").value);
  const index = Number($("#index-input").value);
  $("#run-button").disabled = true;
  $("#run-button").textContent = "Tracing...";
  try {
    state.trace = await api("/api/execute", {
      method: "POST",
      body: JSON.stringify({
        structure: state.structure.id,
        operation: $("#operation").value,
        value,
        index,
        initial
      })
    });
    state.step = 0;
    renderStep();
    switchTab("visualizer");
    toast(`${state.trace.engine}: ${state.trace.steps.length} steps generated`);
  } catch (error) {
    toast(error.message);
  } finally {
    $("#run-button").disabled = false;
    $("#run-button").textContent = "Run C++ trace";
  }
}

function clearTrace() {
  state.trace = null;
  state.step = -1;
  $("#visualization").innerHTML = '<div class="muted-text">Run an operation to create its visual trace.</div>';
  $("#step-kind").textContent = "Ready";
  $("#step-title").textContent = "Run an operation";
  $("#step-description").textContent = "The trace will explain allocations, pointer changes, comparisons, and the resulting state.";
  $("#pseudocode").textContent = "state = current_elements";
  $("#memory-rows").innerHTML = "";
  $("#allocation-events").innerHTML = '<div class="muted-text">No trace yet.</div>';
  updateMetrics(null);
}

function updateInputGuide() {
  if (!state.structure) return;
  const graph = state.structure.kind === "graph" || state.structure.kind === "graph_matrix";
  const initial = $("#initial-input").value.split(",").map(value => value.trim()).filter(Boolean);
  const index = Number($("#index-input").value);
  const value = Number($("#value-input").value);
  if (graph) {
    const count = Math.max(4, initial.length);
    const actual = Math.min(Math.max(value, 0), count - 1);
    $("#input-guide").textContent =
      `Value ${value} is a graph vertex ID (vertices are 0..${count - 1}). ` +
      (actual === value ? `Traversal starts at vertex ${value}.` : `It will start at vertex ${actual}.`);
    return;
  }
  const operation = $("#operation").value;
  const positionOps = ["insert", "remove", "update", "union", "find"];
  if (positionOps.includes(operation)) {
    const actual = Math.min(Math.max(index, 0), initial.length);
    const action = operation === "insert"
      ? (actual === index ? `Insert ${value} at position ${actual}.`
        : `Position ${index} is outside 0..${initial.length}; use position ${actual}, which means append at the end.`)
      : `Use position ${index} for ${operation}.`;
    $("#input-guide").textContent =
      `${operation === "insert" ? `Current values: [${initial.join(", ")}]. ` : ""}` +
      `${action} The data value ${value} is not a vertex or memory address.`;
  } else {
    $("#input-guide").textContent =
      `Value ${value} is the data processed by ${operation}; no position is required.`;
  }
}

function currentStep() {
  if (!state.trace || state.step < 0) return null;
  return state.trace.steps[Math.min(state.step, state.trace.steps.length - 1)];
}

function renderStep() {
  const step = currentStep();
  if (!step) return;
  $("#metric-step").textContent = `${state.step + 1} / ${state.trace.steps.length}`;
  $("#step-kind").textContent = step.kind.toUpperCase();
  $("#step-title").textContent = step.title;
  $("#step-description").textContent = step.explanation
    ? `${step.description}\n\n${step.explanation}`
    : step.description;
  $("#pseudocode").textContent = step.pseudocode;
  updateMetrics(step);
  renderVisualization(step);
  renderMemory(step);
  renderEvents();
  if (state.audio) speakStep();
}

function updateMetrics(step) {
  const metrics = step?.metrics || {};
  $("#metric-elapsed").textContent = `${Number(metrics.elapsedMs || 0).toFixed(3)} ms`;
  $("#metric-cpu").textContent = `${Number(metrics.cpuMs || 0).toFixed(2)} ms`;
  $("#metric-rss").textContent = bytes(metrics.rssBytes);
  $("#metric-memory").textContent = bytes(metrics.logicalBytes);
  $("#metric-comparisons").textContent = metrics.comparisons || 0;
}

function renderVisualization(step) {
  const host = $("#visualization");
  host.innerHTML = "";
  const values = step.state || [];
  const highlights = new Set(step.highlights || []);
  const kind = state.structure.kind;
  if (kind === "stack") renderStack(host, values, highlights);
  else if (kind === "hash") renderHash(host, values, highlights);
  else if (kind === "tree" || kind === "heap" || kind === "trie") renderTree(host, values, highlights, kind);
  else if (kind === "graph") renderGraph(host, values, highlights);
  else if (kind === "graph_matrix") renderMatrix(host, values, highlights);
  else if (kind === "disjoint" || kind === "tree_array" || kind === "skip_list") renderIndexed(host, values, highlights, kind);
  else renderLinear(host, values, highlights, kind);
}

function renderLinear(host, values, highlights, kind) {
  const row = document.createElement("div");
  row.className = "linear-row";
  values.forEach((value, index) => {
    const node = makeNode(value, index, highlights.has(index));
    row.appendChild(node);
    if (index < values.length - 1 || kind === "circular") row.appendChild(makeArrow(kind === "circular" && index === values.length - 1 ? "↺" : kind.includes("linked") ? "→" : ""));
  });
  host.appendChild(row);
}

function renderStack(host, values, highlights) {
  const stack = document.createElement("div");
  stack.className = "stack-column";
  values.forEach((value, index) => {
    const node = makeNode(value, index, highlights.has(index));
    node.innerHTML += `<span class="index">${index === values.length - 1 ? "TOP" : `index ${index}`}</span>`;
    stack.appendChild(node);
  });
  host.appendChild(stack);
}

function renderHash(host, values, highlights) {
  const grid = document.createElement("div");
  grid.className = "bucket-grid";
  for (let bucket = 0; bucket < 8; bucket += 1) {
    const panel = document.createElement("div");
    panel.className = "bucket";
    panel.innerHTML = `<div class="bucket-title">bucket ${bucket}</div><div class="bucket-values"></div>`;
    const content = panel.querySelector(".bucket-values");
    values.forEach((value, index) => {
      if (Math.abs(value) % 8 === bucket) {
        const item = document.createElement("span");
        item.className = `mini-node ${highlights.has(index) || highlights.has(bucket) ? "active" : ""}`;
        item.textContent = value;
        content.appendChild(item);
      }
    });
    grid.appendChild(panel);
  }
  host.appendChild(grid);
}

function svgElement(name, attributes = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function renderTree(host, values, highlights, kind) {
  const width = Math.max(560, Math.min(980, values.length * 105));
  const height = Math.max(250, Math.ceil(Math.log2(values.length + 1)) * 92 + 70);
  const svg = svgElement("svg", {viewBox: `0 0 ${width} ${height}`, width, height});
  values.forEach((value, index) => {
    if (index === 0) return;
    const parent = Math.floor((index - 1) / 2);
    const from = treePoint(index, values.length, width);
    const to = treePoint(parent, values.length, width);
    svg.appendChild(svgElement("line", {
      x1: to.x, y1: to.y, x2: from.x, y2: from.y,
      class: `edge ${highlights.has(index) ? "active" : ""}`
    }));
  });
  values.forEach((value, index) => {
    const point = treePoint(index, values.length, width);
    const group = svgElement("g", {class: `svg-node ${highlights.has(index) ? "active" : ""}`});
    group.appendChild(svgElement("circle", {cx: point.x, cy: point.y, r: 25}));
    const text = svgElement("text", {x: point.x, y: point.y});
    text.textContent = value;
    group.appendChild(text);
    svg.appendChild(group);
  });
  if (kind === "heap" || kind === "tree_array") {
    const label = document.createElement("div");
    label.className = "chip-row";
    label.innerHTML = values.map((value, index) => `<span class="chip ${highlights.has(index) ? "active" : ""}">[${index}] ${value}</span>`).join("");
    host.appendChild(label);
  }
  host.appendChild(svg);
}

function treePoint(index, count, width) {
  const depth = Math.floor(Math.log2(index + 1));
  const levelMax = 2 ** depth;
  const column = index - (levelMax - 1);
  return {x: width * ((column + 0.5) / levelMax), y: 45 + depth * 86};
}

function renderGraph(host, values, highlights) {
  const count = Math.max(4, Number($("#initial-input").value.split(",").filter(Boolean).length) || 5);
  const width = 680, height = 420, cx = width / 2, cy = height / 2, radius = 150;
  const svg = svgElement("svg", {viewBox: `0 0 ${width} ${height}`, width, height});
  const points = Array.from({length: count}, (_, index) => {
    const angle = -Math.PI / 2 + index * Math.PI * 2 / count;
    return {x: cx + Math.cos(angle) * radius, y: cy + Math.sin(angle) * radius};
  });
  const edges = points.map((_, index) => [index, (index + 1) % count]).concat([[0, Math.floor(count / 2)]]);
  edges.forEach(([a, b]) => svg.appendChild(svgElement("line", {
    x1: points[a].x, y1: points[a].y, x2: points[b].x, y2: points[b].y,
    class: `edge ${highlights.has(a) || highlights.has(b) ? "active" : ""}`
  })));
  const visited = new Set(values);
  points.forEach((point, index) => {
    const group = svgElement("g", {class: `svg-node ${visited.has(index) || highlights.has(index) ? "active" : ""}`});
    group.appendChild(svgElement("circle", {cx: point.x, cy: point.y, r: 28}));
    const text = svgElement("text", {x: point.x, y: point.y});
    text.textContent = index;
    group.appendChild(text);
    svg.appendChild(group);
  });
  host.appendChild(svg);
}

function renderMatrix(host, values, highlights) {
  const count = Math.max(4, Number($("#initial-input").value.split(",").filter(Boolean).length) || 5);
  const table = document.createElement("table");
  table.className = "memory-table";
  let html = "<thead><tr><th>V</th>";
  for (let i = 0; i < count; i += 1) html += `<th>${i}</th>`;
  html += "</tr></thead><tbody>";
  for (let row = 0; row < count; row += 1) {
    html += `<tr><th>${row}</th>`;
    for (let col = 0; col < count; col += 1) {
      const edge = col === (row + 1) % count || row === (col + 1) % count;
      html += `<td class="${highlights.has(row) || values.includes(row) ? "active" : ""}">${edge ? 1 : 0}</td>`;
    }
    html += "</tr>";
  }
  table.innerHTML = html + "</tbody>";
  host.appendChild(table);
}

function renderIndexed(host, values, highlights, kind) {
  const container = document.createElement("div");
  container.className = "linear-row";
  values.forEach((value, index) => {
    const node = makeNode(kind === "disjoint" ? `${index}→${value}` : value, index, highlights.has(index));
    container.appendChild(node);
  });
  host.appendChild(container);
}

function makeNode(value, index, active) {
  const node = document.createElement("div");
  node.className = `node ${active ? "active" : ""}`;
  node.textContent = value;
  const label = document.createElement("span");
  label.className = "index";
  label.textContent = `index ${index}`;
  node.appendChild(label);
  return node;
}

function makeArrow(symbol = "→") {
  const arrow = document.createElement("span");
  arrow.className = "arrow";
  arrow.textContent = symbol;
  return arrow;
}

function renderMemory(step) {
  const rows = $("#memory-rows");
  rows.innerHTML = step.state.map((value, index) => `
    <tr class="${(step.highlights || []).includes(index) ? "active" : ""}">
      <td>${index}</td>
      <td><code>0x${(0x1000 + index * 8).toString(16).toUpperCase()}</code></td>
      <td>${value}</td>
      <td>${(step.highlights || []).includes(index) ? step.kind : "idle"}</td>
    </tr>
  `).join("");
}

function renderEvents() {
  const host = $("#allocation-events");
  host.innerHTML = state.trace.steps.slice(0, state.step + 1).map(step =>
    `<div class="event ${step.kind}"><strong>${step.step}. ${step.title}</strong><span>${step.metrics.allocations} allocations · ${step.metrics.comparisons} comparisons</span></div>`
  ).join("");
}

function nextStep() {
  if (!state.trace) return;
  state.step = Math.min(state.step + 1, state.trace.steps.length - 1);
  renderStep();
  if (state.step >= state.trace.steps.length - 1) stopPlayback();
}

function previousStep() {
  if (!state.trace) return;
  state.step = Math.max(0, state.step - 1);
  renderStep();
}

function play() {
  if (!state.trace) return;
  if (state.step >= state.trace.steps.length - 1) state.step = -1;
  stopPlayback(false);
  $("#play-button").textContent = "Pause";
  state.timer = setInterval(nextStep, Number($("#speed-input").value));
  nextStep();
}

function stopPlayback(resetLabel = true) {
  if (state.timer) clearInterval(state.timer);
  state.timer = null;
  window.speechSynthesis?.cancel();
  if (resetLabel) $("#play-button").textContent = "Play";
}

function speakStep() {
  if (!("speechSynthesis" in window)) {
    toast("Speech synthesis is not available in this browser.");
    return;
  }
  const step = currentStep();
  if (!step) return;
  window.speechSynthesis.cancel();
  const message = new SpeechSynthesisUtterance(`${step.title}. ${step.description}. ${step.pseudocode}`);
  message.rate = 0.92;
  window.speechSynthesis.speak(message);
}

async function exitSession() {
  if (!confirm("End this localhost session? You can restart it later with python run.py.")) return;
  stopPlayback();
  try { await api("/api/exit", {method: "POST"}); } catch (_) {}
  document.body.innerHTML = "<main style='padding:80px;text-align:center;color:#e5e7eb;background:#070b14;min-height:100vh'><h1>Session ended</h1><p>The local server is stopping. You may close this tab.</p></main>";
}

$("#structure-search").addEventListener("input", event => renderCatalog(event.target.value));
$("#operation").addEventListener("change", updateInputGuide);
$("#value-input").addEventListener("input", updateInputGuide);
$("#index-input").addEventListener("input", updateInputGuide);
$("#initial-input").addEventListener("input", updateInputGuide);
$("#program-language").addEventListener("change", event => {
  state.language = event.target.value;
  loadProgram();
});
$("#copy-program").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("#complete-program").textContent);
    toast("Complete program copied.");
  } catch (_) {
    toast("Clipboard permission was denied. Select and copy the code manually.");
  }
});
$("#live-program").addEventListener("click", async () => {
  if (!state.structure) return;
  const button = $("#live-program");
  button.disabled = true;
  button.textContent = "Tracing...";
  $("#live-program-result").hidden = false;
  $("#live-program-events").innerHTML = '<div class="muted-text">Compiling/running the selected language...</div>';
  try {
    const result = await api("/api/live", {
      method: "POST",
      body: JSON.stringify({language: state.language, structure: state.structure.id})
    });
    $("#live-program-events").innerHTML = "";
    const events = (result.events || []).slice(0, 100);
    if (!events.length) {
      $("#live-program-events").innerHTML = `<div class="muted-text">No line events were available.</div>`;
    }
    for (const event of events) {
      const item = document.createElement("div");
      item.className = `event ${event.kind}`;
      item.innerHTML = `
        <strong>${event.step}. ${event.function}() at line ${event.line}</strong>
        <span>${event.source}</span>
        <div class="live-event-locals">${Object.entries(event.locals || {}).map(([key, value]) => `${key} = ${value}`).join("\n")}</div>
      `;
      $("#live-program-events").appendChild(item);
      $("#live-program-events").lastElementChild?.scrollIntoView({behavior: "smooth", block: "nearest"});
      await new Promise(resolve => setTimeout(resolve, 600));
    }
    if ((result.events || []).length > events.length) {
      const note = document.createElement("div");
      note.className = "muted-text";
      note.textContent = `Showing the first ${events.length} of ${result.events.length} events.`;
      $("#live-program-events").appendChild(note);
    }
    $("#live-program-output").textContent = [
      `Tool: ${result.tool}`,
      `Success: ${result.ok}`,
      result.program_output || ((!result.events?.length || !result.ok) ? (result.output || "") : ""),
      result.error || ""
    ].filter(Boolean).join("\n\n");
    toast(result.ok ? "Live execution completed." : "Live execution returned a tool diagnostic.");
  } catch (error) {
    $("#live-program-events").innerHTML = "";
    $("#live-program-output").textContent = error.message;
    toast(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "Live execute and trace";
  }
});
$("#run-button").addEventListener("click", runTrace);
$("#next-button").addEventListener("click", nextStep);
$("#previous-button").addEventListener("click", previousStep);
$("#reset-button").addEventListener("click", () => { if (state.trace) { state.step = 0; renderStep(); } });
$("#play-button").addEventListener("click", () => state.timer ? stopPlayback() : play());
$("#speed-input").addEventListener("input", event => {
  $("#speed-label").textContent = `${(Number(event.target.value) / 1000).toFixed(1)}s`;
  if (state.timer) play();
});
$("#speak-step").addEventListener("click", speakStep);
$("#audio-toggle").addEventListener("click", () => {
  state.audio = !state.audio;
  $("#audio-toggle").textContent = state.audio ? "Audio on" : "Audio off";
  $("#audio-toggle").setAttribute("aria-pressed", String(state.audio));
  if (state.audio) speakStep(); else window.speechSynthesis?.cancel();
});
$("#open-visualizer").addEventListener("click", () => switchTab("visualizer"));
$("#latest-updates-close").addEventListener("click", () => $("#latest-updates-dialog").close());
$("#latest-updates-button").addEventListener("click", async () => {
  const dialog = $("#latest-updates-dialog");
  const content = $("#latest-updates-content");
  content.innerHTML = "<p>Checking official sources...</p>";
  dialog.showModal();
  try {
    const updates = await api("/api/latest-updates");
    content.innerHTML = `
      <div class="updates-head"><h2>Latest Updates</h2>
      <strong class="${updates.online ? "updates-online" : "updates-fallback"}">${escapeHtml(updates.status.toUpperCase())}</strong></div>
      <p class="muted-text">Checked at ${escapeHtml(updates.checked_at)}</p>
      ${updates.sources.map(source => `
        <section class="updates-source">
          <strong class="${source.status === "online" ? "updates-online" : "updates-fallback"}">
            ${escapeHtml(source.status.toUpperCase())} · ${escapeHtml(source.name)}
          </strong>
          ${source.latest_release ? `<p><b>Latest release:</b> ${escapeHtml(source.latest_release)}</p>` : ""}
          <p><b>What changed:</b> ${escapeHtml(source.what_changed)}</p>
          <p><b>Why it matters:</b> ${escapeHtml(source.why_it_matters)}</p>
          <p><b>Learn next:</b> ${escapeHtml(source.learn_next)}</p>
          <a href="${escapeHtml(source.url)}" target="_blank" rel="noreferrer">Official source</a>
          ${source.release_url && source.release_url !== source.url ? ` · <a href="${escapeHtml(source.release_url)}" target="_blank" rel="noreferrer">Release notes</a>` : ""}
        </section>`).join("")}
      <p class="muted-text">${escapeHtml(updates.limitation)}</p>`;
  } catch (error) {
    content.innerHTML = `<p>Updates could not be checked: ${escapeHtml(error.message)}</p>`;
  }
});
$("#back-button").addEventListener("click", () => {
  stopPlayback();
  $("#workspace").hidden = true;
  $("#welcome").hidden = false;
  document.title = "Data Structures Visual Learning";
  $("#structure-search").focus();
});
$("#exit-button").addEventListener("click", exitSession);
$$(".tab").forEach(button => button.addEventListener("click", () => switchTab(button.dataset.tab)));
window.addEventListener("beforeunload", () => window.speechSynthesis?.cancel());
boot();
