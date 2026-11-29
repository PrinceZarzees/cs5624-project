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
    if (cin >> k) {
        g.query_k = k;
        g.query.resize(k);
        for (auto &q : g.query) cin >> q;
    }
    return g;
}

// Build undirected adjacency (ignore direction flag for articulation points)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    int n = g.n;
    vector<int> disc(n, -1), low(n, -1);
    vector<char> isArt(n, 0);
    int timer = 0;

    struct Frame {
        int v;
        size_t idx;
        int parent;
        int childCount;
    };

    for (int start = 0; start < n; ++start) {
        if (disc[start] != -1) continue;
        vector<Frame> st;
        st.push_back({start, 0, -1, 0});
        while (!st.empty()) {
            Frame &f = st.back();
            if (f.idx == 0 && disc[f.v] == -1) {
                disc[f.v] = low[f.v] = ++timer;
            }
            if (f.idx < adj[f.v].size()) {
                int to = adj[f.v][f.idx++];
                if (disc[to] == -1) {
                    f.childCount++;
                    st.push_back({to, 0, f.v, 0});
                } else if (to != f.parent) {
                    low[f.v] = min(low[f.v], disc[to]);
                }
            } else {
                int v = f.v;
                int parent = f.parent;
                int childCnt = f.childCount;
                st.pop_back();
                if (parent != -1) {
                    low[parent] = min(low[parent], low[v]);
                    if (low[v] >= disc[parent]) isArt[parent] = 1;
                } else {
                    if (childCnt > 1) isArt[v] = 1;
                }
            }
        }
    }

    long long answer = 0;
    for (char c : isArt) if (c) ++answer;
    cout << answer << "\n";
    return 0;
}
