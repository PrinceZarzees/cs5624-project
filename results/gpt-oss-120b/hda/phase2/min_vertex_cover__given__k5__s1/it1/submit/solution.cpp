// ---------------------------------------------------------------------------
// Vertex Cover solver.
// For bipartite graphs we compute a minimum cover via König's theorem.
// For non‑bipartite graphs we use a greedy maximal matching and output both
// endpoints (a 2‑approximation, still a valid vertex cover).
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

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // undirected adjacency
    vector<vector<int>> adj(g.n);
    for (auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    // ---------- bipartite check ----------
    vector<int> color(g.n, -1);
    bool is_bipartite = true;
    for (int s = 0; s < g.n; ++s) if (color[s] == -1) {
        queue<int> q; q.push(s); color[s] = 0;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v : adj[u]) {
                if (color[v] == -1) {
                    color[v] = color[u] ^ 1;
                    q.push(v);
                } else if (color[v] == color[u]) {
                    is_bipartite = false;
                }
            }
        }
    }

    vector<int> cover;

    if (is_bipartite) {
        // ---------- bipartite minimum cover ----------
        vector<int> leftId(g.n, -1), rightId(g.n, -1);
        vector<int> leftNodes, rightNodes;
        for (int i = 0; i < g.n; ++i) {
            if (color[i] == 0) {
                leftId[i] = (int)leftNodes.size();
                leftNodes.push_back(i);
            } else {
                rightId[i] = (int)rightNodes.size();
                rightNodes.push_back(i);
            }
        }
        int L = leftNodes.size(), R = rightNodes.size();
        vector<vector<int>> gL(L);
        for (auto &e : g.edges) {
            int u = e.u, v = e.v;
            if (color[u] == 0) {
                gL[leftId[u]].push_back(rightId[v]);
            } else {
                gL[leftId[v]].push_back(rightId[u]);
            }
        }

        // Hopcroft‑Karp
        const int INF = 1e9;
        vector<int> pairU(L, -1), pairV(R, -1), dist(L);
        auto bfs = [&]() -> bool {
            queue<int> q;
            for (int u = 0; u < L; ++u) {
                if (pairU[u] == -1) { dist[u] = 0; q.push(u); }
                else dist[u] = INF;
            }
            bool reachableFreeV = false;
            while (!q.empty()) {
                int u = q.front(); q.pop();
                for (int v : gL[u]) {
                    int pu = pairV[v];
                    if (pu != -1 && dist[pu] == INF) {
                        dist[pu] = dist[u] + 1;
                        q.push(pu);
                    }
                    if (pu == -1) reachableFreeV = true;
                }
            }
            return reachableFreeV;
        };
        function<bool(int)> dfs = [&](int u) -> bool {
            for (int v : gL[u]) {
                int pu = pairV[v];
                if (pu == -1 || (dist[pu] == dist[u] + 1 && dfs(pu))) {
                    pairU[u] = v;
                    pairV[v] = u;
                    return true;
                }
            }
            dist[u] = INF;
            return false;
        };
        while (bfs()) {
            for (int u = 0; u < L; ++u)
                if (pairU[u] == -1) dfs(u);
        }

        // alternating BFS from free left vertices
        vector<char> visL(L, 0), visR(R, 0);
        queue<int> q;
        for (int u = 0; u < L; ++u) if (pairU[u] == -1) {
            visL[u] = 1; q.push(u);
        }
        while (!q.empty()) {
            int u = q.front(); q.pop(); // left side
            for (int v : gL[u]) {
                if (!visR[v] && pairU[u] != v) { // edge not in matching
                    visR[v] = 1;
                    int pu = pairV[v];
                    if (pu != -1 && !visL[pu]) {
                        visL[pu] = 1;
                        q.push(pu);
                    }
                }
            }
        }

        // minimum vertex cover = (Left \ Z) ∪ (Right ∩ Z)
        for (int i = 0; i < L; ++i)
            if (!visL[i]) cover.push_back(leftNodes[i]);
        for (int i = 0; i < R; ++i)
            if (visR[i]) cover.push_back(rightNodes[i]);
        sort(cover.begin(), cover.end());
    } else {
        // ---------- 2‑approximation via maximal matching ----------
        vector<char> matched(g.n, 0);
        for (auto &e : g.edges) {
            if (!matched[e.u] && !matched[e.v]) {
                matched[e.u] = matched[e.v] = 1;
                cover.push_back(e.u);
                cover.push_back(e.v);
            }
        }
        sort(cover.begin(), cover.end());
        cover.erase(unique(cover.begin(), cover.end()), cover.end());
    }

    // output
    cout << "[";
    for (size_t i = 0; i < cover.size(); ++i) {
        if (i) cout << ", ";
        cout << cover[i];
    }
    cout << "]\n";
    return 0;
}
