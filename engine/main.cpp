#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <list>
#include <map>
#include <numeric>
#include <queue>
#include <set>
#include <sstream>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

#ifdef _WIN32
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#include <unistd.h>
#endif

struct Options {
  std::string structure = "array";
  std::string operation = "insert";
  int value = 8;
  int index = -1;
  std::vector<int> initial{3, 7, 12, 18, 25};
};

std::string escape_json(const std::string& value) {
  std::ostringstream output;
  for (unsigned char c : value) {
    switch (c) {
      case '"': output << "\\\""; break;
      case '\\': output << "\\\\"; break;
      case '\n': output << "\\n"; break;
      case '\r': output << "\\r"; break;
      case '\t': output << "\\t"; break;
      default:
        if (c < 0x20) output << "\\u" << std::hex << std::setw(4) << std::setfill('0') << static_cast<int>(c);
        else output << static_cast<char>(c);
    }
  }
  return output.str();
}

std::string array_json(const std::vector<int>& values) {
  std::ostringstream output;
  output << "[";
  for (std::size_t i = 0; i < values.size(); ++i) {
    if (i) output << ",";
    output << values[i];
  }
  output << "]";
  return output.str();
}

std::vector<int> parse_values(const std::string& input) {
  if (input.empty()) return {};
  std::vector<int> result;
  std::stringstream stream(input);
  std::string item;
  while (std::getline(stream, item, ',')) {
    try {
      result.push_back(std::stoi(item));
    } catch (...) {
    }
  }
  return result;
}

std::uint64_t rss_bytes() {
#ifdef _WIN32
  PROCESS_MEMORY_COUNTERS counters{};
  if (GetProcessMemoryInfo(GetCurrentProcess(), &counters, sizeof(counters))) return counters.WorkingSetSize;
  return 0;
#else
  long pages = 0;
  std::ifstream status("/proc/self/statm");
  long ignored = 0;
  if (status >> ignored >> pages) {
    return static_cast<std::uint64_t>(pages) * static_cast<std::uint64_t>(sysconf(_SC_PAGESIZE));
  }
  return 0;
#endif
}

double cpu_milliseconds() {
#ifdef _WIN32
  FILETIME creation, exit, kernel, user;
  if (GetProcessTimes(GetCurrentProcess(), &creation, &exit, &kernel, &user)) {
    ULARGE_INTEGER k;
    k.LowPart = kernel.dwLowDateTime;
    k.HighPart = kernel.dwHighDateTime;
    ULARGE_INTEGER u;
    u.LowPart = user.dwLowDateTime;
    u.HighPart = user.dwHighDateTime;
    return static_cast<double>(k.QuadPart + u.QuadPart) / 10000.0;
  }
  return 0.0;
#else
  return static_cast<double>(clock()) * 1000.0 / static_cast<double>(CLOCKS_PER_SEC);
#endif
}

class Trace {
 public:
  explicit Trace(std::string structure, std::string operation)
      : structure_(std::move(structure)), operation_(std::move(operation)) {}

  void add(const std::string& kind, const std::string& title, const std::string& detail,
           const std::string& pseudocode, const std::vector<int>& state,
           const std::vector<int>& highlights = {}, std::uint64_t logical_bytes = 0) {
    last_state_ = state;
    auto now = std::chrono::steady_clock::now();
    double elapsed = std::chrono::duration<double, std::milli>(now - last_).count();
    last_ = now;
    std::ostringstream event;
    event << "{\"step\":" << steps_.size() + 1
          << ",\"kind\":\"" << escape_json(kind)
          << "\",\"title\":\"" << escape_json(title)
          << "\",\"description\":\"" << escape_json(detail)
          << "\",\"pseudocode\":\"" << escape_json(pseudocode)
          << "\",\"state\":" << array_json(state)
          << ",\"highlights\":" << array_json(highlights)
          << ",\"metrics\":{\"elapsedMs\":" << elapsed
          << ",\"cpuMs\":" << cpu_milliseconds()
          << ",\"rssBytes\":" << rss_bytes()
          << ",\"logicalBytes\":" << logical_bytes
          << ",\"comparisons\":" << comparisons_
          << ",\"allocations\":" << allocations_ << "}}";
    steps_.push_back(event.str());
  }

  void compare() { ++comparisons_; }
  void allocate() { ++allocations_; }
  int comparisons() const { return comparisons_; }
  int allocations() const { return allocations_; }

  std::string output(const std::string& summary) const {
    std::ostringstream output;
    output << "{\"engine\":\"cplusplus\",\"structure\":\"" << escape_json(structure_)
           << "\",\"operation\":\"" << escape_json(operation_)
           << "\",\"summary\":\"" << escape_json(summary)
           << "\",\"finalState\":" << array_json(last_state_)
           << ",\"totals\":{\"comparisons\":" << comparisons_
           << ",\"allocations\":" << allocations_
           << ",\"rssBytes\":" << rss_bytes()
           << ",\"cpuMs\":" << cpu_milliseconds()
           << "},\"steps\":[";
    for (std::size_t i = 0; i < steps_.size(); ++i) {
      if (i) output << ",";
      output << steps_[i];
    }
    output << "]}";
    return output.str();
  }

 private:
  std::string structure_;
  std::string operation_;
  std::vector<std::string> steps_;
  int comparisons_ = 0;
  int allocations_ = 0;
  std::chrono::steady_clock::time_point last_ = std::chrono::steady_clock::now();
  std::vector<int> last_state_;
};

bool parse_arguments(int argc, char** argv, Options& options) {
  for (int i = 1; i < argc; ++i) {
    std::string argument = argv[i];
    auto next = [&]() -> std::string {
      if (i + 1 >= argc) return {};
      return argv[++i];
    };
    if (argument == "--structure") options.structure = next();
    else if (argument == "--operation") options.operation = next();
    else if (argument == "--value") options.value = std::stoi(next());
    else if (argument == "--index") options.index = std::stoi(next());
    else if (argument == "--initial") options.initial = parse_values(next());
    else if (argument == "--help") {
      std::cout << "dsvl_engine --structure array --operation insert --value 8 --index 1 --initial 3,7,12\n";
      return false;
    }
  }
  return true;
}

int bounded_index(int requested, std::size_t size, bool allow_end = true) {
  int maximum = static_cast<int>(size) - (allow_end ? 0 : 1);
  if (maximum < 0) maximum = 0;
  if (requested < 0) return allow_end ? maximum : 0;
  return std::max(0, std::min(requested, maximum));
}

void linear_operation(Trace& trace, Options& options) {
  std::vector<int> values = options.initial;
  trace.add("read", "Starting state", "The current logical elements are copied into the visual trace.",
            "state = current_elements", values, {}, values.size() * sizeof(int));
  if (options.operation == "search" || options.operation == "peek" || options.operation == "find") {
    int found = -1;
    for (std::size_t i = 0; i < values.size(); ++i) {
      trace.compare();
      trace.add("compare", "Compare value", "Check whether this node equals the requested value.",
                "if state[i] == target", values, {static_cast<int>(i)}, values.size() * sizeof(int));
      if (values[i] == options.value) {
        found = static_cast<int>(i);
        trace.add("found", "Match found", "The target is present at this index.", "return i", values, {found},
                  values.size() * sizeof(int));
        break;
      }
    }
    if (found < 0) trace.add("missing", "Value not present", "Every element was checked; the target is absent.",
                             "return not_found", values);
  } else if (options.operation == "pop" || options.operation == "dequeue" ||
             options.operation == "pop_front" || options.operation == "remove" ||
             options.operation == "pop_back") {
    if (values.empty()) {
      trace.add("warning", "Underflow", "There is no element to remove.", "if empty: stop", values);
      return;
    }
    int index = options.operation == "pop_back" ? static_cast<int>(values.size()) - 1
             : options.operation == "pop" ? static_cast<int>(values.size()) - 1
             : options.operation == "remove" ? bounded_index(options.index, values.size(), false)
             : 0;
    trace.add("select", "Select removal point", "Mark the element that will be detached or erased.",
              "node = state[index]", values, {index}, values.size() * sizeof(int));
    if (options.structure == "vector") {
      trace.allocate();
      trace.add("allocate", "Reserve stable view", "A transient view records the dynamic-array shift.",
                "reserve state before erase", values, {index}, values.size() * sizeof(int));
    }
    values.erase(values.begin() + index);
    for (int i = index; i < static_cast<int>(values.size()); ++i) {
      trace.add("shift", "Shift references", "Subsequent storage or links move left by one slot.",
                "state[i] = state[i + 1]", values, {i}, values.size() * sizeof(int));
    }
    trace.add("complete", "Removal complete", "The logical container no longer contains the removed element.",
              "size--", values, {}, values.size() * sizeof(int));
  } else {
    int index;
    if (options.operation == "push_back" || options.operation == "enqueue") index = static_cast<int>(values.size());
    else if (options.operation == "push_front") index = 0;
    else if (options.operation == "push" || options.operation == "pop") index = static_cast<int>(values.size());
    else index = bounded_index(options.index, values.size());
    trace.allocate();
    trace.add("allocate", "Allocate or reserve slot", "Create storage for the new element or node.",
              "allocate node/slot", values, {}, values.size() * sizeof(int));
    values.insert(values.begin() + index, options.value);
    trace.add("write", "Write value", "Store the value at the selected logical position.",
              "state[index] = value", values, {index}, values.size() * sizeof(int));
    if (options.structure.find("list") != std::string::npos || options.structure == "skip_list") {
      trace.add("link", "Rewire pointers", "Update neighboring next/previous references to preserve the sequence.",
                "previous.next = new; new.next = next", values, {index}, values.size() * sizeof(int));
    }
    trace.add("complete", "Insertion complete", "The container invariant is restored.", "size++",
              values, {index}, values.size() * sizeof(int));
  }
}

void hash_operation(Trace& trace, const Options& options) {
  const int buckets = 8;
  std::vector<int> state;
  state.reserve(options.initial.size());
  for (int value : options.initial) state.push_back(value);
  trace.add("read", "Read hash table", "Each non-empty value is associated with a bucket index.",
            "table = current buckets", state);
  int bucket = (options.value % buckets + buckets) % buckets;
  trace.add("hash", "Compute hash", "Map the key to one of eight bucket indices.",
            "bucket = hash(key) % bucket_count", state, {bucket});
  if (options.operation == "search") {
    bool found = false;
    for (std::size_t i = 0; i < state.size(); ++i) {
      trace.compare();
      trace.add("compare", "Probe collision chain", "Compare the chain entry with the requested key.",
                "entry = bucket.chain; compare key", state, {static_cast<int>(i)});
      if (state[i] == options.value) { found = true; break; }
    }
    trace.add(found ? "found" : "missing", found ? "Key found" : "Key absent",
              found ? "The matching key is in the bucket chain." : "The key was not present after chain traversal.",
              "return result", state);
  } else if (options.operation == "remove") {
    auto found = std::find(state.begin(), state.end(), options.value);
    if (found == state.end()) trace.add("missing", "Key absent", "No entry needs removal.", "return not_found", state);
    else {
      int position = static_cast<int>(std::distance(state.begin(), found));
      state.erase(found);
      trace.add("unlink", "Unlink entry", "Remove the matching node from its collision chain.",
                "bucket.chain.remove(key)", state, {position}, state.size() * sizeof(int));
    }
  } else {
    trace.allocate();
    state.push_back(options.value);
    trace.add("insert", "Insert into bucket", "Append to the bucket chain or initialize a new entry.",
              "bucket.chain.append(key,value)", state, {static_cast<int>(state.size()) - 1}, state.size() * sizeof(int));
    trace.add("complete", "Lookup table updated", "The key can now be found in the selected bucket.",
              "table[bucket] = entry", state, {bucket});
  }
}

void tree_operation(Trace& trace, const Options& options) {
  std::vector<int> state = options.initial;
  trace.add("read", "Load tree state", "The heap-indexed representation is displayed as a tree.",
            "root = state[0]", state);
  if (options.structure == "heap") {
    if (options.operation == "peek") {
      if (!state.empty()) trace.add("found", "Read root", "The root has the highest priority.", "return state[0]",
                                    state, {0});
      return;
    }
    if (options.operation == "remove") {
      if (state.empty()) return;
      std::swap(state.front(), state.back());
      trace.add("swap", "Move last node to root", "Swap so the removed root is at the last index.",
                "swap(root,last)", state, {0, static_cast<int>(state.size()) - 1});
      state.pop_back();
      for (std::size_t i = 0; i * 2 + 1 < state.size();) {
        std::size_t child = i * 2 + 1;
        if (child + 1 < state.size() && state[child + 1] < state[child]) ++child;
        trace.compare();
        if (state[i] <= state[child]) break;
        std::swap(state[i], state[child]);
        trace.add("sift", "Restore heap order", "Swap parent and child until each parent has priority.",
                  "while parent > child: swap", state, {static_cast<int>(i), static_cast<int>(child)});
        i = child;
      }
    } else {
      trace.allocate();
      state.push_back(options.value);
      int index = static_cast<int>(state.size()) - 1;
      trace.add("insert", "Append leaf", "Insert at the end to preserve the complete-tree shape.",
                "heap.append(value)", state, {index});
      while (index > 0) {
        int parent = (index - 1) / 2;
        trace.compare();
        if (state[parent] <= state[index]) break;
        std::swap(state[parent], state[index]);
        trace.add("bubble", "Bubble upward", "Move the new value toward the root while priority is stronger.",
                  "swap(node,parent)", state, {parent, index});
        index = parent;
      }
    }
    return;
  }
  if (options.operation == "search" || options.operation == "find") {
    std::vector<int> sorted = state;
    std::sort(sorted.begin(), sorted.end());
    int low = 0, high = static_cast<int>(sorted.size()) - 1;
    while (low <= high) {
      int middle = (low + high) / 2;
      trace.compare();
      trace.add("compare", "Compare node key", "Move left, right, or stop after comparing with the current key.",
                "compare target with node.key", sorted, {middle});
      if (sorted[middle] == options.value) break;
      if (sorted[middle] < options.value) low = middle + 1;
      else high = middle - 1;
    }
  } else if (options.operation == "remove" && !state.empty()) {
    auto found = std::find(state.begin(), state.end(), options.value);
    if (found != state.end()) {
      int position = static_cast<int>(std::distance(state.begin(), found));
      state.erase(found);
      trace.add("unlink", "Detach node", "Reconnect affected branches while preserving the tree rule.",
                "replace or relink subtree", state, {std::min(position, static_cast<int>(state.size()) - 1)});
    }
  } else {
    trace.allocate();
    state.push_back(options.value);
    trace.add("insert", "Attach node", "Place the node at the correct child position.",
              "root = insert(root,key)", state, {static_cast<int>(state.size()) - 1});
    if (options.structure == "avl" || options.operation == "balance") {
      trace.add("height", "Recalculate heights", "Compare left and right subtree heights from the new leaf upward.",
                "balance = height(left)-height(right)", state);
      std::sort(state.begin(), state.end());
      trace.add("rotate", "Rebalance if needed", "A rotation keeps the AVL height difference within one.",
                "node = rotate(node)", state);
    }
  }
}

void graph_operation(Trace& trace, const Options& options) {
  int vertex_count = std::max(4, static_cast<int>(options.initial.size()));
  std::vector<int> visited;
  std::vector<std::pair<int,int>> edges;
  for (int i = 0; i < vertex_count; ++i) edges.push_back({i, (i + 1) % vertex_count});
  edges.push_back({0, vertex_count / 2});
  trace.add("build", "Build graph view", "Create vertices and the sample edge set.",
            "V = vertices; E = edges", std::vector<int>(vertex_count), {});
  if (options.operation == "dfs") {
    std::vector<bool> seen(static_cast<std::size_t>(vertex_count), false);
    std::vector<int> stack{0};
    while (!stack.empty()) {
      int current = stack.back(); stack.pop_back();
      if (seen[current]) continue;
      seen[current] = true; visited.push_back(current);
      trace.add("visit", "Visit vertex", "Pop the deepest pending vertex and record it as visited.",
                "v = stack.pop(); visited[v] = true", visited, {current});
      for (auto edge : edges) {
        int next = edge.first == current ? edge.second : edge.second == current ? edge.first : -1;
        if (next >= 0 && !seen[next]) stack.push_back(next);
      }
    }
  } else {
    std::vector<bool> seen(static_cast<std::size_t>(vertex_count), false);
    std::queue<int> queue;
    queue.push(std::min(std::max(options.value, 0), vertex_count - 1));
    while (!queue.empty()) {
      int current = queue.front(); queue.pop();
      if (seen[current]) continue;
      seen[current] = true; visited.push_back(current);
      trace.add("visit", "Visit vertex", "Dequeue the next vertex and discover its neighbors.",
                "v = queue.pop(); visited[v] = true", visited, {current});
      for (auto edge : edges) {
        int next = edge.first == current ? edge.second : edge.second == current ? edge.first : -1;
        if (next >= 0 && !seen[next]) queue.push(next);
      }
    }
  }
  trace.add("complete", "Traversal complete", "All reachable vertices were processed.",
            "return visited_order", visited);
}

void range_operation(Trace& trace, const Options& options) {
  std::vector<int> state = options.initial;
  if (options.structure == "union_find") {
    int n = std::max(6, static_cast<int>(state.size()));
    state.resize(static_cast<std::size_t>(n));
    std::iota(state.begin(), state.end(), 0);
    trace.add("build", "Initialize sets", "Each element starts as its own representative.",
              "parent[i] = i", state);
    int left = std::min(std::max(options.value, 0), n - 1);
    int right = std::min(std::max(options.index < 0 ? 1 : options.index, 0), n - 1);
    trace.add("find", "Find representative", "Follow parent links for both selected elements.",
              "rootA = find(a); rootB = find(b)", state, {left, right});
    state[right] = state[left];
    trace.add("union", "Join sets", "Point one representative at the other.",
              "parent[rootB] = rootA", state, {left, right});
    return;
  }
  int n = static_cast<int>(state.size());
  if (options.operation == "update" && n > 0) {
    int index = bounded_index(options.index, state.size(), false);
    state[index] = options.value;
    trace.add("update", "Update leaf", "Change the source value and begin propagating the aggregate.",
              "base[index] = value", state, {index});
    while (index > 0) {
      index /= 2;
      trace.compare();
      trace.add("propagate", "Recompute parent", "Combine child aggregates as the update moves to the root.",
                "tree[node] = combine(left,right)", state, {index});
    }
  } else if (options.operation == "search") {
    int total = 0;
    for (int i = 0; i < n; ++i) {
      total += state[i];
      trace.compare();
      trace.add("query", "Read covered segment", "Add an interval contribution to the running aggregate.",
                "result += segment_value", state, {i});
    }
    trace.add("complete", "Range result", "The aggregate is ready after covered nodes were combined.",
              "return result", state);
  } else {
    trace.add("build", "Build aggregate nodes", "Combine leaves bottom-up into a balanced query structure.",
              "build(node,left,right)", state);
    trace.add("complete", "Index ready", "The tree now supports logarithmic point/range operations.",
              "root = combine(children)", state);
  }
}

Options normalized_options(Options options) {
  if (options.initial.empty()) options.initial = {3, 7, 12, 18, 25};
  return options;
}

int main(int argc, char** argv) {
  Options options;
  if (!parse_arguments(argc, argv, options)) return 0;
  options = normalized_options(std::move(options));
  Trace trace(options.structure, options.operation);
  std::string summary;

  if (options.structure.find("graph") != std::string::npos || options.structure == "bfs" || options.structure == "dfs") {
    graph_operation(trace, options);
    summary = "Graph traversal events show queued or stacked vertex discovery.";
  } else if (options.structure == "binary_tree" || options.structure == "bst" || options.structure == "avl" ||
             options.structure == "heap" || options.structure == "trie") {
    tree_operation(trace, options);
    summary = "Tree/heap operation emitted allocation, comparison, and rebalance events.";
  } else if (options.structure == "segment_tree" || options.structure == "fenwick_tree" ||
             options.structure == "union_find") {
    range_operation(trace, options);
    summary = "Range or partition operation updated its compact index.";
  } else if (options.structure.find("hash") != std::string::npos || options.structure == "bloom_filter") {
    hash_operation(trace, options);
    summary = "Hash operation mapped a key to a bucket and handled lookup/collision state.";
  } else {
    linear_operation(trace, options);
    summary = "Container operation emitted reads, allocations, shifts, links, or comparisons.";
  }
  if (!trace.output(summary).empty()) {
    std::cout << trace.output(summary);
  }
  return 0;
}
