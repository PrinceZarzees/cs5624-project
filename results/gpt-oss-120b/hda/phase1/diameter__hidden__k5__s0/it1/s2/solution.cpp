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

// Build undirected adjacency list.
static vector<vector<int>> build_adj(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

// BFS from vertex 0 to find its component.
static vector<char> component_of_zero(const Graph &g, const vector<vector<int>> &adj) {
    vector<char> in_comp(g.n, 0);
    if (g.n == 0) return in_comp;
    queue<int> q;
    q.push(0);
    in_comp[0] = 1;
    while (!q.empty()) {
        int v = q.front(); q.pop();
        for (int nb : adj[v]) if (!in_comp[nb]) {
            in_comp[nb] = 1;
            q.push(nb);
        }
    }
    return in_comp;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = build_adj(g);
    auto in_comp = component_of_zero(g, adj);

    vector<int> deg(g.n, 0);
    for (const auto &e : g.edges) {
        deg[e.u]++; deg[e.v]++;
    }

    long long ans = 0;
    for (int i = 0; i < g.n; ++i) {
        if (in_comp[i] && deg[i] != 2) ++ans;
    }
    cout << ans << "\n";
    return 0;
}
