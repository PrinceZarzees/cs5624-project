// ---------------------------------------------------------------------------
// Minimum Vertex Cover – hybrid exact/approximate solver with kernelization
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
    vector<char> curCover(n, 0);
    function<void(uint64_t,int)> dfs = [&](uint64_t alive, int curSize) {
        if (curSize >= best) return;
        if (!alive) { best = curSize; bestCover = curCover; return; }

        // degree‑1 reduction (forced neighbor)
        for (int v = 0; v < n; ++v) if (alive >> v & 1ULL) {
            uint64_t nb = adjMask[v] & alive;
            if (nb && (nb & (nb - 1)) == 0) {
                int u = __builtin_ctzll(nb);
                curCover[u] = 1;
                dfs(alive & ~(1ULL << u), curSize + 1);
                curCover[u] = 0;
                return;
            }
        }

        // greedy maximal matching lower bound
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
            if (curSize + match >= best) return;
        }

        // pick any uncovered edge
        int u = -1, v = -1;
        for (auto [a,b] : edges) {
            if ((alive >> a & 1ULL) && (alive >> b & 1ULL)) {
                u = a; v = b; break;
            }
        }
        if (u == -1) { best = curSize; bestCover = curCover; return; }

        // branch on u
        curCover[u] = 1;
        dfs(alive & ~(1ULL << u), curSize + 1);
        curCover[u] = 0;

        // branch on v
        curCover[v] = 1;
        dfs(alive & ~(1ULL << v), curSize + 1);
        curCover[v] = 0;
    };
    uint64_t all = (n == 64) ? ~0ULL : ((1ULL << n) - 1);
    dfs(all, 0);
}

/*** Kernel reduction for small graphs (≤64) ***/
static void kernel_reduce(int n,
                          const vector<vector<int>>& adjFull,
                          vector<char>& forced,
                          vector<char>& removed,
                          vector<int>& mapNew,
                          int &newN,
                          vector<pair<int,int>>& newEdges) {
    forced.assign(n, 0);
    removed.assign(n, 0);
    vector<int> degree(n);
    for (int i = 0; i < n; ++i) degree[i] = (int)adjFull[i].size();

    bool changed = true;
    while (changed) {
        changed = false;
        for (int v = 0; v < n; ++v) if (!removed[v]) {
            if (degree[v] == 0) {
                removed[v] = 1;
                changed = true;
            } else if (degree[v] == 1) {
                int u = -1;
                for (int w : adjFull[v]) if (!removed[w]) { u = w; break; }
                if (u != -1 && !forced[u]) {
                    forced[u] = 1;
                    removed[u] = 1;
                    for (int w : adjFull[u]) if (!removed[w]) {
                        degree[w]--;
                    }
                    changed = true;
                }
                removed[v] = 1; // v is now covered by u, can be removed
                changed = true;
            }
        }
    }

    // build mapping for remaining vertices
    mapNew.assign(n, -1);
    newN = 0;
    for (int i = 0; i < n; ++i) if (!removed[i]) mapNew[i] = newN++;
    newEdges.clear();
    for (int i = 0; i < n; ++i) if (!removed[i]) {
        for (int j : adjFull[i]) if (i < j && !removed[j]) {
            newEdges.emplace_back(mapNew[i], mapNew[j]);
        }
    }
}

/*** Improve approximation with kernel + exact on residual ***/
static vector<char> improve_with_kernel(const Graph& g,
                                        const vector<vector<int>>& adj,
                                        const vector<char>& approxCover) {
    int n = g.n;
    vector<char> inCover = approxCover;
    vector<char> removed(n, 0);
    vector<int> degree(n);
    for (int i = 0; i < n; ++i) degree[i] = (int)adj[i].size();

    int ub = 0;
    for (int i = 0; i < n; ++i) if (inCover[i]) ++ub;

    queue<int> q;
    for (int i = 0; i < n; ++i) q.push(i);

    auto force_vertex = [&](int v) {
        if (removed[v] || inCover[v]) return;
        inCover[v] = 1;
        --ub;
        removed[v] = 1;
        for (int w : adj[v]) if (!removed[w]) {
            --degree[w];
            q.push(w);
        }
    };

    while (!q.empty()) {
        int v = q.front(); q.pop();
        if (removed[v]) continue;
        if (degree[v] == 0) { removed[v] = 1; continue; }
        if (degree[v] == 1) {
            int u = -1;
            for (int w : adj[v]) if (!removed[w]) { u = w; break; }
            if (u != -1) force_vertex(u);
            continue;
        }
        if (degree[v] > ub) force_vertex(v);
    }

    // remaining subgraph
    vector<int> remMap(n, -1), remList;
    for (int i = 0; i < n; ++i) if (!removed[i]) {
        remMap[i] = (int)remList.size();
        remList.push_back(i);
    }
    int r = remList.size();
    if (r == 0) return inCover;
    if (r <= 64) {
        vector<uint64_t> adjMask(r, 0);
        vector<pair<int,int>> edgeList;
        for (auto &e : g.edges) {
            int a = e.u, b = e.v;
            if (removed[a] || removed[b]) continue;
            int ia = remMap[a], ib = remMap[b];
            adjMask[ia] |= (1ULL << ib);
            adjMask[ib] |= (1ULL << ia);
            edgeList.emplace_back(ia, ib);
        }
        vector<char> bestSmall;
        exact_vc_small(edgeList, adjMask, r, bestSmall);
        for (int i = 0; i < r; ++i)
            if (bestSmall[i]) inCover[remList[i]] = 1;
    }
    return inCover;
}

/*** Main ***/
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    int n = g.n;
    vector<vector<int>> adj(n);
    for (auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    // bipartite test
    vector<int> col(n, -1);
    bool bip = true;
    for (int s = 0; s < n && bip; ++s) if (col[s] == -1) {
        queue<int> qq; qq.push(s); col[s] = 0;
        while (!qq.empty() && bip) {
            int u = qq.front(); qq.pop();
            for (int v : adj[u]) {
                if (col[v] == -1) { col[v] = col[u] ^ 1; qq.push(v); }
                else if (col[v] == col[u]) { bip = false; break; }
            }
        }
    }

    vector<char> inCover(n, 0);
    if (bip) {
        // build left adjacency for HK
        vector<vector<int>> adjL(n);
        for (auto &e : g.edges) {
            int u = e.u, v = e.v;
            if (col[u] == 0 && col[v] == 1) adjL[u].push_back(v);
            else if (col[u] == 1 && col[v] == 0) adjL[v].push_back(u);
        }
        HopcroftKarp hk(n, col, adjL);
        hk.max_match();

        // König construction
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
    } else if (n <= 64) {
        // kernel reduction before exact
        vector<char> forced, removed;
        vector<int> mapNew;
        int newN;
        vector<pair<int,int>> newEdges;
        kernel_reduce(n, adj, forced, removed, mapNew, newN, newEdges);

        // build masks for reduced graph
        vector<uint64_t> adjMask(newN, 0);
        for (auto [a,b] : newEdges) {
            adjMask[a] |= (1ULL << b);
            adjMask[b] |= (1ULL << a);
        }

        vector<char> bestSmall;
        if (newN > 0) exact_vc_small(newEdges, adjMask, newN, bestSmall);

        // combine forced and bestSmall
        for (int i = 0; i < n; ++i) if (forced[i]) inCover[i] = 1;
        for (int i = 0; i < newN; ++i)
            if (bestSmall[i]) {
                int orig = -1;
                for (int v = 0; v < n; ++v)
                    if (mapNew[v] == i) { orig = v; break; }
                if (orig != -1) inCover[orig] = 1;
            }
    } else {
        // 2‑approximation (maximal matching) then improve
        vector<char> approx(n, 0);
        for (auto &e : g.edges)
            if (!approx[e.u] && !approx[e.v]) {
                approx[e.u] = approx[e.v] = 1;
            }
        inCover = improve_with_kernel(g, adj, approx);
    }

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
