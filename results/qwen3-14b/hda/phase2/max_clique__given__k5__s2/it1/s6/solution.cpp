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
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

// Bron–Kerbosch algorithm with pivot selection to find maximum clique
vector<int> bron_kerbosch(vector<vector<int>> &adj, vector<int> &R, vector<int> &P, vector<int> &X) {
    if (P.empty() && X.empty()) {
        return R;
    }
    vector<int> max_clique = R;
    if (!P.empty()) {
        // Choose a pivot u in P
        int u = P[0];
        for (int v : P) {
            if (adj[v].size() > adj[u].size()) {
                u = v;
            }
        }
        vector<int> P_minus_u;
        for (int v : P) {
            if (v != u) {
                P_minus_u.push_back(v);
            }
        }
        for (int v : P_minus_u) {
            if (find(adj[u].begin(), adj[u].end(), v) == adj[u].end()) {
                vector<int> P_v;
                for (int w : P) {
                    if (find(adj[v].begin(), adj[v].end(), w) == adj[v].end()) {
                        P_v.push_back(w);
                    }
                }
                vector<int> X_v;
                for (int w : X) {
                    if (find(adj[v].begin(), adj[v].end(), w) == adj[v].end()) {
                        X_v.push_back(w);
                    }
                }
                vector<int> new_R = R;
                new_R.push_back(v);
                vector<int> clique = bron_kerbosch(adj, new_R, P_v, X_v);
                if (clique.size() > max_clique.size()) {
                    max_clique = clique;
                }
            }
        }
    }
    return max_clique;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    vector<int> R, P, X;
    for (int i = 0; i < g.n; ++i) {
        P.push_back(i);
    }
    vector<int> max_clique = bron_kerbosch(adj, R, P, X);
    sort(max_clique.begin(), max_clique.end());
    cout << "[";
    for (size_t i = 0; i < max_clique.size(); ++i) {
        cout << max_clique[i];
        if (i != max_clique.size() - 1) {
            cout << ", ";
        }
    }
    cout << "]\n";
    return 0;
}
