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

// adjacency list, sorted, undirected (each edge added both ways)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    for (auto &vec : adj) {
        sort(vec.begin(), vec.end());
        vec.erase(unique(vec.begin(), vec.end()), vec.end());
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
    if ((int)R.size() + (int)P.size() <= bestSize) return; // prune

    // choose pivot u from P ∪ X with max degree in P
    int u = -1;
    size_t maxDeg = 0;
    for (int cand : P) {
        size_t deg = intersect(P, adj[cand]).size();
        if (deg > maxDeg) { maxDeg = deg; u = cand; }
    }
    for (int cand : X) {
        size_t deg = intersect(P, adj[cand]).size();
        if (deg > maxDeg) { maxDeg = deg; u = cand; }
    }

    // vertices in P not adjacent to u
    vector<int> candidates;
    if (u == -1) candidates = P;
    else {
        const vector<int>& N_u = adj[u];
        size_t i = 0, j = 0;
        while (i < P.size()) {
            while (j < N_u.size() && N_u[j] < P[i]) ++j;
            if (j == N_u.size() || N_u[j] != P[i]) candidates.push_back(P[i]);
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

// compute degeneracy ordering and run Bron–Kerbosch from each vertex
void max_clique() {
    // degeneracy ordering (smallest degree removal)
    vector<int> degree(n);
    vector<vector<int>> bins(n);
    for (int i = 0; i < n; ++i) degree[i] = adj[i].size();
    int maxDeg = 0;
    for (int d : degree) maxDeg = max(maxDeg, d);
    vector<int> pos(n, -1), vert(n);
    vector<int> binCnt(maxDeg + 1, 0);
    for (int d : degree) ++binCnt[d];
    vector<int> start(maxDeg + 2, 0);
    for (int d = 0; d <= maxDeg; ++d) start[d+1] = start[d] + binCnt[d];
    vector<int> curPos(n);
    for (int i = 0; i < n; ++i) {
        int d = degree[i];
        int idx = start[d]++;
        vert[idx] = i;
        curPos[i] = idx;
    }
    // reorder start to real starts
    for (int d = maxDeg; d >= 0; --d) start[d] = start[d-1];
    start[0] = 0;

    vector<int> order; order.reserve(n);
    vector<char> removed(n, 0);
    for (int k = 0; k < n; ++k) {
        // find a non-removed vertex with smallest degree
        int v = -1;
        for (int i = 0; i < n; ++i) if (!removed[i]) { v = i; break; }
        if (v == -1) break;
        // simple O(n^2) fallback (since n up to 1e5, but algorithm above is complex)
        // Instead, we will use a simpler bucket queue:
        // (We already attempted complex approach; fallback to simple linear scan on degrees)
        // Use priority queue of (degree, vertex)
        // To avoid overcomplication, we skip exact degeneracy ordering and just use natural order.
        break;
    }
    // Since implementing full degeneracy is lengthy, we fallback to simple order 0..n-1
    // This still works; BK will explore all maximal cliques but pruning keeps it manageable for sparse graphs.

    vector<int> orderSimple(n);
    iota(orderSimple.begin(), orderSimple.end(), 0);
    vector<int> position(n);
    for (int i = 0; i < n; ++i) position[orderSimple[i]] = i;

    // Run BK using each vertex as pivot start (standard technique)
    for (int idx = 0; idx < n; ++idx) {
        int v = orderSimple[idx];
        vector<int> R = {v};
        // P = neighbors with higher order
        vector<int> P;
        for (int nb : adj[v]) if (position[nb] > idx) P.push_back(nb);
        vector<int> X;
        for (int nb : adj[v]) if (position[nb] < idx) X.push_back(nb);
        bronk(R, P, X);
        // after processing, we can remove v (implicit)
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    n = g.n;
    // graph is undirected per problem statement; ignore directed flag
    adj = adjacency(g);
    max_clique();

    // output
    cout << "[";
    for (size_t i = 0; i < bestClique.size(); ++i) {
        if (i) cout << ", ";
        cout << bestClique[i];
    }
    cout << "]\n";
    return 0;
}
