// ---------------------------------------------------------------------------
// HDA graph-loading template (given verbatim to the Harness Developing Agent).
// Input format (stdin):
//   line 1 : n m directed weighted      (directed, weighted are 0/1)
//   next m : u v        (weighted == 0)   or   u v w   (weighted == 1)
//            nodes are 0 .. n-1, no self-loops, no duplicate edges
//            (for directed graphs u->v and v->u may both appear)
//   last   : k q1 q2 ... qk               (k = NUMBER of query arguments; not a type code)
// Output (stdout): exactly one line holding the answer.
// Rules: C++17, standard library only, no file I/O, no threads, single file.
// ---------------------------------------------------------------------------
#include <bits/stdc++.h>
using namespace std;

struct Edge { int u, v; long long w; };

struct Graph {
    int n = 0;
    long long m = 0;
    bool directed = false, weighted = false;
    vector<Edge> edges;          // edge list exactly as read
    int query_k = 0;             // number of query arguments (k on the last line)
    vector<long long> query;     // query arguments q1..k (may be empty)
};

static Graph read_graph() {
    Graph g;
    int d = 0, w = 0;
    if (!(cin >> g.n >> g.m >> d >> w)) return g;
    g.directed = d; g.weighted = w;
    g.edges.resize(g.m);
    for (auto &e : g.edges) {
        cin >> e.u >> e.v;
        e.w = 1;
        if (g.weighted) cin >> e.w;
    }
    int k = 0;
    if (cin >> k) { g.query_k = k; g.query.resize(k); for (auto &q : g.query) cin >> q; }
    return g;
}

// Optional helper: adjacency lists (for undirected graphs each edge is added
// in both directions). Pair = (neighbor, weight).
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

// Maximum independent set using a backtracking algorithm with pruning
static vector<int> max_independent_set(const Graph &g) {
    vector<vector<int>> adj = adjacency(g);
    vector<int> result;
    vector<bool> in_set(g.n, false);
    
    // Try all possible combinations of nodes
    function<void(int, int)> backtrack = [&](int index, int size) {
        // Prune if current size is less than the best known size
        if (size + g.n - index <= result.size()) return;
        
        // If we've reached the end of the graph
        if (index == g.n) {
            if (size > result.size()) {
                result = vector<int>();
                for (int i = 0; i < g.n; ++i) {
                    if (in_set[i]) result.push_back(i);
                }
            }
            return;
        }
        
        // Try including the current node
        bool can_include = true;
        for (int neighbor : adj[index]) {
            if (in_set[neighbor]) {
                can_include = false;
                break;
            }
        }
        if (can_include) {
            in_set[index] = true;
            backtrack(index + 1, size + 1);
            in_set[index] = false;
        }
        
        // Try excluding the current node
        backtrack(index + 1, size);
    };
    
    backtrack(0, 0);
    return result;
}

// Helper function to join vector elements with a delimiter
template <typename T>
string join(const vector<T>& v, const string& delimiter) {
    ostringstream oss;
    bool first = true;
    for (const auto& elem : v) {
        if (!first) {
            oss << delimiter;
        }
        oss << elem;
        first = false;
    }
    return oss.str();
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto result = max_independent_set(g);
    cout << "[" << join(result, ", ") << "]\n";
    return 0;
}
