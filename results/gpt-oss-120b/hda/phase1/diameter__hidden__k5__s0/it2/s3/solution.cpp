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

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build undirected adjacency list
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    vector<char> visited(g.n, 0);
    vector<int> dist(g.n, -1);
    int maxDiameter = 0;

    for (int start = 0; start < g.n; ++start) {
        if (visited[start]) continue;
        // First BFS to find farthest node in this component
        queue<int> q;
        q.push(start);
        visited[start] = 1;
        dist[start] = 0;
        int far = start;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            far = u;
            for (int v : adj[u]) {
                if (!visited[v]) {
                    visited[v] = 1;
                    dist[v] = dist[u] + 1;
                    q.push(v);
                }
            }
        }

        // Second BFS from farthest node to compute diameter of this component
        fill(dist.begin(), dist.end(), -1);
        queue<int> q2;
        q2.push(far);
        dist[far] = 0;
        int compDia = 0;
        while (!q2.empty()) {
            int u = q2.front(); q2.pop();
            compDia = dist[u];
            for (int v : adj[u]) {
                if (dist[v] == -1) {
                    dist[v] = dist[u] + 1;
                    q2.push(v);
                }
            }
        }
        maxDiameter = max(maxDiameter, compDia);
    }

    cout << maxDiameter << "\n";
    return 0;
}
