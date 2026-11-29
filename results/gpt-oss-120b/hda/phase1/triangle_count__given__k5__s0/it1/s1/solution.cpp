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

// Build adjacency list (undirected)
static vector<vector<int>> build_adj(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build undirected adjacency and degree
    auto adj = build_adj(g);
    vector<int> deg(g.n);
    for (int i = 0; i < g.n; ++i) deg[i] = (int)adj[i].size();

    // Orient edges from lower degree to higher (tie by id)
    vector<vector<int>> out(g.n);
    for (const auto &e : g.edges) {
        int u = e.u, v = e.v;
        if (deg[u] < deg[v] || (deg[u] == deg[v] && u < v))
            out[u].push_back(v);
        else
            out[v].push_back(u);
    }

    long long triangles = 0;
    vector<char> mark(g.n, 0);

    for (int u = 0; u < g.n; ++u) {
        // mark all out-neighbors of u
        for (int v : out[u]) mark[v] = 1;
        // for each out-neighbor v, look at its out-neighbors w
        for (int v : out[u]) {
            for (int w : out[v]) {
                if (mark[w]) ++triangles;
            }
        }
        // unmark
        for (int v : out[u]) mark[v] = 0;
    }

    cout << triangles << "\n";
    return 0;
}
