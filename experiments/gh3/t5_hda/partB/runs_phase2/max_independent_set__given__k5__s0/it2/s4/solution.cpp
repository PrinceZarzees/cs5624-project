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
    vector<long long> query;     // query arguments q1..k (may be empty)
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

// Bron–Kerbosch algorithm with pivoting to find maximum independent set
static vector<int> max_independent_set(const Graph &g) {
    vector<vector<int>> adj = adjacency(g);
    vector<int> result;
    vector<int> candidates(g.n);
    for (int i = 0; i < g.n; ++i) {
        candidates[i] = i;
    }

    function<void(const vector<int>&, const vector<int>&, const vector<int>&)> bron_kerbosch = [&](const vector<int>& R, const vector<int>& P, const vector<int>& X) {
        if (P.empty() && X.empty()) {
            if (R.size() > result.size()) {
                result = R;
            }
            return;
        }

        if (!P.empty()) {
            int u = P[0];
            for (int i = 1; i < P.size(); ++i) {
                if (adj[P[i]].size() > adj[u].size()) {
                    u = P[i];
                }
            }

            vector<int> P_new;
            for (int v : P) {
                if (find(adj[u].begin(), adj[u].end(), v) == adj[u].end()) {
                    P_new.push_back(v);
                }
            }

            vector<int> X_new;
            for (int v : X) {
                if (find(adj[u].begin(), adj[u].end(), v) == adj[u].end()) {
                    X_new.push_back(v);
                }
            }

            bron_kerbosch(R, P_new, X_new);

            vector<int> P_new2;
            for (int v : P) {
                if (find(adj[u].begin(), adj[u].end(), v) != adj[u].end()) {
                    P_new2.push_back(v);
                }
            }

            vector<int> X_new2;
            for (int v : X) {
                if (find(adj[u].begin(), adj[u].end(), v) != adj[u].end()) {
                    X_new2.push_back(v);
                }
            }

            bron_kerbosch(R, P_new2, X_new2);
        }
    };

    bron_kerbosch({}, candidates, {});
    return result;
}

// Helper function to join vector elements with a delimiter
template <typename T>
string join(const vector<T>& v, const string& delimiter) {
    ostringstream oss;
    bool first = true;
    for (const auto& elem : v) {
        if (!first) {
            oss << delimiter;
        }
        oss << elem;
        first = false;
    }
    return oss.str();
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto result = max_independent_set(g);
    cout << "[" << join(result, ", ") << "]\n";
    return 0;
}
