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
    vector<vector<int>> adj;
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
        int match = 0;
        while (bfs()) {
            for (int u = 0; u < nL; ++u)
                if (pairU[u] == -1 && dfs(u))
                    ++match;
        }
        return match;
    }
};

/* ---------- Exact branch‑and‑bound for small graphs ---------- */
struct ExactVC {
    int n;
    vector<uint64_t> adj;          // adjacency mask (n ≤ 64)
    uint64_t bestMask = 0;
    int bestSize = INT_MAX;

    ExactVC(int n_, const vector<pair<int,int>>& edges) : n(n_), adj(n,0) {
        for (auto [u,v] : edges) {
            adj[u] |= 1ULL<<v;
            adj[v] |= 1ULL<<u;
        }
    }

    // greedy upper bound (maximal matching)
    int greedyUpper(uint64_t mask) {
        uint64_t used = 0;
        int cnt = 0;
        while (mask) {
            int u = __builtin_ctzll(mask);
            uint64_t neigh = adj[u] & mask;
            if (neigh) {
                int v = __builtin_ctzll(neigh);
                used |= (1ULL<<u) | (1ULL<<v);
                cnt += 2;
            } else {
                used |= 1ULL<<u;
                ++cnt;
            }
            mask &= ~used;
        }
        return cnt;
    }

    void dfs(uint64_t remaining, uint64_t coverMask, int curSize) {
        if (curSize >= bestSize) return;
        if (remaining == 0) {
            bestSize = curSize;
            bestMask = coverMask;
            return;
        }
        // reduction: isolated vertex => can ignore
        int u = __builtin_ctzll(remaining);
        uint64_t nbrs = adj[u] & remaining;
        if (nbrs == 0) {
            dfs(remaining & ~(1ULL<<u), coverMask, curSize);
            return;
        }
        // reduction: degree‑1 vertex => include its neighbor
        if ((nbrs & (nbrs-1)) == 0) { // exactly one neighbor
            int v = __builtin_ctzll(nbrs);
            uint64_t newRem = remaining & ~((1ULL<<u)|(1ULL<<v));
            dfs(newRem, coverMask | (1ULL<<v), curSize+1);
            return;
        }
        // upper bound pruning
        int ub = curSize + greedyUpper(remaining);
        if (ub >= bestSize) return;

        // pick an edge (u,v)
        int v = __builtin_ctzll(nbrs);
        // branch 1: include u
        uint64_t rem1 = remaining & ~((1ULL<<u) | adj[u]);
        dfs(rem1, coverMask | (1ULL<<u), curSize+1);
        // branch 2: include v
        uint64_t rem2 = remaining & ~((1ULL<<v) | adj[v]);
        dfs(rem2, coverMask | (1ULL<<v), curSize+1);
    }

    vector<int> solve() {
        uint64_t all = (n == 64) ? ~0ULL : ((1ULL<<n)-1);
        dfs(all, 0, 0);
        vector<int> ans;
        for (int i = 0; i < n; ++i)
            if (bestMask & (1ULL<<i)) ans.push_back(i);
        return ans;
    }
};

/* ---------- Main ---------- */
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build undirected adjacency list
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    vector<int> cover;

    // Small‑graph exact solution
    if (g.n <= 50) {
        vector<pair<int,int>> edgeList;
        edgeList.reserve(g.m);
        for (const auto &e : g.edges) edgeList.emplace_back(e.u, e.v);
        ExactVC solver(g.n, edgeList);
        cover = solver.solve();
    } else {
        // Test bipartiteness
        vector<int> color(g.n, -1);
        bool bip = true;
        for (int s = 0; s < g.n && bip; ++s) if (color[s] == -1) {
            queue<int> q;
            color[s] = 0; q.push(s);
            while (!q.empty() && bip) {
                int u = q.front(); q.pop();
                for (int v : adj[u]) {
                    if (color[v] == -1) {
                        color[v] = color[u] ^ 1;
                        q.push(v);
                    } else if (color[v] == color[u]) {
                        bip = false; break;
                    }
                }
            }
        }

        if (bip) {
            // König’s theorem
            vector<int> leftId(g.n, -1), rightId(g.n, -1);
            int nL = 0, nR = 0;
            for (int i = 0; i < g.n; ++i) {
                if (color[i] == 0) leftId[i] = nL++;
                else rightId[i] = nR++;
            }
            HopcroftKarp hk(nL, nR);
            for (const auto &e : g.edges) {
                if (color[e.u] == 0 && color[e.v] == 1) hk.addEdge(leftId[e.u], rightId[e.v]);
                else if (color[e.u] == 1 && color[e.v] == 0) hk.addEdge(leftId[e.v], rightId[e.u]);
            }
            hk.maxMatching();

            vector<char> visL(nL, 0), visR(nR, 0);
            queue<int> q;
            for (int u = 0; u < nL; ++u)
                if (hk.pairU[u] == -1) { visL[u] = 1; q.push(u); }

            while (!q.empty()) {
                int u = q.front(); q.pop(); // left
                for (int v : hk.adj[u]) {
                    if (!visR[v] && hk.pairU[u] != v) { // unmatched edge
                        visR[v] = 1;
                        int pu = hk.pairV[v];
                        if (pu != -1 && !visL[pu]) {
                            visL[pu] = 1;
                            q.push(pu);
                        }
                    }
                }
            }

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
            // Maximal matching 2‑approximation
            vector<char> used(g.n, 0), inCover(g.n, 0);
            for (const auto &e : g.edges) {
                if (!used[e.u] && !used[e.v]) {
                    used[e.u] = used[e.v] = 1;
                    inCover[e.u] = inCover[e.v] = 1;
                }
            }
            for (int i = 0; i < g.n; ++i) if (inCover[i]) cover.push_back(i);
        }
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
