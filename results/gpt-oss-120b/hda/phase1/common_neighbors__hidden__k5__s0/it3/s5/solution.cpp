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

/* Build undirected adjacency lists, remove duplicates and sort */
static vector<vector<int>> build_adj(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);          // ignore direction
    }
    for (auto &vec : adj) {
        sort(vec.begin(), vec.end());
        vec.erase(unique(vec.begin(), vec.end()), vec.end());
    }
    return adj;
}

/* Count intersection size of two sorted vectors */
static long long common_neighbors(const vector<int> &a, const vector<int> &b) {
    size_t i = 0, j = 0;
    long long cnt = 0;
    while (i < a.size() && j < b.size()) {
        if (a[i] == b[j]) {
            ++cnt; ++i; ++j;
        } else if (a[i] < b[j]) ++i;
        else ++j;
    }
    return cnt;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.query_k != 2) {
        cout << 0 << "\n";
        return 0;
    }
    int s = (int)g.query[0];
    int t = (int)g.query[1];
    if (s < 0 || s >= g.n || t < 0 || t >= g.n) {
        cout << 0 << "\n";
        return 0;
    }
    auto adj = build_adj(g);
    long long ans = common_neighbors(adj[s], adj[t]);
    cout << ans << "\n";
    return 0;
}
