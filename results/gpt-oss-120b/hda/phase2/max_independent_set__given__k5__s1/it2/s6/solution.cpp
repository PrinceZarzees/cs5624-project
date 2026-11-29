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

static vector<vector<int>> adjacency_undirected(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

/* Hopcroft–Karp for bipartite matching */
struct HopcroftKarp {
    int nL, nR;
    vector<vector<int>> adj;
    vector<int> dist, pairU, pairV;
    HopcroftKarp(int L, int R) : nL(L), nR(R), adj(L), dist(L), pairU(L, -1), pairV(R, -1) {}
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
        while (bfs())
            for (int u = 0; u < nL; ++u)
                if (pairU[u] == -1 && dfs(u))
                    ++matching;
        return matching;
    }
};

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

/* Limited local improvement: up to maxIter passes */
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
                // swap single neighbor for v (size unchanged) – may unlock later additions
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

/* Pseudo‑random deterministic order based on multiplicative hash */
static vector<int> pseudo_random_order(int n) {
    const uint64_t C = 11400714819323198485ULL; // golden ratio constant
    vector<pair<uint64_t,int>> vec;
    vec.reserve(n);
    for (int i = 0; i < n; ++i) {
        uint64_t key = (uint64_t)i * C;
        vec.emplace_back(key, i);
    }
    sort(vec.begin(), vec.end(),
         [](const auto& a, const auto& b){ return a.first < b.first; });
    vector<int> order;
    order.reserve(n);
    for (auto &p : vec) order.push_back(p.second);
    return order;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency_undirected(g);
    int n = g.n;

    // ---------- Check bipartiteness ----------
    vector<int> color(n, -1);
    bool bipartite = true;
    queue<int> q;
    for (int i = 0; i < n && bipartite; ++i) if (color[i] == -1) {
        color[i] = 0;
        q.push(i);
        while (!q.empty() && bipartite) {
            int u = q.front(); q.pop();
            for (int v : adj[u]) {
                if (color[v] == -1) {
                    color[v] = color[u] ^ 1;
                    q.push(v);
                } else if (color[v] == color[u]) {
                    bipartite = false;
                    break;
                }
            }
        }
    }

    vector<int> bestIndep;

    if (bipartite) {
        // Exact maximum independent set via König's theorem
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

        // Minimum vertex cover via alternating BFS
        vector<char> visL(nL, 0), visR(nR, 0);
        queue<int> qq;
        for (int u = 0; u < nL; ++u)
            if (hk.pairU[u] == -1) { qq.push(u); visL[u] = 1; }

        while (!qq.empty()) {
            int u = qq.front(); qq.pop();
            for (int v : hk.adj[u]) {
                if (!visR[v] && hk.pairU[u] != v) {
                    visR[v] = 1;
                    int pu = hk.pairV[v];
                    if (pu != -1 && !visL[pu]) {
                        visL[pu] = 1;
                        qq.push(pu);
                    }
                }
            }
        }

        vector<char> inCover(n, 0);
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) {
                if (!visL[leftId[i]]) inCover[i] = 1;
            } else {
                if (visR[rightId[i]]) inCover[i] = 1;
            }
        }
        for (int i = 0; i < n; ++i)
            if (!inCover[i]) bestIndep.push_back(i);
    } else {
        // ---------- Deterministic heuristics ----------
        vector<int> natural(n);
        iota(natural.begin(), natural.end(), 0);
        bestIndep = greedy_independent_set(adj, natural);
        improve_independent_set(adj, bestIndep);

        // degree ascending
        vector<int> degAsc = natural;
        sort(degAsc.begin(), degAsc.end(),
             [&](int a, int b){ return adj[a].size() < adj[b].size(); });
        auto cand = greedy_independent_set(adj, degAsc);
        improve_independent_set(adj, cand);
        if (cand.size() > bestIndep.size()) bestIndep.swap(cand);

        // degree descending
        vector<int> degDesc = degAsc;
        reverse(degDesc.begin(), degDesc.end());
        cand = greedy_independent_set(adj, degDesc);
        improve_independent_set(adj, cand);
        if (cand.size() > bestIndep.size()) bestIndep.swap(cand);

        // pseudo‑random order
        vector<int> pseudo = pseudo_random_order(n);
        cand = greedy_independent_set(adj, pseudo);
        improve_independent_set(adj, cand);
        if (cand.size() > bestIndep.size()) bestIndep.swap(cand);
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
