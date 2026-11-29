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
    if (cin >> k) {
        g.query_k = k;
        g.query.resize(k);
        for (auto &q : g.query) cin >> q;
    }
    return g;
}

static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

// BFS returning farthest node and distances vector
static pair<int, vector<int>> bfs_all(const vector<vector<int>>& adj, int src) {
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
    return {far, std::move(dist)};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.n == 0) {
        cout << 0 << "\n";
        return 0;
    }
    auto adj = adjacency(g);
    // first BFS from arbitrary node (0)
    auto first = bfs_all(adj, 0);
    int a = first.first;
    // BFS from a to get distances and one farthest node b
    auto second = bfs_all(adj, a);
    int b = second.first;
    vector<int> distA = std::move(second.second);
    int diameter = distA[b];
    // collect all peripheral nodes (distance == diameter) from a
    vector<int> peripheral;
    for (int i = 0; i < g.n; ++i) if (distA[i] == diameter) peripheral.push_back(i);
    // For each peripheral node, run BFS and possibly increase diameter
    for (int p : peripheral) {
        if (p == b) continue; // already processed
        auto res = bfs_all(adj, p);
        int farDist = 0;
        for (int d : res.second) if (d > farDist) farDist = d;
        if (farDist > diameter) diameter = farDist;
    }
    cout << diameter << "\n";
    return 0;
}
