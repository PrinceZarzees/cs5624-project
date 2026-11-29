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

/* BFS for unweighted graphs, returns pair {farthest node, distance array } */
static pair<int, vector<int>> bfs_unweighted(const vector<vector<int>>& adj, int src, vector<char>& seen) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    q.push(src);
    dist[src] = 0;
    seen[src] = 1;
    int far = src;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) {
            if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                seen[v] = 1;
                q.push(v);
                if (dist[v] > dist[far]) far = v;
            }
        }
    }
    return {far, move(dist)};
}

/* Dijkstra for weighted graphs, returns farthest node and distance vector */
static pair<int, vector<long long>> dijkstra(const vector<vector<pair<int,long long>>>& adj, int src, vector<char>& seen) {
    int n = adj.size();
    const long long INF = LLONG_MAX/4;
    vector<long long> dist(n, INF);
    using P = pair<long long,int>;
    priority_queue<P, vector<P>, greater<P>> pq;
    dist[src] = 0;
    pq.emplace(0, src);
    seen[src] = 1;
    int far = src;
    while (!pq.empty()) {
        auto [d,u] = pq.top(); pq.pop();
        if (d != dist[u]) continue;
        for (auto [v,w]: adj[u]) {
            if (dist[v] > d + w) {
                dist[v] = d + w;
                pq.emplace(dist[v], v);
                seen[v] = 1;
                if (dist[v] > dist[far]) far = v;
            }
        }
    }
    return {far, move(dist)};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // build undirected adjacency
    if (!g.weighted) {
        vector<vector<int>> adj(g.n);
        for (auto &e : g.edges) {
            adj[e.u].push_back(e.v);
            adj[e.v].push_back(e.u);
        }
        vector<char> global_seen(g.n, 0);
        long long answer = 0;
        for (int i = 0; i < g.n; ++i) if (!global_seen[i]) {
            // first BFS to get a far node in this component
            auto first = bfs_unweighted(adj, i, global_seen);
            int a = first.first;
            // second BFS from a to get diameter of this component
            vector<char> dummy(g.n, 0);
            auto second = bfs_unweighted(adj, a, dummy);
            int b = second.first;
            int diam = second.second[b];
            answer = max(answer, (long long)diam);
        }
        cout << answer << "\n";
    } else {
        vector<vector<pair<int,long long>>> adj(g.n);
        for (auto &e : g.edges) {
            adj[e.u].push_back({e.v, e.w});
            adj[e.v].push_back({e.u, e.w});
        }
        vector<char> global_seen(g.n, 0);
        long long answer = 0;
        for (int i = 0; i < g.n; ++i) if (!global_seen[i]) {
            auto first = dijkstra(adj, i, global_seen);
            int a = first.first;
            vector<char> dummy(g.n, 0);
            auto second = dijkstra(adj, a, dummy);
            int b = second.first;
            long long diam = second.second[b];
            answer = max(answer, diam);
        }
        cout << answer << "\n";
    }
    return 0;
}
