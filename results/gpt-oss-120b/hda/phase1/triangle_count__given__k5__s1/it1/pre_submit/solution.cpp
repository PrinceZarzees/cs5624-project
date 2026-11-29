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

// ---------------------------------------------------------------
// Count triangles in an undirected simple graph.
// ---------------------------------------------------------------
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build degree array
    vector<int> deg(g.n, 0);
    for (auto &e : g.edges) {
        deg[e.u]++; deg[e.v]++;
        if (g.directed) { // treat as undirected for triangle counting
            // already counted both directions, but for undirected we count each edge once
        }
    }

    // Order: (deg, id)
    vector<pair<int,int>> order_key(g.n);
    for (int i = 0; i < g.n; ++i) order_key[i] = {deg[i], i};

    // Build forward adjacency lists
    vector<vector<int>> forward(g.n);
    for (auto &e : g.edges) {
        int u = e.u, v = e.v;
        // For directed graphs, we still consider the edge as undirected for triangle counting
        bool lu = order_key[u] < order_key[v];
        if (lu) forward[u].push_back(v);
        else forward[v].push_back(u);
    }

    // Optional: sort forward lists (not required)
    for (auto &vec : forward) sort(vec.begin(), vec.end());

    long long triangles = 0;
    vector<char> mark(g.n, 0);
    for (int u = 0; u < g.n; ++u) {
        // mark forward neighbors of u
        for (int w : forward[u]) mark[w] = 1;
        // for each v in forward[u], look at its forward neighbors
        for (int v : forward[u]) {
            for (int w : forward[v]) {
                if (mark[w]) ++triangles;
            }
        }
        // unmark
        for (int w : forward[u]) mark[w] = 0;
    }

    cout << triangles << "\n";
    return 0;
}
