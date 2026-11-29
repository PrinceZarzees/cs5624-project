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

/* Hopcroft‑Karp for bipartite graphs (O(E·√V)). */
struct HopcroftKarp {
    int nL, nR;
    vector<vector<int>> adj;          // from left to right indices
    vector<int> dist, matchL, matchR;

    HopcroftKarp(int nL_, int nR_) : nL(nL_), nR(nR_) {
        adj.assign(nL, {});
        matchL.assign(nL, -1);
        matchR.assign(nR, -1);
        dist.resize(nL);
    }
    void addEdge(int l, int r) { adj[l].push_back(r); }

    bool bfs() {
        queue<int> q;
        for (int i = 0; i < nL; ++i) {
            if (matchL[i] == -1) dist[i] = 0, q.push(i);
            else dist[i] = -1;
        }
        bool reachableFree = false;
        while (!q.empty()) {
            int l = q.front(); q.pop();
            for (int r : adj[l]) {
                int nl = matchR[r];
                if (nl != -1 && dist[nl] == -1) {
                    dist[nl] = dist[l] + 1;
                    q.push(nl);
                }
                if (nl == -1) reachableFree = true;
            }
        }
        return reachableFree;
    }

    bool dfs(int l) {
        for (int r : adj[l]) {
            int nl = matchR[r];
            if (nl == -1 || (dist[nl] == dist[l] + 1 && dfs(nl))) {
                matchL[l] = r;
                matchR[r] = l;
                return true;
            }
        }
        dist[l] = -1;
        return false;
    }

    int maxMatching() {
        int matching = 0;
        while (bfs()) {
            for (int i = 0; i < nL; ++i)
                if (matchL[i] == -1 && dfs(i))
                    ++matching;
        }
        return matching;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // 2‑color the graph (ignore conflicts)
    vector<int> color(g.n, -1);
    for (int s = 0; s < g.n; ++s) if (color[s] == -1) {
        queue<int> q; q.push(s); color[s] = 0;
        while (!q.empty()) {
            int v = q.front(); q.pop();
            for (const auto &e : g.edges) if (e.u == v || e.v == v) {
                int to = (e.u == v) ? e.v : e.u;
                if (color[to] == -1) {
                    color[to] = color[v] ^ 1;
                    q.push(to);
                }
            }
        }
    }

    // map original vertices to left/right indices
    vector<int> leftId(g.n, -1), rightId(g.n, -1);
    int nL = 0, nR = 0;
    for (int i = 0; i < g.n; ++i) {
        if (color[i] == 0) leftId[i] = nL++;
        else rightId[i] = nR++;
    }

    HopcroftKarp hk(nL, nR);
    for (const auto &e : g.edges) {
        int u = e.u, v = e.v;
        if (color[u] == 0 && color[v] == 1) hk.addEdge(leftId[u], rightId[v]);
        else if (color[u] == 1 && color[v] == 0) hk.addEdge(leftId[v], rightId[u]);
        // edges inside same side are ignored for matching
    }

    int maxMatch = hk.maxMatching();
    cout << maxMatch << "\n";
    return 0;
}
