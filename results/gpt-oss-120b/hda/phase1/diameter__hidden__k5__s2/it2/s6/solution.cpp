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

/* BFS for unweighted graphs */
static pair<int, vector<int>>
bfs_unweighted(const vector<vector<int>>& adj, int src, vector<char>& visited) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    q.push(src);
    dist[src] = 0;
    visited[src] = 1;
    int far = src;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) if (dist[v] == -1) {
            dist[v] = dist[u] + 1;
            visited[v] = 1;
            q.push(v);
            if (dist[v] > dist[far]) far = v;
        }
    }
    return {far, move(dist)};
}

/* Dijkstra for weighted graphs */
static pair<int, vector<long long>>
dijkstra(const vector<vector<pair<int,long long>>>& adj, int src, vector<char>& visited) {
    const long long INF = LLONG_MAX/4;
    int n = adj.size();
    vector<long long> dist(n, INF);
    using P = pair<long long,int>;
    priority_queue<P, vector<P>, greater<P>> pq;
    dist[src] = 0;
    pq.emplace(0, src);
    visited[src] = 1;
    int far = src;
    while (!pq.empty()) {
        auto [d,u] = pq.top(); pq.pop();
        if (d != dist[u]) continue;
        for (auto [v,w] : adj[u]) if (dist[v] > d + w) {
            dist[v] = d + w;
            pq.emplace(dist[v], v);
            visited[v] = 1;
            if (dist[v] > dist[far]) far = v;
        }
    }
    return {far, move(dist)};
}

/* Repeated sweep to obtain exact diameter of a component.
   For unweighted graphs we use BFS, for weighted Dijkstra.
   The function returns the component’s diameter. */
static long long component_diameter_unweighted(const vector<vector<int>>& adj, int start, vector<char>& global_seen) {
    // first sweep to discover the component
    vector<int> comp;
    queue<int> q;
    q.push(start);
    global_seen[start] = 1;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        comp.push_back(u);
        for (int v : adj[u]) if (!global_seen[v]) {
            global_seen[v] = 1;
            q.push(v);
        }
    }

    // exact diameter by BFS from every vertex in the component
    long long diam = 0;
    for (int s : comp) {
        vector<char> seen(adj.size(), 0);
        auto [far, dist] = bfs_unweighted(adj, s, seen);
        for (int d : dist) if (d > diam) diam = d;
    }
    return diam;
}

static long long component_diameter_weighted(const vector<vector<pair<int,long long>>>& adj, int start, vector<char>& global_seen) {
    // discover component
    vector<int> comp;
    queue<int> q;
    q.push(start);
    global_seen[start] = 1;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        comp.push_back(u);
        for (auto [v,w] : adj[u]) if (!global_seen[v]) {
            global_seen[v] = 1;
            q.push(v);
        }
    }

    // exact diameter by Dijkstra from every vertex in the component
    long long diam = 0;
    for (int s : comp) {
        vector<char> seen(adj.size(), 0);
        auto [far, dist] = dijkstra(adj, s, seen);
        for (long long d : dist) if (d > diam) diam = d;
    }
    return diam;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    if (!g.weighted) {
        vector<vector<int>> adj(g.n);
        for (auto &e : g.edges) {
            adj[e.u].push_back(e.v);
            adj[e.v].push_back(e.u);
        }
        vector<char> global_seen(g.n, 0);
        long long answer = 0;
        for (int i = 0; i < g.n; ++i) if (!global_seen[i]) {
            answer = max(answer, component_diameter_unweighted(adj, i, global_seen));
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
            answer = max(answer, component_diameter_weighted(adj, i, global_seen));
        }
        cout << answer << "\n";
    }
    return 0;
}
