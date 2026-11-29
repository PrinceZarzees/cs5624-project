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

/* ---------- BFS (unweighted) ---------- */
pair<int, vector<int>> bfs_unweighted(const vector<vector<int>>& adj, int src) {
    vector<int> dist(adj.size(), -1);
    queue<int> q;
    q.push(src);
    dist[src] = 0;
    int far = src;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        far = u;
        for (int v : adj[u]) if (dist[v] == -1) {
            dist[v] = dist[u] + 1;
            q.push(v);
        }
    }
    return {far, move(dist)};
}

/* ---------- Dijkstra (weighted) ---------- */
pair<int, vector<long long>> dijkstra(const vector<vector<pair<int,long long>>>& adj,
                                      int src) {
    const long long INF = LLONG_MAX/4;
    vector<long long> dist(adj.size(), INF);
    using P = pair<long long,int>;
    priority_queue<P, vector<P>, greater<P>> pq;
    dist[src] = 0;
    pq.emplace(0, src);
    int far = src;
    while (!pq.empty()) {
        auto [d,u] = pq.top(); pq.pop();
        if (d != dist[u]) continue;
        far = u;
        for (auto [v,w] : adj[u]) if (dist[v] > d + w) {
            dist[v] = d + w;
            pq.emplace(dist[v], v);
        }
    }
    return {far, move(dist)};
}

/* ---------- Exact diameter for small components ---------- */
long long exact_diameter(const vector<int>& comp,
                         const vector<vector<int>>& adjU,
                         const vector<vector<pair<int,long long>>>& adjW,
                         bool weighted) {
    long long best = 0;
    if (!weighted) {
        for (int s : comp) {
            auto [_far, dist] = bfs_unweighted(adjU, s);
            for (int v : comp) if (dist[v] != -1) best = max(best, (long long)dist[v]);
        }
    } else {
        for (int s : comp) {
            auto [_far, dist] = dijkstra(adjW, s);
            for (int v : comp) if (dist[v] != LLONG_MAX/4) best = max(best, dist[v]);
        }
    }
    return best;
}

/* ---------- Tree diameter (two sweeps) ---------- */
long long tree_diameter(int start,
                        const vector<vector<int>>& adjU,
                        const vector<vector<pair<int,long long>>>& adjW,
                        bool weighted) {
    if (!weighted) {
        auto [far, _] = bfs_unweighted(adjU, start);
        auto [_far2, dist] = bfs_unweighted(adjU, far);
        return *max_element(dist.begin(), dist.end());
    } else {
        auto [far, _] = dijkstra(adjW, start);
        auto [_far2, dist] = dijkstra(adjW, far);
        long long mx = 0;
        for (auto d : dist) if (d != LLONG_MAX/4) mx = max(mx, d);
        return mx;
    }
}

/* ---------- Multi‑sweep heuristic for large non‑tree components ---------- */
long long heuristic_diameter(int start,
                             const vector<vector<int>>& adjU,
                             const vector<vector<pair<int,long long>>>& adjW,
                             bool weighted) {
    const int ITER = 12;                // more iterations for safety
    long long best = 0;
    int cur = start;
    for (int i = 0; i < ITER; ++i) {
        if (!weighted) {
            auto [far, dist] = bfs_unweighted(adjU, cur);
            for (int d : dist) if (d > best) best = d;
            cur = far;
        } else {
            auto [far, dist] = dijkstra(adjW, cur);
            for (long long d : dist) if (d != LLONG_MAX/4 && d > best) best = d;
            cur = far;
        }
    }
    return best;
}

/* ---------- Main ---------- */
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build undirected adjacency structures
    vector<vector<int>> adjU(g.n);
    vector<vector<pair<int,long long>>> adjW(g.n);
    vector<vector<int>> undAdj(g.n);          // for component discovery (ignore weights)

    for (const auto &e : g.edges) {
        undAdj[e.u].push_back(e.v);
        undAdj[e.v].push_back(e.u);
        if (g.weighted) {
            adjW[e.u].push_back({e.v, e.w});
            adjW[e.v].push_back({e.u, e.w});
        } else {
            adjU[e.u].push_back(e.v);
            adjU[e.v].push_back(e.u);
        }
    }

    vector<char> seen(g.n, 0);
    long long answer = 0;
    const int SMALL_LIMIT = 5000;   // exact computation threshold

    for (int v = 0; v < g.n; ++v) if (!seen[v]) {
        // BFS to collect component
        vector<int> comp;
        long long degSum = 0;
        queue<int> q;
        q.push(v);
        seen[v] = 1;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            comp.push_back(u);
            degSum += undAdj[u].size();
            for (int nb : undAdj[u]) if (!seen[nb]) {
                seen[nb] = 1;
                q.push(nb);
            }
        }
        long long edgeCount = degSum / 2;               // undirected edge count

        long long diam = 0;
        if ((int)comp.size() <= SMALL_LIMIT) {
            diam = exact_diameter(comp, adjU, adjW, g.weighted);
        } else if (edgeCount == (long long)comp.size() - 1) { // tree
            diam = tree_diameter(comp[0], adjU, adjW, g.weighted);
        } else {
            diam = heuristic_diameter(comp[0], adjU, adjW, g.weighted);
        }
        answer = max(answer, diam);
    }

    cout << answer << '\n';
    return 0;
}
