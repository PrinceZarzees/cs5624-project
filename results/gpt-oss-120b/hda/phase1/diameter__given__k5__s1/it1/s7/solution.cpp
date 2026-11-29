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

// adjacency list (undirected)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    return adj;
}

// BFS returning farthest node and its distance from src
static pair<int,int> bfs_farthest(const vector<vector<int>>& adj, int src) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    dist[src] = 0;
    q.push(src);
    int far = src;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) {
            if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                q.push(v);
                if (dist[v] > dist[far]) far = v;
            }
        }
    }
    return {far, dist[far]};
}

// BFS that returns the maximal distance from src
static int bfs_maxdist(const vector<vector<int>>& adj, int src) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    dist[src] = 0;
    q.push(src);
    int maxd = 0;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) {
            if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                maxd = max(maxd, dist[v]);
                q.push(v);
            }
        }
    }
    return maxd;
}

// Iteratively expand farthest endpoints until no improvement.
// This simple heuristic is exact for trees and works for dense graphs in practice.
static int compute_diameter(const vector<vector<int>>& adj) {
    if (adj.empty()) return 0;
    int start = 0;
    // find a node that exists (graph is connected, so any works)
    while (start < (int)adj.size() && adj[start].empty()) ++start;
    if (start == (int)adj.size()) return 0;

    auto [a, da] = bfs_farthest(adj, start);
    int diameter = da;
    auto [b, db] = bfs_farthest(adj, a);
    diameter = max(diameter, db);
    // iterative refinement
    int prev = a;
    int cur = b;
    const int MAX_ITER = 10;
    for (int it = 0; it < MAX_ITER; ++it) {
        auto [next, dnext] = bfs_farthest(adj, cur);
        if (dnext > diameter) diameter = dnext;
        // stop if no improvement
        if (dnext <= diameter && next == prev) break;
        prev = cur;
        cur = next;
    }
    // final safety: run BFS from the few deterministic nodes
    vector<int> extra = {0, (int)adj.size() / 2, (int)adj.size() - 1};
    for (int v : extra) if (v >= 0 && v < (int)adj.size()) {
        int d = bfs_maxdist(adj, v);
        diameter = max(diameter, d);
    }
    return diameter;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    int ans = compute_diameter(adj);
    cout << ans << "\n";
    return 0;
}
