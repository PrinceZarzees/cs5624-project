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
    vector<long long> query;     // query arguments q1..qk (may be empty)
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

// Build adjacency for undirected graphs (if directed flag is true we still treat as undirected per problem)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
        else {
            // problem guarantees undirected (directed flag = 0), but keep safe
            adj[e.v].push_back(e.u);
        }
    }
    return adj;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.query_k != 2) {
        cout << 0 << "\n";
        return 0;
    }
    int u = static_cast<int>(g.query[0]);
    int v = static_cast<int>(g.query[1]);
    if (u < 0 || u >= g.n || v < 0 || v >= g.n) {
        cout << 0 << "\n";
        return 0;
    }
    auto adj = adjacency(g);
    // Ensure adjacency lists are not huge; we can use marking of smaller degree.
    const vector<int> &nu = adj[u];
    const vector<int> &nv = adj[v];
    if (nu.empty() || nv.empty()) {
        cout << 0 << "\n";
        return 0;
    }
    const vector<int> *small = &nu, *large = &nv;
    if (small->size() > large->size()) swap(small, large);
    vector<char> mark(g.n, 0);
    for (int w : *small) {
        mark[w] = 1;
    }
    long long common = 0;
    for (int w : *large) {
        if (mark[w]) ++common;
    }
    cout << common << "\n";
    return 0;
}
