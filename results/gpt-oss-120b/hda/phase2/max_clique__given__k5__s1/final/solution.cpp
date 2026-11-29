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

// adjacency list, sorted, undirected
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    for (auto &v : adj) {
        sort(v.begin(), v.end());
        v.erase(unique(v.begin(), v.end()), v.end());
    }
    return adj;
}

// intersect two sorted vectors
static vector<int> intersect(const vector<int>& a, const vector<int>& b) {
    vector<int> res;
    size_t i = 0, j = 0;
    while (i < a.size() && j < b.size()) {
        if (a[i] == b[j]) { res.push_back(a[i]); ++i; ++j; }
        else if (a[i] < b[j]) ++i;
        else ++j;
    }
    return res;
}

// global data for Bron–Kerbosch
int n;
vector<vector<int>> adj;
vector<int> bestClique;
int bestSize = 0;

// Bron–Kerbosch with pivot and pruning
void bronk(vector<int>& R, vector<int>& P, vector<int>& X) {
    if (P.empty() && X.empty()) {
        if ((int)R.size() > bestSize) {
            bestSize = R.size();
            bestClique = R;
        }
        return;
    }
    if ((int)R.size() + (int)P.size() <= bestSize) return;

    // pivot selection: vertex with max |P ∩ N(u)|
    int u = -1;
    size_t maxCommon = 0;
    for (int cand : P) {
        size_t common = intersect(P, adj[cand]).size();
        if (common > maxCommon) { maxCommon = common; u = cand; }
    }
    for (int cand : X) {
        size_t common = intersect(P, adj[cand]).size();
        if (common > maxCommon) { maxCommon = common; u = cand; }
    }

    vector<int> candidates;
    if (u == -1) {
        candidates = P;
    } else {
        const auto& Nu = adj[u];
        size_t i = 0, j = 0;
        while (i < P.size()) {
            while (j < Nu.size() && Nu[j] < P[i]) ++j;
            if (j == Nu.size() || Nu[j] != P[i]) candidates.push_back(P[i]);
            ++i;
        }
    }

    for (int v : candidates) {
        R.push_back(v);
        vector<int> P2 = intersect(P, adj[v]);
        vector<int> X2 = intersect(X, adj[v]);
        bronk(R, P2, X2);
        R.pop_back();

        // move v from P to X
        auto it = find(P.begin(), P.end(), v);
        if (it != P.end()) P.erase(it);
        X.push_back(v);

        if ((int)R.size() + (int)P.size() <= bestSize) return;
    }
}

// degeneracy ordering (low to high core)
static vector<int> degeneracy_order(const vector<vector<int>>& g) {
    int N = g.size();
    vector<int> deg(N);
    for (int i = 0; i < N; ++i) deg[i] = (int)g[i].size();

    vector<char> removed(N, 0);
    using Pair = pair<int,int>;
    priority_queue<Pair, vector<Pair>, greater<Pair>> pq;
    for (int i = 0; i < N; ++i) pq.emplace(deg[i], i);

    vector<int> order;
    order.reserve(N);
    while (!pq.empty()) {
        auto [d, v] = pq.top(); pq.pop();
        if (removed[v]) continue;
        if (d != deg[v]) { pq.emplace(deg[v], v); continue; }
        removed[v] = 1;
        order.push_back(v);
        for (int nb : g[v]) if (!removed[nb]) {
            --deg[nb];
            pq.emplace(deg[nb], nb);
        }
    }
    return order; // from low core to high core
}

// main routine using degeneracy ordering
void max_clique() {
    vector<int> order = degeneracy_order(adj);
    vector<int> rank(n);
    for (int i = 0; i < n; ++i) rank[order[i]] = i;

    for (int idx = 0; idx < n; ++idx) {
        int v = order[idx];
        vector<int> R = {v};
        vector<int> P, X;
        for (int nb : adj[v]) {
            if (rank[nb] > idx) P.push_back(nb);
            else if (rank[nb] < idx) X.push_back(nb);
        }
        bronk(R, P, X);
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    n = g.n;
    adj = adjacency(g);
    max_clique();

    cout << "[";
    for (size_t i = 0; i < bestClique.size(); ++i) {
        if (i) cout << ", ";
        cout << bestClique[i];
    }
    cout << "]\n";
    return 0;
}
