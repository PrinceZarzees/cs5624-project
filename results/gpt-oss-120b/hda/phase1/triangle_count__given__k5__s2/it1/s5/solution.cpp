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

// Build adjacency for undirected simple graph
static vector<vector<int>> build_undirected(const Graph &g) {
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

    // Build undirected adjacency (ignore directed flag, graph is undirected by problem)
    auto undirected = build_undirected(g);
    int n = g.n;
    vector<int> deg(n);
    for (int i = 0; i < n; ++i) deg[i] = undirected[i].size();

    // Orient edges from lower degree (or lower id) to higher degree for triangle counting
    vector<vector<int>> fwd(n);
    for (int u = 0; u < n; ++u) {
        for (int v : undirected[u]) {
            if (u < v) { // process each undirected edge once
                if (deg[u] < deg[v] || (deg[u] == deg[v] && u < v))
                    fwd[u].push_back(v);
                else
                    fwd[v].push_back(u);
            }
        }
    }

    vector<char> mark(n, 0);
    long long triangles = 0;

    for (int u = 0; u < n; ++u) {
        // mark forward neighbors of u
        for (int v : fwd[u]) mark[v] = 1;
        // for each forward neighbor v, check its forward neighbors w
        for (int v : fwd[u]) {
            for (int w : fwd[v]) {
                if (mark[w]) ++triangles;
            }
        }
        // unmark
        for (int v : fwd[u]) mark[v] = 0;
    }

    cout << triangles << "\n";
    return 0;
}
