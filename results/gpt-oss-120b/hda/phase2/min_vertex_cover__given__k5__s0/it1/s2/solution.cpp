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

// Simple 2‑approximation for minimum vertex cover: greedy edge picking.
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    int n = g.n;
    vector<char> inCover(n, 0);
    for (const auto &e : g.edges) {
        int u = e.u, v = e.v;
        if (!inCover[u] && !inCover[v]) {
            inCover[u] = inCover[v] = 1; // add both endpoints
        }
    }
    // Ensure all edges are covered (edges missed because one endpoint already in cover are fine)
    // Collect vertices in cover
    vector<int> answer;
    for (int i = 0; i < n; ++i) if (inCover[i]) answer.push_back(i);
    sort(answer.begin(), answer.end());
    cout << "[";
    for (size_t i = 0; i < answer.size(); ++i) {
        if (i) cout << ", ";
        cout << answer[i];
    }
    cout << "]\n";
    return 0;
}
