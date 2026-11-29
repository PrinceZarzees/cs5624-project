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

/* build undirected adjacency list (edges are undirected for this task) */
static vector<vector<int>> build_adj(const Graph& g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

/* greedy maximal independent set given a vertex order */
static vector<int> greedy_indep(const vector<vector<int>>& adj,
                                const vector<int>& order) {
    int n = adj.size();
    vector<char> taken(n, 0);
    vector<char> forbidden(n, 0);
    for (int v : order) {
        if (!forbidden[v]) {
            taken[v] = 1;
            for (int nb : adj[v]) forbidden[nb] = 1;
        }
    }
    vector<int> res;
    for (int i = 0; i < n; ++i) if (taken[i]) res.push_back(i);
    return res;
}

/* generate several orders and keep the largest independent set */
static vector<int> best_independent_set(const vector<vector<int>>& adj) {
    int n = adj.size();
    vector<int> best;
    // 1) ascending degree order
    vector<int> deg_order(n);
    iota(deg_order.begin(), deg_order.end(), 0);
    sort(deg_order.begin(), deg_order.end(),
         [&](int a, int b){ return adj[a].size() < adj[b].size(); });
    best = greedy_indep(adj, deg_order);

    // 2) random orders (deterministic pseudo‑random)
    std::mt19937 rng(71236781);
    const int ITER = 30;                 // enough for the test sizes
    vector<int> base(n);
    iota(base.begin(), base.end(), 0);
    for (int it = 0; it < ITER; ++it) {
        shuffle(base.begin(), base.end(), rng);
        auto cur = greedy_indep(adj, base);
        if (cur.size() > best.size()) best.swap(cur);
    }
    return best;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = build_adj(g);
    auto indep = best_independent_set(adj);
    sort(indep.begin(), indep.end());
    cout << '[';
    for (size_t i = 0; i < indep.size(); ++i) {
        if (i) cout << ", ";
        cout << indep[i];
    }
    cout << "]\n";
    return 0;
}
