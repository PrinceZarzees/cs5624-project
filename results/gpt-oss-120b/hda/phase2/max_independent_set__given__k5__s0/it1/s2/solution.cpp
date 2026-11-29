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

// undirected adjacency list
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

/* ---------- Exact MIS for n <= 60 (branch and bound) ---------- */
static void exact_mis_small(const vector<vector<int>>& adj, vector<int>& best) {
    int n = (int)adj.size();
    vector<uint64_t> mask(n, 0);
    for (int i = 0; i < n; ++i) {
        uint64_t m = 0;
        for (int nb : adj[i]) m |= (1ULL << nb);
        mask[i] = m;
    }
    uint64_t all = (n == 64) ? ~0ULL : ((1ULL << n) - 1);
    uint64_t bestMask = 0;
    int bestSize = 0;

    function<void(uint64_t,uint64_t)> dfs = [&](uint64_t cur, uint64_t cand) {
        if (cand == 0) {
            int sz = __builtin_popcountll(cur);
            if (sz > bestSize) {
                bestSize = sz;
                bestMask = cur;
            }
            return;
        }
        // bound
        int curSize = __builtin_popcountll(cur);
        int candSize = __builtin_popcountll(cand);
        if (curSize + candSize <= bestSize) return;

        // choose a vertex with max degree in cand (simple heuristic)
        int v = __builtin_ctzll(cand); // first set bit
        // branch: include v
        uint64_t newCur = cur | (1ULL << v);
        uint64_t newCand = cand & ~mask[v] & ~(1ULL << v);
        dfs(newCur, newCand);
        // branch: exclude v
        cand &= ~(1ULL << v);
        dfs(cur, cand);
    };

    dfs(0ULL, all);
    best.clear();
    for (int i = 0; i < n; ++i)
        if (bestMask & (1ULL << i)) best.push_back(i);
}

/* ---------- Heuristic MIS for larger graphs ---------- */
static vector<int> heuristic_mis(const vector<vector<int>>& adj) {
    int n = adj.size();
    vector<int> degree(n);
    for (int i = 0; i < n; ++i) degree[i] = (int)adj[i].size();

    vector<int> order(n);
    iota(order.begin(), order.end(), 0);
    sort(order.begin(), order.end(), [&](int a, int b){
        return degree[a] < degree[b];
    });

    vector<char> banned(n, 0);
    vector<int> indep;
    indep.reserve(n);
    for (int v : order) {
        if (!banned[v]) {
            indep.push_back(v);
            banned[v] = 1;
            for (int nb : adj[v]) banned[nb] = 1;
        }
    }
    return indep;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.n == 0) {
        cout << "[]\n";
        return 0;
    }
    auto adj = adjacency(g);
    vector<int> answer;
    if (g.n <= 60) {
        exact_mis_small(adj, answer);
    } else {
        answer = heuristic_mis(adj);
    }
    sort(answer.begin(), answer.end());
    cout << "[";
    for (size_t i = 0; i < answer.size(); ++i) {
        if (i) cout << ", ";
        cout << answer[i];
    }
    cout << "]\n";
    return 0;
}
