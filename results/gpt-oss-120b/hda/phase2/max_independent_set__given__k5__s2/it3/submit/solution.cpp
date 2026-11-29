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

/* Build undirected adjacency list */
static vector<vector<int>> build_adj(const Graph& g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

/* Greedy maximal independent set (fallback for non‑bipartite parts) */
static vector<int> greedy_independent(const vector<vector<int>>& adj,
                                      const vector<int>& vertices) {
    vector<char> forbidden(adj.size(), 0), taken(adj.size(), 0);
    for (int v : vertices) {
        if (!forbidden[v]) {
            taken[v] = 1;
            for (int nb : adj[v]) forbidden[nb] = 1;
        }
    }
    vector<int> res;
    for (int v : vertices) if (taken[v]) res.push_back(v);
    return res;
}

/* Hopcroft‑Karp for a bipartite component */
struct HopcroftKarp {
    int nL, nR;
    vector<vector<int>> g;
    vector<int> dist, pairU, pairV;
    HopcroftKarp(int nL_, int nR_) : nL(nL_), nR(nR_) {
        g.assign(nL, {});
        pairU.assign(nL, -1);
        pairV.assign(nR, -1);
        dist.resize(nL);
    }
    void addEdge(int u, int v) { g[u].push_back(v); }
    bool bfs() {
        queue<int> q;
        for (int u = 0; u < nL; ++u) {
            if (pairU[u] == -1) dist[u] = 0, q.push(u);
            else dist[u] = -1;
        }
        bool found = false;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v : g[u]) {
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
        for (int v : g[u]) {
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

/* Compute maximum independent set for one component */
static vector<int> max_indep_component(const vector<vector<int>>& adj,
                                       const vector<int>& comp) {
    // color the component to test bipartiteness
    unordered_map<int,int> col;
    queue<int> q;
    for (int start : comp) {
        if (col.count(start)) continue;
        col[start] = 0;
        q.push(start);
        while (!q.empty()) {
            int v = q.front(); q.pop();
            for (int nb : adj[v]) {
                if (!col.count(nb)) {
                    col[nb] = col[v] ^ 1;
                    q.push(nb);
                } else if (col[nb] == col[v]) {
                    // not bipartite -> fallback greedy (still maximal)
                    return greedy_independent(adj, comp);
                }
            }
        }
    }

    // Build bipartite partitions
    vector<int> left, right;
    unordered_map<int,int> idxL, idxR;
    for (int v : comp) {
        if (col[v] == 0) {
            idxL[v] = left.size();
            left.push_back(v);
        } else {
            idxR[v] = right.size();
            right.push_back(v);
        }
    }
    HopcroftKarp hk(left.size(), right.size());
    for (int v : comp) {
        for (int nb : adj[v]) if (col[v]==0) {
            hk.addEdge(idxL[v], idxR[nb]);
        }
    }
    hk.maxMatching();

    // BFS from free left vertices over alternating edges
    vector<char> visL(left.size(), 0), visR(right.size(), 0);
    queue<int> qq;
    for (int u = 0; u < (int)left.size(); ++u)
        if (hk.pairU[u] == -1) {
            visL[u] = 1;
            qq.push(u);
        }
    while (!qq.empty()) {
        int u = qq.front(); qq.pop(); // left side
        for (int v : hk.g[u]) {
            if (!visR[v] && hk.pairU[u] != v) { // edge not in matching
                visR[v] = 1;
                int pu = hk.pairV[v];
                if (pu != -1 && !visL[pu]) {
                    visL[pu] = 1;
                    qq.push(pu);
                }
            }
        }
    }

    // Minimum vertex cover = (L not visited) U (R visited)
    unordered_set<int> cover;
    for (int i = 0; i < (int)left.size(); ++i)
        if (!visL[i]) cover.insert(left[i]);
    for (int i = 0; i < (int)right.size(); ++i)
        if (visR[i]) cover.insert(right[i]);

    // Independent set = component \ cover
    vector<int> indep;
    indep.reserve(comp.size() - cover.size());
    for (int v : comp) if (!cover.count(v)) indep.push_back(v);
    return indep;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = build_adj(g);
    int n = g.n;
    vector<char> seen(n, 0);
    vector<int> answer;

    for (int v = 0; v < n; ++v) if (!seen[v]) {
        // collect component
        vector<int> comp;
        queue<int> q;
        q.push(v);
        seen[v] = 1;
        while (!q.empty()) {
            int cur = q.front(); q.pop();
            comp.push_back(cur);
            for (int nb : adj[cur])
                if (!seen[nb]) {
                    seen[nb] = 1;
                    q.push(nb);
                }
        }
        auto part = max_indep_component(adj, comp);
        answer.insert(answer.end(), part.begin(), part.end());
    }

    sort(answer.begin(), answer.end());
    cout << '[';
    for (size_t i = 0; i < answer.size(); ++i) {
        if (i) cout << ", ";
        cout << answer[i];
    }
    cout << "]\n";
    return 0;
}
