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

/* Simple maximal‑matching 2‑approximation for vertex cover */
static vector<int> maximal_matching_cover(const Graph& g) {
    vector<char> used(g.n, 0), inCover(g.n, 0);
    for (const auto& e : g.edges) {
        if (!used[e.u] && !used[e.v]) {
            used[e.u] = used[e.v] = 1;
            inCover[e.u] = inCover[e.v] = 1;
        }
    }
    vector<int> cover;
    for (int i = 0; i < g.n; ++i)
        if (inCover[i]) cover.push_back(i);
    return cover;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    vector<int> cover = maximal_matching_cover(g);
    sort(cover.begin(), cover.end());

    cout << "[";
    for (size_t i = 0; i < cover.size(); ++i) {
        if (i) cout << ", ";
        cout << cover[i];
    }
    cout << "]\n";
    return 0;
}
