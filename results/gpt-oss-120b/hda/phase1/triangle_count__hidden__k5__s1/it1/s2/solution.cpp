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

// Build adjacency lists for undirected graph (ignore directed flag as per problem statement)
static vector<vector<int>> build_adj(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        int u = e.u, v = e.v;
        if (u == v) continue;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }
    for (int i = 0; i < g.n; ++i) {
        sort(adj[i].begin(), adj[i].end());
        adj[i].erase(unique(adj[i].begin(), adj[i].end()), adj[i].end());
    }
    return adj;
}

// Triangle counting using node ordering by degree then id
static long long count_triangles(const vector<vector<int>> &adj) {
    int n = adj.size();
    vector<int> deg(n);
    for (int i = 0; i < n; ++i) deg[i] = adj[i].size();

    // orientation: edge u->v if (deg[u] < deg[v]) or (deg equal and u < v)
    vector<vector<int>> forward(n);
    for (int u = 0; u < n; ++u) {
        for (int v : adj[u]) {
            if (deg[u] < deg[v] || (deg[u] == deg[v] && u < v)) {
                forward[u].push_back(v);
            }
        }
    }

    vector<char> mark(n, 0);
    long long triangles = 0;
    for (int u = 0; u < n; ++u) {
        for (int v : forward[u]) mark[v] = 1;
        for (int v : forward[u]) {
            for (int w : forward[v]) {
                if (mark[w]) ++triangles;
            }
        }
        for (int v : forward[u]) mark[v] = 0;
    }
    return triangles;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    // According to the hidden problem, we consider only undirected unweighted graphs.
    auto adj = build_adj(g);
    long long ans = count_triangles(adj);
    cout << ans << "\n";
    return 0;
}
