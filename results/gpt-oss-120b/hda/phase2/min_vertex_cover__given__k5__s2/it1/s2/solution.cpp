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

/* ---------- Hopcroft‑Karp for bipartite matching ---------- */
struct HopcroftKarp {
    int nL, nR;
    vector<vector<int>> adj;        // left -> right ids
    vector<int> dist, pairU, pairV;

    HopcroftKarp(int L, int R) : nL(L), nR(R), adj(L) {
        pairU.assign(L, -1);
        pairV.assign(R, -1);
        dist.resize(L);
    }
    void addEdge(int u, int v) { adj[u].push_back(v); }

    bool bfs() {
        queue<int> q;
        for (int u = 0; u < nL; ++u) {
            if (pairU[u] == -1) { dist[u] = 0; q.push(u); }
            else dist[u] = -1;
        }
        bool found = false;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v : adj[u]) {
                int pu = pairV[v];
                if (pu != -1 && dist[pu] == -1) {
                    dist[pu] = dist[u] + 1;
                    q.push(pu);
                }
                if (pu == -1) found = true;
            }
        }
        return found;
    }

    bool dfs(int u) {
        for (int v : adj[u]) {
            int pu = pairV[v];
            if (pu == -1 || (dist[pu] == dist[u] + 1 && dfs(pu))) {
                pairU[u] = v;
                pairV[v] = u;
                return true;
            }
        }
        dist[u] = -1;
        return false;
    }

    int maxMatching() {
        int matching = 0;
        while (bfs()) {
            for (int u = 0; u < nL; ++u)
                if (pairU[u] == -1 && dfs(u))
                    ++matching;
        }
        return matching;
    }
};

/* ---------- Main ---------- */
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // 1) Try to bipartition the graph (undirected)
    vector<int> color(g.n, -1);
    bool isBip = true;
    for (int start = 0; start < g.n; ++start) if (color[start] == -1) {
        queue<int> q;
        color[start] = 0;
        q.push(start);
        while (!q.empty() && isBip) {
            int u = q.front(); q.pop();
            for (const auto &e : g.edges) {
                int v = -1;
                if (e.u == u) v = e.v;
                else if (e.v == u) v = e.u;
                if (v == -1) continue;
                if (color[v] == -1) {
                    color[v] = color[u] ^ 1;
                    q.push(v);
                } else if (color[v] == color[u]) {
                    isBip = false;
                    break;
                }
            }
        }
        if (!isBip) break;
    }

    vector<int> cover;

    if (isBip) {
        // Build left/right index mapping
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
            // ignore edges inside same side (should not exist in bipartite)
        }
        hk.maxMatching();

        // Build alternating reachability from free left vertices
        vector<char> visL(nL, 0), visR(nR, 0);
        queue<int> q;
        for (int u = 0; u < nL; ++u)
            if (hk.pairU[u] == -1) {
                visL[u] = 1;
                q.push(u);
            }
        while (!q.empty()) {
            int u = q.front(); q.pop(); // left vertex
            for (int v : hk.adj[u]) {
                if (!visR[v] && hk.pairU[u] != v) { // edge not in matching
                    visR[v] = 1;
                    int pu = hk.pairV[v];
                    if (pu != -1 && !visL[pu]) {
                        visL[pu] = 1;
                        q.push(pu);
                    }
                }
            }
        }

        // Minimum vertex cover = (L \ Z) ∪ (R ∩ Z)
        for (int i = 0; i < g.n; ++i) {
            if (color[i] == 0) {
                int lid = leftId[i];
                if (!visL[lid]) cover.push_back(i);
            } else {
                int rid = rightId[i];
                if (visR[rid]) cover.push_back(i);
            }
        }
    } else {
        // Fallback: maximal matching 2‑approximation
        vector<char> matched(g.n, 0), inCover(g.n, 0);
        for (const auto &e : g.edges) {
            int u = e.u, v = e.v;
            if (!matched[u] && !matched[v]) {
                matched[u] = matched[v] = 1;
                inCover[u] = inCover[v] = 1;
            }
        }
        for (int i = 0; i < g.n; ++i) if (inCover[i]) cover.push_back(i);
    }

    sort(cover.begin(), cover.end());
    cout << "[";
    for (size_t i = 0; i < cover.size(); ++i) {
        if (i) cout << ", ";
        cout << cover[i];
    }
    cout << "]\n";
    return 0;
}
