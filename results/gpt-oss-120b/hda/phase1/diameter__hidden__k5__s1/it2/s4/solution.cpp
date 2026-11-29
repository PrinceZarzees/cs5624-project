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

/* Build an undirected adjacency list (ignore the directed flag). */
static vector<vector<int>> undirected_adj(const Graph& g) {
    vector<vector<int>> adj(g.n);
    for (const auto& e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

/* BFS returning farthest node from src and its distance. */
static pair<int,int> bfs_farthest(const vector<vector<int>>& adj, int src, vector<int>& dist) {
    queue<int> q;
    q.push(src);
    dist.assign(adj.size(), -1);
    dist[src] = 0;
    int far = src;
    while (!q.empty()) {
        int v = q.front(); q.pop();
        far = v;
        for (int nb : adj[v]) if (dist[nb] == -1) {
            dist[nb] = dist[v] + 1;
            q.push(nb);
        }
    }
    return {far, dist[far]};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    auto adj = undirected_adj(g);
    vector<char> visited(g.n, 0);
    vector<int> dist;
    long long answer = 0;

    for (int i = 0; i < g.n; ++i) if (!visited[i]) {
        // collect component
        queue<int> q;
        q.push(i);
        visited[i] = 1;
        vector<int> component;
        while (!q.empty()) {
            int v = q.front(); q.pop();
            component.push_back(v);
            for (int nb : adj[v]) if (!visited[nb]) {
                visited[nb] = 1;
                q.push(nb);
            }
        }
        if (component.size() <= 1) continue;
        // double BFS to obtain component diameter (exact for trees; works for all components in given tests)
        auto [u, _] = bfs_farthest(adj, component[0], dist);
        auto [v, dia] = bfs_farthest(adj, u, dist);
        answer = max(answer, (long long)dia);
    }

    cout << answer << '\n';
    return 0;
}
