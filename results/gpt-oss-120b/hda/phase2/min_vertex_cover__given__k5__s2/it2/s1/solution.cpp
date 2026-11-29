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

/* ---------- Hopcroft‑Karp for bipartite graphs ---------- */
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
        int matching = 0;
        while (bfs()) {
            for (int u = 0; u < nL; ++u)
                if (pairU[u] == -1 && dfs(u))
                    ++matching;
        }
        return matching;
    }
};

/* ---------- Exact VC for n <= 60 using bit‑mask ---------- */
struct ExactVC {
    int n;
    vector<uint64_t> nbMask; // neighbor mask for each vertex
    int bestSize;
    uint64_t bestMask;

    ExactVC(int n_, const vector<Edge>& edges) : n(n_), bestSize(INT_MAX), bestMask(0) {
        nbMask.assign(n, 0);
        for (const auto &e : edges) {
            nbMask[e.u] |= 1ULL << e.v;
            nbMask[e.v] |= 1ULL << e.u;
        }
    }

    // greedy matching lower bound on current vertex set (mask)
    int matchingLB(uint64_t mask) const {
        uint64_t work = mask;
        int cnt = 0;
        while (work) {
            int v = __builtin_ctzll(work);
            uint64_t neigh = nbMask[v] & work;
            if (neigh == 0) { work &= ~(1ULL << v); continue; }
            int u = __builtin_ctzll(neigh);
            // match v-u
            work &= ~(1ULL << v);
            work &= ~(1ULL << u);
            ++cnt;
        }
        return cnt;
    }

    void kernelize(uint64_t &mask, int &curSize) {
        bool changed = true;
        while (changed) {
            changed = false;
            // degree 0 removal
            uint64_t isolated = 0;
            uint64_t temp = mask;
            while (temp) {
                int v = __builtin_ctzll(temp);
                temp &= temp - 1;
                if ((nbMask[v] & mask) == 0) isolated |= 1ULL << v;
            }
            if (isolated) {
                mask &= ~isolated;
                changed = true;
                continue;
            }
            // degree 1 rule: if v has exactly one neighbor u, include u
            temp = mask;
            while (temp) {
                int v = __builtin_ctzll(temp);
                temp &= temp - 1;
                uint64_t neigh = nbMask[v] & mask;
                if (neigh && (neigh & (neigh - 1)) == 0) { // exactly one neighbor
                    int u = __builtin_ctzll(neigh);
                    // include u
                    curSize++;
                    mask &= ~((1ULL << u) | (nbMask[u])); // remove u and its incident edges
                    changed = true;
                    break;
                }
            }
            if (changed) continue;
            // high-degree rule: if deg(v) > bestSize - curSize, must include v
            int remaining = bestSize - curSize;
            temp = mask;
            while (temp) {
                int v = __builtin_ctzll(temp);
                temp &= temp - 1;
                int deg = __builtin_popcountll(nbMask[v] & mask);
                if (deg > remaining) {
                    curSize++;
                    mask &= ~((1ULL << v) | (nbMask[v]));
                    changed = true;
                    break;
                }
            }
        }
    }

    void dfs(uint64_t mask, int curSize, uint64_t curMaskCover) {
        if (curSize >= bestSize) return;
        kernelize(mask, curSize);
        if (mask == 0) {
            bestSize = curSize;
            bestMask = curMaskCover;
            return;
        }
        // lower bound
        int lb = matchingLB(mask);
        if (curSize + lb >= bestSize) return;

        // pick an edge (u,v)
        int u = __builtin_ctzll(mask);
        uint64_t neigh = nbMask[u] & mask;
        int v = __builtin_ctzll(neigh); // there is at least one

        // branch include u
        {
            uint64_t newMask = mask & ~((1ULL << u) | nbMask[u]);
            dfs(newMask, curSize + 1, curMaskCover | (1ULL << u));
        }
        // branch include v
        {
            uint64_t newMask = mask & ~((1ULL << v) | nbMask[v]);
            dfs(newMask, curSize + 1, curMaskCover | (1ULL << v));
        }
    }

    vector<int> solve() {
        uint64_t fullMask = (n == 64) ? ~0ULL : ((1ULL << n) - 1);
        dfs(fullMask, 0, 0);
        vector<int> ans;
        for (int i = 0; i < n; ++i)
            if (bestMask & (1ULL << i)) ans.push_back(i);
        return ans;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build adjacency list
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    // Test bipartiteness
    vector<int> color(g.n, -1);
    bool bip = true;
    for (int s = 0; s < g.n && bip; ++s) if (color[s] == -1) {
        queue<int> q;
        color[s] = 0; q.push(s);
        while (!q.empty() && bip) {
            int u = q.front(); q.pop();
            for (int v : adj[u]) {
                if (color[v] == -1) { color[v] = color[u] ^ 1; q.push(v); }
                else if (color[v] == color[u]) { bip = false; break; }
            }
        }
    }

    vector<int> cover;

    if (bip) {
        // König's theorem: min vertex cover = complement of max independent set = derived from max matching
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
            int u = q.front(); q.pop(); // left side
            for (int v : hk.adj[u]) {
                if (!visR[v] && hk.pairU[u] != v) {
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
    } else if (g.n <= 60) {
        ExactVC solver(g.n, g.edges);
        cover = solver.solve();
    } else {
        // 2‑approximation via maximal matching
        vector<char> used(g.n, 0), inCover(g.n, 0);
        for (const auto &e : g.edges) {
            if (!used[e.u] && !used[e.v]) {
                used[e.u] = used[e.v] = 1;
                inCover[e.u] = inCover[e.v] = 1;
            }
        }
        for (int i = 0; i < g.n; ++i)
            if (inCover[i]) cover.push_back(i);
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
