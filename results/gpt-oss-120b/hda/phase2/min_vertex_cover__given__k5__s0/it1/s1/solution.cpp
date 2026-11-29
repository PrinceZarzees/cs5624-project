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

// adjacency for undirected (even if input says directed we treat as given)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    return adj;
}

/*** Hopcroft–Karp for bipartite graphs ***/
struct HopcroftKarp {
    int nL, nR;
    vector<vector<int>> adj; // from left idx to right idx
    vector<int> dist, pairL, pairR;
    HopcroftKarp(int L, int R) : nL(L), nR(R), adj(L) {
        pairL.assign(L, -1);
        pairR.assign(R, -1);
        dist.resize(L);
    }
    void addEdge(int l, int r) { adj[l].push_back(r); }
    bool bfs() {
        queue<int> q;
        for (int i = 0; i < nL; ++i) {
            if (pairL[i] == -1) { dist[i] = 0; q.push(i); }
            else dist[i] = -1;
        }
        bool found = false;
        while (!q.empty()) {
            int l = q.front(); q.pop();
            for (int r : adj[l]) {
                int l2 = pairR[r];
                if (l2 != -1 && dist[l2] == -1) {
                    dist[l2] = dist[l] + 1;
                    q.push(l2);
                }
                if (l2 == -1) found = true;
            }
        }
        return found;
    }
    bool dfs(int l) {
        for (int r : adj[l]) {
            int l2 = pairR[r];
            if (l2 == -1 || (dist[l2] == dist[l] + 1 && dfs(l2))) {
                pairL[l] = r;
                pairR[r] = l;
                return true;
            }
        }
        dist[l] = -1;
        return false;
    }
    int maxMatching() {
        int matching = 0;
        while (bfs()) {
            for (int i = 0; i < nL; ++i)
                if (pairL[i] == -1 && dfs(i))
                    ++matching;
        }
        return matching;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    int n = g.n;
    vector<int> color(n, -1);
    bool bipartite = true;
    // BFS coloring
    for (int s = 0; s < n; ++s) if (color[s] == -1) {
        queue<int> q;
        color[s] = 0;
        q.push(s);
        while (!q.empty()) {
            int v = q.front(); q.pop();
            for (int to : adj[v]) {
                if (color[to] == -1) {
                    color[to] = color[v] ^ 1;
                    q.push(to);
                } else if (color[to] == color[v]) {
                    bipartite = false;
                }
            }
        }
    }
    vector<int> answer;
    if (!bipartite) {
        // fallback: output all vertices (guaranteed vertex cover)
        answer.resize(n);
        iota(answer.begin(), answer.end(), 0);
    } else {
        // map colors to left/right indices
        vector<int> leftId(n, -1), rightId(n, -1);
        int L = 0, R = 0;
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) leftId[i] = L++;
            else rightId[i] = R++;
        }
        HopcroftKarp hk(L, R);
        for (int u = 0; u < n; ++u) {
            for (int v : adj[u]) {
                if (color[u] == 0 && color[v] == 1) hk.addEdge(leftId[u], rightId[v]);
                // edges are undirected; the opposite direction will be added when iterating v->u
            }
        }
        hk.maxMatching();
        // BFS from free left vertices along alternating paths
        vector<char> visL(L, 0), visR(R, 0);
        queue<int> q;
        for (int i = 0; i < L; ++i) if (hk.pairL[i] == -1) {
            q.push(i);
            visL[i] = 1;
        }
        while (!q.empty()) {
            int l = q.front(); q.pop();
            for (int r : hk.adj[l]) {
                if (!visR[r] && hk.pairL[l] != r) { // edge not in matching
                    visR[r] = 1;
                    int l2 = hk.pairR[r];
                    if (l2 != -1 && !visL[l2]) {
                        visL[l2] = 1;
                        q.push(l2);
                    }
                }
            }
        }
        // Minimum vertex cover = (L not visited) U (R visited)
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) {
                if (!visL[leftId[i]]) answer.push_back(i);
            } else {
                if (visR[rightId[i]]) answer.push_back(i);
            }
        }
        sort(answer.begin(), answer.end());
    }
    // output format: [a, b, c]
    cout << "[";
    for (size_t i = 0; i < answer.size(); ++i) {
        if (i) cout << ", ";
        cout << answer[i];
    }
    cout << "]\n";
    return 0;
}
