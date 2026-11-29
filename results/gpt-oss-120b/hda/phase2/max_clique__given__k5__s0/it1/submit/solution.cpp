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

// Build undirected adjacency (problem guarantees undirected)
static void build_adj(const Graph &g,
                      vector<vector<int>> &adjList,
                      vector<unordered_set<int>> &adjSet) {
    adjList.assign(g.n, {});
    adjSet.assign(g.n, {});
    for (const auto &e : g.edges) {
        int u = e.u, v = e.v;
        if (u == v) continue;
        adjList[u].push_back(v);
        adjList[v].push_back(u);
        adjSet[u].insert(v);
        adjSet[v].insert(u);
    }
    for (int i = 0; i < g.n; ++i) {
        sort(adjList[i].begin(), adjList[i].end());
    }
}

// Global best clique
static vector<int> bestClique;
static const vector<unordered_set<int>> *Adj = nullptr;

// Bron–Kerbosch with pivot, pruning by current best size
static void bronk(vector<int> &R, vector<int> P, vector<int> X) {
    if (P.empty() && X.empty()) {
        if (R.size() > bestClique.size()) bestClique = R;
        return;
    }
    if (R.size() + P.size() <= bestClique.size()) return;

    // Choose pivot u from P ∪ X maximizing |P ∩ N(u)|
    int u = -1;
    size_t maxInt = 0;
    auto consider = [&](int cand) {
        size_t cnt = 0;
        for (int v : P) if ((*Adj)[cand].count(v)) ++cnt;
        if (cnt > maxInt) { maxInt = cnt; u = cand; }
    };
    for (int v : P) consider(v);
    for (int v : X) consider(v);
    if (u == -1) u = P.empty() ? (X.empty() ? -1 : X[0]) : P[0];

    // Candidates = P \ N(u)
    vector<int> cand;
    for (int v : P) {
        if (u == -1 || (*Adj)[u].find(v) == (*Adj)[u].end())
            cand.push_back(v);
    }

    for (int v : cand) {
        R.push_back(v);
        vector<int> newP, newX;
        for (int w : P) if ((*Adj)[v].count(w)) newP.push_back(w);
        for (int w : X) if ((*Adj)[v].count(w)) newX.push_back(w);
        bronk(R, newP, newX);
        R.pop_back();

        // move v from P to X
        auto it = find(P.begin(), P.end(), v);
        if (it != P.end()) {
            P.erase(it);
            X.push_back(v);
        }
        if (R.size() + P.size() <= bestClique.size()) return;
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    vector<vector<int>> adjList;
    vector<unordered_set<int>> adjSet;
    build_adj(g, adjList, adjSet);
    Adj = &adjSet;

    // Order vertices by decreasing degree (helps prune early)
    vector<int> verts(g.n);
    iota(verts.begin(), verts.end(), 0);
    sort(verts.begin(), verts.end(),
         [&](int a, int b){ return adjList[a].size() > adjList[b].size(); });

    // Greedy initial clique for lower bound
    bestClique.clear();
    for (int v : verts) {
        bool ok = true;
        for (int u : bestClique)
            if (!adjSet[u].count(v)) { ok = false; break; }
        if (ok) bestClique.push_back(v);
    }

    vector<int> R;
    vector<int> P = verts;
    vector<int> X;
    bronk(R, P, X);

    sort(bestClique.begin(), bestClique.end());
    cout << "[";
    for (size_t i = 0; i < bestClique.size(); ++i) {
        if (i) cout << ", ";
        cout << bestClique[i];
    }
    cout << "]\n";
    return 0;
}
