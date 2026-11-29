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
    vector<Edge> edges;          // edge list exactly as read
    int query_k = 0;             // number of query arguments (k on the last line)
    vector<long long> query;     // query arguments q1..qk (may be empty)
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

// Build adjacency list for undirected graph
static vector<vector<int>> adjacency_undirected(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

// Hopcroft–Karp for bipartite matching
struct HopcroftKarp {
    int nL, nR;
    vector<vector<int>> adj; // from left to right indices (0..nL-1) -> (0..nR-1)
    vector<int> dist, pairU, pairV;

    HopcroftKarp(int nL_, int nR_) : nL(nL_), nR(nR_) {
        adj.assign(nL, {});
        pairU.assign(nL, -1);
        pairV.assign(nR, -1);
        dist.resize(nL);
    }
    void addEdge(int u, int v) { adj[u].push_back(v); }

    bool bfs() {
        queue<int> q;
        for (int u = 0; u < nL; ++u) {
            if (pairU[u] == -1) {
                dist[u] = 0;
                q.push(u);
            } else dist[u] = -1;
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

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build undirected adjacency
    auto adj = adjacency_undirected(g);
    int n = g.n;

    // Try to 2-color the graph; if fails, fall back to greedy maximal independent set
    vector<int> color(n, -1);
    bool bipartite = true;
    queue<int> q;
    for (int i = 0; i < n && bipartite; ++i) {
        if (color[i] != -1) continue;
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

    vector<int> indep;
    if (bipartite) {
        // Map original vertices to left/right indices
        vector<int> leftId(n, -1), rightId(n, -1);
        int nL = 0, nR = 0;
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) leftId[i] = nL++;
            else rightId[i] = nR++;
        }
        HopcroftKarp hk(nL, nR);
        for (const auto &e : g.edges) {
            int u = e.u, v = e.v;
            if (color[u] == 0) hk.addEdge(leftId[u], rightId[v]);
            else hk.addEdge(leftId[v], rightId[u]); // ensure from left to right
        }
        hk.maxMatching();

        // Find minimum vertex cover using König's theorem
        // BFS from unmatched left vertices via alternating paths
        vector<char> visL(nL, 0), visR(nR, 0);
        queue<int> qq;
        for (int u = 0; u < nL; ++u) {
            if (hk.pairU[u] == -1) {
                qq.push(u);
                visL[u] = 1;
            }
        }
        while (!qq.empty()) {
            int u = qq.front(); qq.pop();
            for (int v : hk.adj[u]) {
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
        // Minimum vertex cover = (Left \ Z) ∪ (Right ∩ Z)
        vector<char> inCover(n, 0);
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) {
                int id = leftId[i];
                if (!visL[id]) inCover[i] = 1;
            } else {
                int id = rightId[i];
                if (visR[id]) inCover[i] = 1;
            }
        }
        // Independent set = complement
        for (int i = 0; i < n; ++i)
            if (!inCover[i]) indep.push_back(i);
    } else {
        // Simple greedy maximal independent set (fallback)
        vector<char> taken(n, 0), blocked(n, 0);
        for (int v = 0; v < n; ++v) {
            if (!blocked[v]) {
                indep.push_back(v);
                taken[v] = 1;
                for (int nb : adj[v]) blocked[nb] = 1;
            }
        }
    }

    sort(indep.begin(), indep.end());
    cout << "[";
    for (size_t i = 0; i < indep.size(); ++i) {
        if (i) cout << ", ";
        cout << indep[i];
    }
    cout << "]\n";
    return 0;
}
