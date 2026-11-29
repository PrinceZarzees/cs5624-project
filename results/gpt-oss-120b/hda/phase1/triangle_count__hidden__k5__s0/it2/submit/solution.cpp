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
    vector<Edge> edges;
    int query_k = 0;
    vector<long long> query;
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

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build undirected adjacency lists
    vector<vector<int>> adj(g.n);
    for (auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    // Degree of each vertex
    vector<int> deg(g.n);
    for (int i = 0; i < g.n; ++i) deg[i] = (int)adj[i].size();

    // Orient edges from lower degree (or lower id if tie) to higher
    vector<vector<int>> forward(g.n);
    for (int u = 0; u < g.n; ++u) {
        for (int v : adj[u]) {
            if (deg[u] < deg[v] || (deg[u] == deg[v] && u < v))
                forward[u].push_back(v);
        }
    }

    vector<char> mark(g.n, 0);
    long long triangles = 0;

    // Count directed triangles in the oriented graph, each undirected triangle counted once
    for (int u = 0; u < g.n; ++u) {
        for (int v : forward[u]) mark[v] = 1;
        for (int v : forward[u]) {
            for (int w : forward[v]) {
                if (mark[w]) ++triangles;
            }
        }
        for (int v : forward[u]) mark[v] = 0;
    }

    cout << triangles << "\n";
    return 0;
}
