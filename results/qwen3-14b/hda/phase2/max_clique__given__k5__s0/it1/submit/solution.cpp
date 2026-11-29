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

// Helper function to check if two nodes are adjacent
bool are_adjacent(const vector<vector<int>> &adj, int u, int v) {
    return find(adj[u].begin(), adj[u].end(), v) != adj[u].end();
}

// Bron–Kerbosch algorithm with pivot selection to find maximum clique
vector<int> bron_kerbosch(vector<vector<int>> &adj, vector<int> &R, vector<int> &P, vector<int> &X) {
    if (P.empty() && X.empty()) {
        return R;
    }
    vector<int> max_clique;
    vector<int> P_copy = P;
    for (int v : P) {
        vector<int> P_new;
        for (int u : P) {
            if (are_adjacent(adj, u, v)) {
                P_new.push_back(u);
            }
        }
        vector<int> X_new;
        for (int u : X) {
            if (are_adjacent(adj, u, v)) {
                X_new.push_back(u);
            }
        }
        vector<int> R_new = R;
        R_new.push_back(v);
        vector<int> current_clique = bron_kerbosch(adj, R_new, P_new, X_new);
        if (current_clique.size() > max_clique.size()) {
            max_clique = current_clique;
        }
        P_copy.erase(remove(P_copy.begin(), P_copy.end(), v), P_copy.end());
    }
    return max_clique;
}

// Helper function to join vector elements with a delimiter
string join(const vector<int>& vec, const string& delimiter) {
    ostringstream oss;
    for (size_t i = 0; i < vec.size(); ++i) {
        oss << vec[i];
        if (i != vec.size() - 1) {
            oss << delimiter;
        }
    }
    return oss.str();
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    vector<int> max_clique;
    for (int i = 0; i < g.n; ++i) {
        vector<int> R = {i};
        vector<int> P;
        for (int j = 0; j < g.n; ++j) {
            if (are_adjacent(adj, i, j)) {
                P.push_back(j);
            }
        }
        vector<int> X;
        vector<int> current_clique = bron_kerbosch(adj, R, P, X);
        if (current_clique.size() > max_clique.size()) {
            max_clique = current_clique;
        }
    }
    cout << "[" << join(max_clique, ", ") << "]\n";
    return 0;
}
