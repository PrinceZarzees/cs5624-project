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

/*** undirected helpers ***/
static vector<vector<int>> undirected_adj(const Graph& g) {
    vector<vector<int>> adj(g.n);
    for (const auto& e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}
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

/*** directed longest path (DAG) ***/
static long long longest_path_directed(const Graph& g) {
    vector<vector<int>> adj(g.n);
    vector<int> indeg(g.n, 0);
    for (const auto& e : g.edges) {
        adj[e.u].push_back(e.v);
        ++indeg[e.v];
    }
    // Kahn's topological order
    queue<int> q;
    for (int i = 0; i < g.n; ++i) if (indeg[i] == 0) q.push(i);
    vector<int> topo;
    while (!q.empty()) {
        int v = q.front(); q.pop();
        topo.push_back(v);
        for (int nb : adj[v]) {
            if (--indeg[nb] == 0) q.push(nb);
        }
    }
    // If graph has cycles, fallback to undirected diameter (cannot compute DAG longest path)
    if ((int)topo.size() != g.n) {
        // treat as undirected component case
        auto adjU = undirected_adj(g);
        vector<char> visited(g.n, 0);
        vector<int> dist;
        long long best = 0;
        for (int i = 0; i < g.n; ++i) if (!visited[i]) {
            queue<int> qq;
            qq.push(i);
            visited[i] = 1;
            vector<int> comp;
            while (!qq.empty()) {
                int v = qq.front(); qq.pop();
                comp.push_back(v);
                for (int nb : adjU[v]) if (!visited[nb]) {
                    visited[nb] = 1;
                    qq.push(nb);
                }
            }
            if (comp.size() <= 1) continue;
            auto [u,_] = bfs_farthest(adjU, comp[0], dist);
            auto [v,dia] = bfs_farthest(adjU, u, dist);
            best = max(best, (long long)dia);
        }
        return best;
    }
    // DP for longest path in DAG
    vector<long long> dp(g.n, 0);
    long long ans = 0;
    for (int v : topo) {
        for (int nb : adj[v]) {
            if (dp[nb] < dp[v] + 1) {
                dp[nb] = dp[v] + 1;
                if (dp[nb] > ans) ans = dp[nb];
            }
        }
    }
    return ans;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    long long answer = 0;
    if (g.directed) {
        answer = longest_path_directed(g);
    } else {
        auto adj = undirected_adj(g);
        vector<char> visited(g.n, 0);
        vector<int> dist;
        for (int i = 0; i < g.n; ++i) if (!visited[i]) {
            queue<int> q;
            q.push(i);
            visited[i] = 1;
            vector<int> comp;
            while (!q.empty()) {
                int v = q.front(); q.pop();
                comp.push_back(v);
                for (int nb : adj[v]) if (!visited[nb]) {
                    visited[nb] = 1;
                    q.push(nb);
                }
            }
            if (comp.size() <= 1) continue;
            auto [u,_] = bfs_farthest(adj, comp[0], dist);
            auto [v,dia] = bfs_farthest(adj, u, dist);
            answer = max(answer, (long long)dia);
        }
    }

    cout << answer << '\n';
    return 0;
}
