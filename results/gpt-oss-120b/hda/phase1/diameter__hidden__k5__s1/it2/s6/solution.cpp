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

/* Build undirected adjacency list, using real weights (1 if unweighted). */
static vector<vector<pair<int,long long>>> make_adj(const Graph &g) {
    vector<vector<pair<int,long long>>> adj(g.n);
    for (const auto &e : g.edges) {
        long long w = g.weighted ? e.w : 1LL;
        adj[e.u].push_back({e.v, w});
        adj[e.v].push_back({e.u, w});           // always add both directions
    }
    return adj;
}

/* Dijkstra from src, returns farthest node and its distance. */
static pair<int,long long> dijkstra_farthest(const vector<vector<pair<int,long long>>>& adj,
                                             int src,
                                             vector<long long>& dist) {
    const long long INF = LLONG_MAX/4;
    int n = adj.size();
    dist.assign(n, INF);
    using Node = pair<long long,int>; // (dist, vertex)
    priority_queue<Node, vector<Node>, greater<Node>> pq;
    dist[src] = 0;
    pq.push({0, src});
    while (!pq.empty()) {
        auto [d, v] = pq.top(); pq.pop();
        if (d != dist[v]) continue;
        for (auto [to, w] : adj[v]) {
            long long nd = d + w;
            if (nd < dist[to]) {
                dist[to] = nd;
                pq.push({nd, to});
            }
        }
    }
    int far = src;
    long long best = 0;
    for (int i = 0; i < n; ++i) if (dist[i] != INF && dist[i] > best) {
        best = dist[i];
        far = i;
    }
    return {far, best};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = make_adj(g);
    vector<char> visited(g.n, 0);
    vector<long long> dist;
    long long answer = 0;

    for (int i = 0; i < g.n; ++i) if (!visited[i]) {
        // BFS to collect component nodes (ignoring weights)
        queue<int> q;
        q.push(i);
        visited[i] = 1;
        vector<int> comp;
        while (!q.empty()) {
            int v = q.front(); q.pop();
            comp.push_back(v);
            for (auto [nb, w] : adj[v]) if (!visited[nb]) {
                visited[nb] = 1;
                q.push(nb);
            }
        }
        if (comp.size() <= 1) continue;

        // First Dijkstra from any node of the component
        auto [u, _] = dijkstra_farthest(adj, comp[0], dist);
        // Second Dijkstra from the farthest node gives the diameter
        auto [v, diam] = dijkstra_farthest(adj, u, dist);
        answer = max(answer, diam);
    }

    cout << answer << '\n';
    return 0;
}
