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

static vector<vector<int>> oriented_adj(const Graph &g) {
    vector<int> deg(g.n, 0);
    for (const auto &e : g.edges) {
        deg[e.u]++; deg[e.v]++; // undirected
    }
    vector<vector<int>> out(g.n);
    out.reserve(g.n);
    for (const auto &e : g.edges) {
        int u = e.u, v = e.v;
        // orient from lower degree (or lower id if tie) to higher
        if (deg[u] < deg[v] || (deg[u] == deg[v] && u < v)) {
            out[u].push_back(v);
        } else {
            out[v].push_back(u);
        }
    }
    return out;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    // Build oriented adjacency for triangle counting
    auto out = oriented_adj(g);
    vector<int> mark(g.n, -1);
    long long triangles = 0;
    int cur = 0;
    for (int u = 0; u < g.n; ++u) {
        ++cur;
        for (int v : out[u]) mark[v] = cur;
        for (int v : out[u]) {
            for (int w : out[v]) {
                if (mark[w] == cur) ++triangles;
            }
        }
    }
    cout << triangles << "\n";
    return 0;
}
