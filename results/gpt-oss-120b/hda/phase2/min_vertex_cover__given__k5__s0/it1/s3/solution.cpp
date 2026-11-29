// ---------------------------------------------------------------------------
// Minimum Vertex Cover for (assumed) bipartite undirected graphs.
// If the graph is not bipartite, falls back to a 2‑approximation greedy.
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

/*** Hopcroft‑Karp for bipartite matching ***/
struct HopcroftKarp {
    int n;                              // total vertices (0..n-1)
    const vector<int> &color;           // 0 = left, 1 = right, -1 = unused
    const vector<vector<int>> &adjL;    // adjacency from left to right
    vector<int> matchL, matchR, dist;
    HopcroftKarp(int N, const vector<int> &col,
                 const vector<vector<int>> &adj)
        : n(N), color(col), adjL(adj),
          matchL(N, -1), matchR(N, -1), dist(N) {}

    bool bfs() {
        queue<int> q;
        const int INF = 1e9;
        for (int u = 0; u < n; ++u) if (color[u]==0) {
            if (matchL[u]==-1) { dist[u]=0; q.push(u); }
            else dist[u]=INF;
        }
        bool found = false;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v: adjL[u]) {
                int mu = matchR[v];
                if (mu != -1 && dist[mu]==INF) {
                    dist[mu]=dist[u]+1;
                    q.push(mu);
                }
                if (mu==-1) found = true;
            }
        }
        return found;
    }

    bool dfs(int u) {
        for (int v: adjL[u]) {
            int mu = matchR[v];
            if (mu==-1 || (dist[mu]==dist[u]+1 && dfs(mu))) {
                matchL[u]=v;
                matchR[v]=u;
                return true;
            }
        }
        dist[u]=1e9;
        return false;
    }

    void max_match() {
        while (bfs()) {
            for (int u = 0; u < n; ++u)
                if (color[u]==0 && matchL[u]==-1) dfs(u);
        }
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    int n = g.n;
    vector<vector<int>> adj(n);
    for (auto &e: g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    // 1) try to bipartition
    vector<int> color(n, -1);               // -1 unvisited, 0 left, 1 right
    bool bipartite = true;
    for (int i = 0; i < n; ++i) if (color[i]==-1) {
        queue<int> q; q.push(i); color[i]=0;
        while (!q.empty() && bipartite) {
            int u = q.front(); q.pop();
            for (int v: adj[u]) {
                if (color[v]==-1) {
                    color[v]=color[u]^1;
                    q.push(v);
                } else if (color[v]==color[u]) {
                    bipartite = false;
                    break;
                }
            }
        }
        if (!bipartite) break;
    }

    vector<char> inCover(n, 0);
    if (bipartite) {
        // Build adjacency from left side only
        vector<vector<int>> adjL(n);
        for (auto &e: g.edges) {
            int u=e.u, v=e.v;
            if (color[u]==0 && color[v]==1) adjL[u].push_back(v);
            else if (color[u]==1 && color[v]==0) adjL[v].push_back(u);
            // edges inside same side are ignored for matching (graph is bipartite, shouldn't happen)
        }
        HopcroftKarp hk(n, color, adjL);
        hk.max_match();

        // BFS on alternating graph to find Z
        vector<char> visL(n,0), visR(n,0);
        queue<int> q;
        for (int u=0; u<n; ++u) if (color[u]==0 && hk.matchL[u]==-1) {
            visL[u]=1; q.push(u);
        }
        while (!q.empty()) {
            int u = q.front(); q.pop();
            // u is left, traverse non‑matched edges to right
            for (int v: adjL[u]) if (!visR[v] && hk.matchL[u]!=v) {
                visR[v]=1;
                int mu = hk.matchR[v];
                if (mu!=-1 && !visL[mu]) {
                    visL[mu]=1;
                    q.push(mu);
                }
            }
        }
        // Minimum vertex cover = (left \ Z) ∪ (right ∩ Z)
        for (int u=0; u<n; ++u) {
            if (color[u]==0 && !visL[u]) inCover[u]=1;
            if (color[u]==1 &&  visR[u]) inCover[u]=1;
        }
    } else {
        // fallback 2‑approximation (greedy)
        for (auto &e: g.edges) {
            if (!inCover[e.u] && !inCover[e.v]) {
                inCover[e.u]=inCover[e.v]=1;
            }
        }
    }

    vector<int> ans;
    for (int i=0;i<n;++i) if (inCover[i]) ans.push_back(i);
    sort(ans.begin(), ans.end());
    cout << "[";
    for (size_t i=0;i<ans.size();++i){
        if (i) cout << ", ";
        cout << ans[i];
    }
    cout << "]\n";
    return 0;
}
