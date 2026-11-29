// ---------------------------------------------------------------------------
// Minimum Vertex Cover – exact for bipartite graphs, exact branch‑and‑bound
// for non‑bipartite graphs up to 64 vertices, otherwise a 2‑approximation.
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
        for (int u = 0; u < n; ++u)
            if (col[u] == 0) {
                dist[u] = (matchL[u] == -1 ? 0 : INF);
                if (matchL[u] == -1) q.push(u);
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
static void exact_vc_bitmask(const vector<pair<int,int>>& edges, int n,
                             vector<char>& best_cover) {
    // adjacency masks
    vector<uint64_t> adjMask(n, 0);
    for (auto [u,v] : edges) {
        adjMask[u] |= (1ULL<<v);
        adjMask[v] |= (1ULL<<u);
    }
    uint64_t all = (n==64)?~0ULL:((1ULL<<n)-1);
    int best = n+1;
    vector<char> curCover(n,0);
    function<void(uint64_t,int)> dfs = [&](uint64_t alive, int curSize) {
        if (curSize >= best) return;
        if (!alive) { best = curSize; best_cover = curCover; return; }

        // degree‑1 reduction
        for (int v=0; v<n; ++v) if (alive>>v &1ULL) {
            uint64_t nei = adjMask[v] & alive;
            if (!nei) continue; // isolated, ignore
            if ((nei & (nei-1))==0) { // exactly one neighbour
                int u = __builtin_ctzll(nei);
                // must take u
                curCover[u]=1;
                uint64_t remove = (1ULL<<u) | (adjMask[u] & alive);
                dfs(alive & ~remove, curSize+1);
                curCover[u]=0;
                return;
            }
        }

        // lower bound = greedy maximal matching
        {
            uint64_t tmp = alive;
            int match = 0;
            while (tmp) {
                int v = __builtin_ctzll(tmp);
                tmp &= ~(1ULL<<v);
                uint64_t nb = adjMask[v] & tmp;
                if (nb) {
                    int u = __builtin_ctzll(nb);
                    tmp &= ~(1ULL<<u);
                    ++match;
                }
            }
            if (curSize + match >= best) return;
        }

        // choose vertex with max degree
        int bestV = -1, bestDeg = -1;
        for (int v=0; v<n; ++v) if (alive>>v &1ULL) {
            int deg = __builtin_popcountll(adjMask[v] & alive);
            if (deg > bestDeg) { bestDeg = deg; bestV = v; }
        }
        int v = bestV;
        // branch 1: take v
        curCover[v]=1;
        uint64_t removeV = (1ULL<<v) | (adjMask[v] & alive);
        dfs(alive & ~removeV, curSize+1);
        curCover[v]=0;
        // branch 2: take all neighbours of v
        uint64_t nb = adjMask[v] & alive;
        if (nb) {
            vector<int> changed;
            uint64_t alive2 = alive;
            for (int u=0; u<n; ++u) if (nb>>u &1ULL) {
                curCover[u]=1; ++curSize;
                changed.push_back(u);
                alive2 &= ~( (1ULL<<u) | (adjMask[u] & alive2) );
            }
            // also remove v (still uncovered)
            alive2 &= ~(1ULL<<v);
            dfs(alive2, curSize);
            for (int u:changed) curCover[u]=0;
        }
    };
    dfs(all,0);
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
        queue<int> q; q.push(s); col[s]=0;
        while (!q.empty() && bip) {
            int u = q.front(); q.pop();
            for (int v: adj[u]) {
                if (col[v]==-1) { col[v]=col[u]^1; q.push(v); }
                else if (col[v]==col[u]) { bip=false; break; }
            }
        }
    }

    vector<char> inCover(n,0);

    if (bip) {
        // build left→right adjacency
        vector<vector<int>> adjL(n);
        for (auto &e : g.edges) {
            int u=e.u, v=e.v;
            if (col[u]==0 && col[v]==1) adjL[u].push_back(v);
            else if (col[u]==1 && col[v]==0) adjL[v].push_back(u);
        }
        HopcroftKarp hk(n,col,adjL);
        hk.max_match();
        // König construction
        vector<char> visL(n,0), visR(n,0);
        queue<int> q;
        for (int u=0; u<n; ++u)
            if (col[u]==0 && hk.matchL[u]==-1) { visL[u]=1; q.push(u); }
        while (!q.empty()) {
            int u=q.front(); q.pop();
            for (int v: adjL[u]) {
                if (!visR[v] && hk.matchL[u]!=v) {
                    visR[v]=1;
                    int mu=hk.matchR[v];
                    if (mu!=-1 && !visL[mu]) { visL[mu]=1; q.push(mu); }
                }
            }
        }
        for (int u=0; u<n; ++u) {
            if (col[u]==0 && !visL[u]) inCover[u]=1;
            if (col[u]==1 &&  visR[u]) inCover[u]=1;
        }
    } else if (n <= 64) {
        vector<pair<int,int>> edgeList;
        edgeList.reserve(g.edges.size());
        for (auto &e: g.edges) edgeList.emplace_back(e.u,e.v);
        vector<char> exactCover;
        exact_vc_bitmask(edgeList,n,exactCover);
        inCover = exactCover;
    } else {
        // simple 2‑approximation
        for (auto &e : g.edges)
            if (!inCover[e.u] && !inCover[e.v]) {
                inCover[e.u]=inCover[e.v]=1;
            }
    }

    vector<int> ans;
    for (int i=0;i<n;++i) if (inCover[i]) ans.push_back(i);
    sort(ans.begin(), ans.end());

    cout << "[";
    for (size_t i=0;i<ans.size();++i) {
        if (i) cout << ", ";
        cout << ans[i];
    }
    cout << "]\n";
    return 0;
}
