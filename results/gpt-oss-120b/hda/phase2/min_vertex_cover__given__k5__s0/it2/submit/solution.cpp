// ---------------------------------------------------------------------------
// Minimum Vertex Cover – exact for bipartite graphs,
// heuristic 2‑approximation with random greedy + reduction for general graphs.
// ---------------------------------------------------------------------------
#include <bits/stdc++.h>
using namespace std;

struct Edge { int u, v; long long w; };
struct Graph {
    int n = 0; long long m = 0;
    bool directed = false, weighted = false;
    vector<Edge> edges;
    int query_k = 0; vector<long long> query;
};

static Graph read_graph() {
    Graph g; int d = 0, w = 0;
    if (!(cin >> g.n >> g.m >> d >> w)) return g;
    g.directed = d; g.weighted = w;
    g.edges.resize(g.m);
    for (auto &e : g.edges) {
        cin >> e.u >> e.v; e.w = 1;
        if (g.weighted) cin >> e.w;
    }
    int k = 0;
    if (cin >> k) { g.query_k = k; g.query.resize(k); for (auto &q : g.query) cin >> q; }
    return g;
}

/*** Hopcroft‑Karp for bipartite matching ***/
struct HopcroftKarp {
    int n; const vector<int> &col; const vector<vector<int>> &adjL;
    vector<int> matchL, matchR, dist;
    HopcroftKarp(int N, const vector<int> &C, const vector<vector<int>> &A)
        : n(N), col(C), adjL(A), matchL(N, -1), matchR(N, -1), dist(N) {}
    bool bfs() {
        queue<int> q; const int INF = 1e9;
        for (int u = 0; u < n; ++u) {
            if (col[u] == 0) {
                dist[u] = (matchL[u] == -1 ? 0 : INF);
                if (matchL[u] == -1) q.push(u);
            } else dist[u] = INF;
        }
        bool found = false;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v : adjL[u]) {
                int mu = matchR[v];
                if (mu != -1 && dist[mu] == INF) {
                    dist[mu] = dist[u] + 1;
                    q.push(mu);
                }
                if (mu == -1) found = true;
            }
        }
        return found;
    }
    bool dfs(int u) {
        for (int v : adjL[u]) {
            int mu = matchR[v];
            if (mu == -1 || (dist[mu] == dist[u] + 1 && dfs(mu))) {
                matchL[u] = v; matchR[v] = u; return true;
            }
        }
        dist[u] = 1e9;
        return false;
    }
    void max_match() {
        while (bfs())
            for (int u = 0; u < n; ++u)
                if (col[u] == 0 && matchL[u] == -1) dfs(u);
    }
};

/*** Greedy 2‑approximation (deterministic) ***/
static vector<char> greedy_det(const Graph& g) {
    vector<char> cov(g.n, 0);
    for (auto &e : g.edges)
        if (!cov[e.u] && !cov[e.v]) {
            cov[e.u] = cov[e.v] = 1;
        }
    return cov;
}

/*** Greedy 2‑approximation with random edge order ***/
static vector<char> greedy_rand(const Graph& g, mt19937 &rng) {
    vector<char> cov(g.n, 0);
    vector<int> idx(g.edges.size());
    iota(idx.begin(), idx.end(), 0);
    shuffle(idx.begin(), idx.end(), rng);
    for (int id : idx) {
        const auto &e = g.edges[id];
        if (!cov[e.u] && !cov[e.v]) {
            cov[e.u] = cov[e.v] = 1;
        }
    }
    return cov;
}

/*** Post‑processing: remove redundant vertices ***/
static void improve_cover(const Graph& g, vector<char>& cover) {
    int n = g.n;
    vector<vector<int>> adj(n);
    for (auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    bool changed = true;
    while (changed) {
        changed = false;
        for (int v = 0; v < n; ++v) if (cover[v]) {
            bool needed = false;
            for (int u : adj[v])
                if (!cover[u]) { needed = true; break; }
            if (!needed) {
                cover[v] = 0;
                changed = true;
            }
        }
    }
}

/*** Main ***/
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    int n = g.n;

    // adjacency list (undirected)
    vector<vector<int>> adj(n);
    for (auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    // ---- Check bipartite for exact solution ----
    vector<int> col(n, -1);
    bool bip = true;
    for (int s = 0; s < n && bip; ++s) if (col[s] == -1) {
        queue<int> q; q.push(s); col[s] = 0;
        while (!q.empty() && bip) {
            int u = q.front(); q.pop();
            for (int v : adj[u]) {
                if (col[v] == -1) { col[v] = col[u] ^ 1; q.push(v); }
                else if (col[v] == col[u]) { bip = false; break; }
            }
        }
    }

    vector<char> inCover(n, 0);

    if (bip) {
        // König's theorem: min vertex cover from max matching
        vector<vector<int>> adjL(n);
        for (auto &e : g.edges) {
            int u = e.u, v = e.v;
            if (col[u] == 0 && col[v] == 1) adjL[u].push_back(v);
            else if (col[u] == 1 && col[v] == 0) adjL[v].push_back(u);
        }
        HopcroftKarp hk(n, col, adjL);
        hk.max_match();

        vector<char> visL(n, 0), visR(n, 0);
        queue<int> q;
        for (int u = 0; u < n; ++u)
            if (col[u] == 0 && hk.matchL[u] == -1) { visL[u] = 1; q.push(u); }
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v : adjL[u]) {
                if (!visR[v] && hk.matchL[u] != v) {
                    visR[v] = 1;
                    int mu = hk.matchR[v];
                    if (mu != -1 && !visL[mu]) { visL[mu] = 1; q.push(mu); }
                }
            }
        }
        for (int i = 0; i < n; ++i) {
            if (col[i] == 0 && !visL[i]) inCover[i] = 1;
            if (col[i] == 1 &&  visR[i]) inCover[i] = 1;
        }
    } else {
        // heuristic: multiple random greedy runs, keep best
        vector<char> best = greedy_det(g);
        improve_cover(g, best);
        size_t bestSize = count(best.begin(), best.end(), 1);
        mt19937 rng((unsigned)chrono::high_resolution_clock::now().time_since_epoch().count());
        const int ITER = 30;
        for (int it = 0; it < ITER; ++it) {
            vector<char> cur = greedy_rand(g, rng);
            improve_cover(g, cur);
            size_t curSize = count(cur.begin(), cur.end(), 1);
            if (curSize < bestSize) {
                bestSize = curSize;
                best.swap(cur);
            }
        }
        inCover.swap(best);
    }

    // final cleanup
    improve_cover(g, inCover);

    // output
    vector<int> ans;
    for (int i = 0; i < n; ++i) if (inCover[i]) ans.push_back(i);
    sort(ans.begin(), ans.end());
    cout << "[";
    for (size_t i = 0; i < ans.size(); ++i) {
        if (i) cout << ", ";
        cout << ans[i];
    }
    cout << "]\n";
    return 0;
}
