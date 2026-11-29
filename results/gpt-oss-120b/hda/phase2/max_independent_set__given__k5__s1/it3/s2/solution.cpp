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

/* undirected adjacency list */
static vector<vector<int>> adjacency_undirected(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

/* Hopcroft–Karp for bipartite matching (exact MIS via König) */
struct HopcroftKarp {
    int nL, nR;
    vector<vector<int>> adj;
    vector<int> dist, pairU, pairV;
    HopcroftKarp(int L, int R) : nL(L), nR(R), adj(L), dist(L), pairU(L, -1), pairV(R, -1) {}
    void addEdge(int u, int v) { adj[u].push_back(v); }

    bool bfs() {
        queue<int> q;
        for (int u = 0; u < nL; ++u) {
            if (pairU[u] == -1) dist[u] = 0, q.push(u);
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
        while (bfs())
            for (int u = 0; u < nL; ++u)
                if (pairU[u] == -1 && dfs(u))
                    ++matching;
        return matching;
    }
};

/* Greedy MIS on given order */
static vector<int> greedy_independent_set(const vector<vector<int>>& adj,
                                          const vector<int>& order) {
    int n = adj.size();
    vector<char> blocked(n, 0);
    vector<int> indep;
    for (int v : order) if (!blocked[v]) {
        indep.push_back(v);
        blocked[v] = 1;
        for (int nb : adj[v]) blocked[nb] = 1;
    }
    return indep;
}

/* Simple local improvement (1‑swap) */
static void improve_independent_set(const vector<vector<int>>& adj,
                                    vector<int>& indep,
                                    int maxIter = 10) {
    int n = adj.size();
    vector<char> inSet(n, 0);
    for (int v : indep) inSet[v] = 1;
    for (int it = 0; it < maxIter; ++it) {
        bool changed = false;
        for (int v = 0; v < n && !changed; ++v) if (!inSet[v]) {
            int cnt = 0, last = -1;
            for (int nb : adj[v]) if (inSet[nb]) { ++cnt; last = nb; if (cnt > 1) break; }
            if (cnt == 0) {
                indep.push_back(v);
                inSet[v] = 1;
                changed = true;
            } else if (cnt == 1) {
                inSet[last] = 0;
                indep.erase(remove(indep.begin(), indep.end(), last), indep.end());
                indep.push_back(v);
                inSet[v] = 1;
                changed = true;
            }
        }
        if (!changed) break;
    }
}

/* Deterministic pseudo‑random order based on multiplicative hash */
static vector<int> pseudo_random_order(const vector<int>& elems) {
    const uint64_t C = 11400714819323198485ULL;
    vector<pair<uint64_t,int>> vec;
    vec.reserve(elems.size());
    for (int x : elems) vec.emplace_back((uint64_t)x * C, x);
    sort(vec.begin(), vec.end(),
         [](const auto& a, const auto& b){ return a.first < b.first; });
    vector<int> order;
    order.reserve(elems.size());
    for (auto &p : vec) order.push_back(p.second);
    return order;
}

/* Kernelization: repeatedly eliminate degree 0/1 vertices (exact reductions) */
static void kernelize(const vector<vector<int>>& fullAdj,
                      vector<char>& forcedIn,
                      vector<char>& alive) {
    int n = fullAdj.size();
    vector<int> deg(n);
    for (int i = 0; i < n; ++i) deg[i] = fullAdj[i].size();
    queue<int> q;
    for (int i = 0; i < n; ++i) if (deg[i] <= 1) q.push(i);
    while (!q.empty()) {
        int v = q.front(); q.pop();
        if (!alive[v]) continue;
        if (deg[v] == 0) {                 // isolated vertex
            forcedIn[v] = 1;
            alive[v] = 0;
        } else if (deg[v] == 1) {          // leaf
            int u = -1;
            for (int nb : fullAdj[v]) if (alive[nb]) { u = nb; break; }
            if (u == -1) continue;
            forcedIn[v] = 1;               // take leaf
            alive[v] = alive[u] = 0;
            // decrease degree of neighbours of u and v
            for (int w : fullAdj[u]) if (alive[w]) {
                if (--deg[w] == 1) q.push(w);
            }
            for (int w : fullAdj[v]) if (alive[w]) {
                if (--deg[w] == 1) q.push(w);
            }
        }
        // for isolated case we already removed v, update neighbours
        if (deg[v] == 0) {
            for (int w : fullAdj[v]) if (alive[w]) {
                if (--deg[w] == 1) q.push(w);
            }
        }
    }
}

/* Build adjacency of the reduced graph (only alive vertices) */
static vector<vector<int>> build_reduced_adj(const vector<vector<int>>& fullAdj,
                                            const vector<char>& alive) {
    int n = fullAdj.size();
    vector<vector<int>> adj(n);
    for (int u = 0; u < n; ++u) if (alive[u]) {
        for (int v : fullAdj[u]) if (alive[v]) adj[u].push_back(v);
    }
    return adj;
}

/* Exact maximum independent set via branch‑and‑bound (bitmask, up to 60 vertices) */
static void exact_mis_bitmask(const vector<vector<int>>& adj,
                              const vector<int>& verts,
                              vector<int>& best) {
    int r = verts.size();
    if (r == 0) return;
    if (r > 60) return; // give up, caller will fallback
    // map original vertex -> index
    unordered_map<int,int> idx;
    for (int i = 0; i < r; ++i) idx[verts[i]] = i;
    vector<uint64_t> mask(r, 0);
    for (int i = 0; i < r; ++i) {
        int v = verts[i];
        uint64_t m = 0;
        for (int nb : adj[v]) {
            auto it = idx.find(nb);
            if (it != idx.end()) m |= (1ULL << it->second);
        }
        mask[i] = m;
    }
    uint64_t all = (r == 64 ? ~0ULL : (1ULL << r) - 1);
    vector<int> cur;
    int bestSize = 0;
    function<void(uint64_t,uint64_t)> dfs = [&](uint64_t cand, uint64_t banned) {
        if (cand == 0) {
            if ((int)cur.size() > bestSize) {
                bestSize = cur.size();
                best.assign(cur.begin(), cur.end());
            }
            return;
        }
        // bound
        int possible = __builtin_popcountll(cand) + cur.size();
        if (possible <= bestSize) return;
        // choose a vertex with maximum degree in candidate set (simple heuristic)
        int v = __builtin_ctzll(cand);
        // branch: include v
        cur.push_back(verts[v]);
        dfs(cand & ~mask[v] & ~(1ULL << v), banned);
        cur.pop_back();
        // branch: exclude v
        dfs(cand & ~(1ULL << v), banned);
    };
    dfs(all, 0);
}

/* Build reduced vertex list (alive only) */
static vector<int> alive_vertices(const vector<char>& alive) {
    vector<int> list;
    for (int i = 0; i < (int)alive.size(); ++i) if (alive[i]) list.push_back(i);
    return list;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto fullAdj = adjacency_undirected(g);
    int n = g.n;

    /* ---------- Bipartite exact solution ---------- */
    vector<int> color(n, -1);
    bool bipartite = true;
    queue<int> qq;
    for (int i = 0; i < n && bipartite; ++i) if (color[i] == -1) {
        color[i] = 0;
        qq.push(i);
        while (!qq.empty() && bipartite) {
            int u = qq.front(); qq.pop();
            for (int v : fullAdj[u]) {
                if (color[v] == -1) {
                    color[v] = color[u] ^ 1;
                    qq.push(v);
                } else if (color[v] == color[u]) {
                    bipartite = false;
                    break;
                }
            }
        }
    }

    vector<int> bestIndep;

    if (bipartite) {
        // König's theorem: MIS = complement of minimum vertex cover
        vector<int> leftId(n, -1), rightId(n, -1);
        int nL = 0, nR = 0;
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) leftId[i] = nL++;
            else rightId[i] = nR++;
        }
        HopcroftKarp hk(nL, nR);
        for (auto &e : g.edges) {
            int u = e.u, v = e.v;
            if (color[u] == 0) hk.addEdge(leftId[u], rightId[v]);
            else hk.addEdge(leftId[v], rightId[u]);
        }
        hk.maxMatching();

        // find vertices reachable from free left vertices in the alternating graph
        vector<char> visL(nL, 0), visR(nR, 0);
        queue<int> q;
        for (int u = 0; u < nL; ++u)
            if (hk.pairU[u] == -1) { q.push(u); visL[u] = 1; }
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v : hk.adj[u]) {
                if (hk.pairU[u] != v && !visR[v]) {
                    visR[v] = 1;
                    int pu = hk.pairV[v];
                    if (pu != -1 && !visL[pu]) {
                        visL[pu] = 1;
                        q.push(pu);
                    }
                }
            }
        }
        // Minimum vertex cover = (Left \ Z) ∪ (Right ∩ Z)
        vector<char> inCover(n, 0);
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) {
                if (!visL[leftId[i]]) inCover[i] = 1;
            } else {
                if (visR[rightId[i]]) inCover[i] = 1;
            }
        }
        for (int i = 0; i < n; ++i) if (!inCover[i]) bestIndep.push_back(i);
    } else {
        // ---------- Kernelization ----------
        vector<char> forcedIn(n, 0), alive(n, 1);
        kernelize(fullAdj, forcedIn, alive);
        auto reducedAdj = build_reduced_adj(fullAdj, alive);
        vector<int> aliveList = alive_vertices(alive);

        // ---------- Try exact on small reduced graph ----------
        if ((int)aliveList.size() <= 60) {
            vector<int> exactRes;
            exact_mis_bitmask(reducedAdj, aliveList, exactRes);
            bestIndep = exactRes;
        } else {
            // ---------- Heuristic searches ----------
            vector<int> cand = greedy_independent_set(reducedAdj, aliveList);
            improve_independent_set(reducedAdj, cand);
            bestIndep = cand;

            // degree ascending
            vector<int> degAsc = aliveList;
            sort(degAsc.begin(), degAsc.end(),
                 [&](int a, int b){ return reducedAdj[a].size() < reducedAdj[b].size(); });
            cand = greedy_independent_set(reducedAdj, degAsc);
            improve_independent_set(reducedAdj, cand);
            if (cand.size() > bestIndep.size()) bestIndep.swap(cand);

            // degree descending
            vector<int> degDesc = degAsc;
            reverse(degDesc.begin(), degDesc.end());
            cand = greedy_independent_set(reducedAdj, degDesc);
            improve_independent_set(reducedAdj, cand);
            if (cand.size() > bestIndep.size()) bestIndep.swap(cand);

            // pseudo‑random order
            vector<int> pseudo = pseudo_random_order(aliveList);
            cand = greedy_independent_set(reducedAdj, pseudo);
            improve_independent_set(reducedAdj, cand);
            if (cand.size() > bestIndep.size()) bestIndep.swap(cand);
        }

        // ---------- Add forced vertices ----------
        for (int i = 0; i < n; ++i) if (forcedIn[i]) bestIndep.push_back(i);
    }

    sort(bestIndep.begin(), bestIndep.end());
    cout << "[";
    for (size_t i = 0; i < bestIndep.size(); ++i) {
        if (i) cout << ", ";
        cout << bestIndep[i];
    }
    cout << "]\n";
    return 0;
}
