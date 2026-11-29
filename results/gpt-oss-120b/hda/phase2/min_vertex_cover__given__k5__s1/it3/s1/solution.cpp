// ---------------------------------------------------------------------------
// Minimum (or near‑minimum) vertex cover solver.
// Uses exact König's theorem for bipartite graphs, otherwise a high‑degree
// greedy heuristic followed by a simple reduction to obtain a minimal cover.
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

    // Build undirected adjacency list (ignore directed flag as problem is undirected)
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
        // ---------- exact minimum cover for bipartite ----------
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
            if (color[u] == 0) gL[leftId[u]].push_back(rightId[v]);
            else gL[leftId[v]].push_back(rightId[u]);
        }
        const int INF = 1e9;
        vector<int> pairU(L, -1), pairV(R, -1), dist(L);
        auto bfs = [&]() -> bool {
            queue<int> q;
            for (int u = 0; u < L; ++u) {
                if (pairU[u] == -1) { dist[u] = 0; q.push(u); }
                else dist[u] = INF;
            }
            bool reachFreeV = false;
            while (!q.empty()) {
                int u = q.front(); q.pop();
                for (int v : gL[u]) {
                    int pu = pairV[v];
                    if (pu != -1 && dist[pu] == INF) {
                        dist[pu] = dist[u] + 1;
                        q.push(pu);
                    }
                    if (pu == -1) reachFreeV = true;
                }
            }
            return reachFreeV;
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
        while (bfs())
            for (int u = 0; u < L; ++u)
                if (pairU[u] == -1) dfs(u);

        // alternating BFS from free left vertices
        vector<char> visL(L, 0), visR(R, 0);
        queue<int> q;
        for (int u = 0; u < L; ++u)
            if (pairU[u] == -1) { visL[u] = 1; q.push(u); }
        while (!q.empty()) {
            int u = q.front(); q.pop(); // left side
            for (int v : gL[u]) {
                if (!visR[v] && pairU[u] != v) { // unmatched edge
                    visR[v] = 1;
                    int pu = pairV[v];
                    if (pu != -1 && !visL[pu]) {
                        visL[pu] = 1;
                        q.push(pu);
                    }
                }
            }
        }
        for (int i = 0; i < L; ++i)
            if (!visL[i]) cover.push_back(leftNodes[i]);
        for (int i = 0; i < R; ++i)
            if (visR[i]) cover.push_back(rightNodes[i]);
    } else {
        // ---------- greedy high‑degree heuristic ----------
        vector<int> deg(g.n);
        for (int i = 0; i < g.n; ++i) deg[i] = (int)adj[i].size();
        vector<char> alive(g.n, 1);
        priority_queue<pair<int,int>> pq;
        for (int i = 0; i < g.n; ++i) if (deg[i] > 0) pq.emplace(deg[i], i);
        while (!pq.empty()) {
            auto [d, u] = pq.top(); pq.pop();
            if (!alive[u] || deg[u] != d) continue;
            if (d == 0) break;
            cover.push_back(u);
            alive[u] = 0;
            for (int v : adj[u]) {
                if (alive[v]) {
                    deg[v]--;
                    if (deg[v] > 0) pq.emplace(deg[v], v);
                }
            }
            deg[u] = 0;
        }
        sort(cover.begin(), cover.end());
        cover.erase(unique(cover.begin(), cover.end()), cover.end());
    }

    // ---------- reduction to a minimal cover ----------
    vector<char> inCover(g.n, 0);
    for (int v : cover) inCover[v] = 1;
    // iterate vertices in ascending order; try to remove if still covered
    for (int v = 0; v < g.n; ++v) if (inCover[v]) {
        bool canRemove = true;
        for (int nb : adj[v]) {
            if (!inCover[nb]) { canRemove = false; break; }
        }
        if (canRemove) inCover[v] = 0;
    }
    vector<int> finalCover;
    for (int i = 0; i < g.n; ++i) if (inCover[i]) finalCover.push_back(i);
    sort(finalCover.begin(), finalCover.end());

    // output
    cout << "[";
    for (size_t i = 0; i < finalCover.size(); ++i) {
        if (i) cout << ", ";
        cout << finalCover[i];
    }
    cout << "]\n";
    return 0;
}
