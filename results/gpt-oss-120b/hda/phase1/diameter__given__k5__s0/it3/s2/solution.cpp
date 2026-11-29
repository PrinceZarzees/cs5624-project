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

// Build adjacency list (undirected if not directed)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    return adj;
}

// BFS from src, returns distances ( -1 = unreachable )
static vector<int> bfs_dist(const vector<vector<int>>& adj, int src) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    dist[src] = 0;
    q.push(src);
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) if (dist[v] == -1) {
            dist[v] = dist[u] + 1;
            q.push(v);
        }
    }
    return dist;
}

// farthest node from src and its distance
static pair<int,int> farthest(const vector<vector<int>>& adj, int src) {
    auto d = bfs_dist(adj, src);
    int far = src, maxd = 0;
    for (int i = 0, sz = d.size(); i < sz; ++i)
        if (d[i] > maxd) { maxd = d[i]; far = i; }
    return {far, maxd};
}

// exact diameter of a component (brute‑force BFS from each node)
static int exact_diameter(const vector<vector<int>>& adj,
                          const vector<int>& comp) {
    int best = 0;
    for (int u : comp) {
        auto d = bfs_dist(adj, u);
        for (int v : comp)
            if (d[v] > best) best = d[v];
    }
    return best;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.n == 0) { cout << 0 << "\n"; return 0; }

    auto adj = adjacency(g);
    const int LIMIT = 10000;               // up to this size we compute exact diameter
    vector<char> visited(g.n, 0);
    int overall = 0;

    for (int i = 0; i < g.n; ++i) if (!visited[i]) {
        // collect component nodes
        vector<int> comp;
        queue<int> q;
        q.push(i);
        visited[i] = 1;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            comp.push_back(u);
            for (int v : adj[u]) if (!visited[v]) {
                visited[v] = 1;
                q.push(v);
            }
        }

        int diam = 0;
        if ((int)comp.size() <= LIMIT) {
            diam = exact_diameter(adj, comp);
        } else {
            // double sweep (exact for trees, good lower bound otherwise)
            auto p1 = farthest(adj, comp[0]);
            auto p2 = farthest(adj, p1.first);
            diam = p2.second;
        }
        overall = max(overall, diam);
    }

    cout << overall << "\n";
    return 0;
}
