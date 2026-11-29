// ---------------------------------------------------------------------------
// Minimum Vertex Cover – exact for bipartite graphs,
// exact (branch‑and‑bound) for reduced kernels (≤64 vertices),
// otherwise a kernelised 2‑approximation with post‑processing removal.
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

/*** Exact branch‑and‑bound for ≤64 vertices ***/
static void exact_vc_small(const vector<pair<int,int>>& edges,
                           const vector<uint64_t>& adjMask,
                           int n,
                           vector<char>& bestCover) {
    int best = n + 1;
    vector<char> cur(n, 0);
    function<void(uint64_t,int)> dfs = [&](uint64_t alive, int sz) {
        if (sz >= best) return;
        if (!alive) { best = sz; bestCover = cur; return; }

        // degree‑1 reduction (forced neighbor)
        for (int v = 0; v < n; ++v) if (alive >> v & 1ULL) {
            uint64_t nb = adjMask[v] & alive;
            if (nb && (nb & (nb - 1)) == 0) {
                int u = __builtin_ctzll(nb);
                cur[u] = 1;
                uint64_t rm = (1ULL << u) | (adjMask[u] & alive);
                dfs(alive & ~rm, sz + 1);
                cur[u] = 0;
                return;
            }
        }

        // lower bound: greedy maximal matching
        {
            uint64_t tmp = alive;
            int match = 0;
            while (tmp) {
                int v = __builtin_ctzll(tmp);
                tmp &= ~(1ULL << v);
                uint64_t nb = adjMask[v] & tmp;
                if (nb) {
                    int u = __builtin_ctzll(nb);
                    tmp &= ~(1ULL << u);
                    ++match;
                }
            }
            if (sz + match >= best) return;
        }

        // pick any uncovered edge
        int a = -1, b = -1;
        for (auto [x,y] : edges)
            if ((alive >> x & 1ULL) && (alive >> y & 1ULL)) {
                a = x; b = y; break;
            }
        if (a == -1) { best = sz; bestCover = cur; return; }

        // branch on a
        cur[a] = 1;
        uint64_t remA = (1ULL << a) | (adjMask[a] & alive);
        dfs(alive & ~remA, sz + 1);
        cur[a] = 0;

        // branch on b
        cur[b] = 1;
        uint64_t remB = (1ULL << b) | (adjMask[b] & alive);
        dfs(alive & ~remB, sz + 1);
        cur[b] = 0;
    };
    uint64_t all = (n == 64) ? ~0ULL : ((1ULL << n) - 1);
    dfs(all, 0);
}

/*** Greedy 2‑approximation (initial upper bound) ***/
static vector<char> greedy_2approx(const Graph& g) {
    vector<char> cov(g.n, 0);
    for (auto &e : g.edges)
        if (!cov[e.u] && !cov[e.v]) {
            cov[e.u] = cov[e.v] = 1;
        }
    return cov;
}

/*** Kernelisation + exact solve for remaining part ***/
static vector<char> solve_general(const Graph& g,
                                  const vector<vector<int>>& adj,
                                  const vector<char>& initCover) {
    int n = g.n;
    vector<char> inCover = initCover;
    vector<char> removed(n, 0);
    vector<int> degree(n);
    for (int i = 0; i < n; ++i) degree[i] = (int)adj[i].size();

    // current upper bound = size of current cover
    int ub = 0;
    for (int i = 0; i < n; ++i) if (inCover[i]) ++ub;

    bool changed = true;
    while (changed) {
        changed = false;
        // degree‑0 removal
        for (int v = 0; v < n; ++v) if (!removed[v] && degree[v] == 0) {
            removed[v] = 1; changed = true;
        }
        // degree‑1 reduction (force neighbour)
        for (int v = 0; v < n; ++v) if (!removed[v] && degree[v] == 1) {
            int u = -1;
            for (int w : adj[v]) if (!removed[w]) { u = w; break; }
            if (u != -1 && !inCover[u]) {
                inCover[u] = 1;
                --ub;
                removed[u] = 1;
                for (int w : adj[u]) if (!removed[w]) --degree[w];
                changed = true;
            }
        }
        // high degree > ub reduction
        for (int v = 0; v < n; ++v) if (!removed[v] && degree[v] > ub) {
            if (!inCover[v]) {
                inCover[v] = 1;
                --ub;
            }
            removed[v] = 1;
            for (int w : adj[v]) if (!removed[w]) --degree[w];
            changed = true;
        }
    }

    // collect remaining vertices
    vector<int> mapIdx(n, -1);
    vector<int> rem;
    for (int i = 0; i < n; ++i)
        if (!removed[i]) { mapIdx[i] = (int)rem.size(); rem.push_back(i); }

    if (rem.empty()) return inCover;

    if ((int)rem.size() <= 64) {
        int r = rem.size();
        vector<uint64_t> mask(r, 0);
        vector<pair<int,int>> edges;
        for (auto &e : g.edges) {
            int a = mapIdx[e.u], b = mapIdx[e.v];
            if (a == -1 || b == -1) continue;
            mask[a] |= (1ULL << b);
            mask[b] |= (1ULL << a);
            edges.emplace_back(a, b);
        }
        vector<char> best;
        exact_vc_small(edges, mask, r, best);
        for (int i = 0; i < r; ++i)
            if (best[i]) inCover[ rem[i] ] = 1;
        return inCover;
    }

    // otherwise keep the current (approx) cover
    return inCover;
}

/*** Post‑processing: try to delete redundant vertices ***/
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

    // ---- Bipartite exact via König ----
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
        vector<char> approx = greedy_2approx(g);
        inCover = solve_general(g, adj, approx);
    }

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
