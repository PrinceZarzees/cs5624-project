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

// Optional helper: adjacency lists (for undirected graphs each edge is added
// in both directions). Pair = (neighbor, weight).
static vector<vector<pair<int,long long>>> adjacency(const Graph &g) {
    vector<vector<pair<int,long long>>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back({e.v, e.w});
        if (!g.directed) adj[e.v].push_back({e.u, e.w});
    }
    return adj;
}

// Max flow implementation using Edmonds-Karp algorithm (BFS-based Ford-Fulkerson)
long long max_flow(const Graph &g, int s, int t) {
    // Create residual graph
    vector<vector<pair<int, long long>>> residual(g.n);
    for (const auto &e : g.edges) {
        residual[e.u].push_back({e.v, e.w}); // forward edge
        residual[e.v].push_back({e.u, 0});   // backward edge
    }

    long long total_flow = 0;
    while (true) {
        // BFS to find augmenting path
        vector<long long> parent(g.n, -1);
        vector<long long> capacity(g.n, 0);
        queue<int> q;
        q.push(s);
        capacity[s] = LLONG_MAX;

        while (!q.empty()) {
            int u = q.front();
            q.pop();
            for (const auto &edge : residual[u]) {
                int v = edge.first;
                long long w = edge.second;
                if (parent[v] == -1 && w > 0) {
                    parent[v] = u;
                    capacity[v] = min(capacity[u], w);
                    q.push(v);
                    if (v == t) break;
                }
            }
        }

        if (parent[t] == -1) break; // No more augmenting paths

        // Update residual capacities
        int v = t;
        while (v != s) {
            int u = parent[v];
            for (auto &edge : residual[u]) {
                if (edge.first == v) {
                    edge.second -= capacity[t];
                    break;
                }
            }
            for (auto &edge : residual[v]) {
                if (edge.first == u) {
                    edge.second += capacity[t];
                    break;
                }
            }
            v = u;
        }

        total_flow += capacity[t];
    }

    return total_flow;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.query_k == 2) {
        int s = g.query[0];
        int t = g.query[1];
        cout << max_flow(g, s, t) << "\n";
    } else {
        cout << 0 << "\n";
    }
    return 0;
}
