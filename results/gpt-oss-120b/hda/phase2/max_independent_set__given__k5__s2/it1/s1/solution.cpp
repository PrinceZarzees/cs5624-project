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

// adjacency for undirected processing
static vector<vector<int>> adjacency_undirected(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

/*** Hopcroft‑Karp for bipartite matching ***/
struct HopcroftKarp {
    int nL, nR;
    vector<vector<int>> adj;          // left -> list of right indices
    vector<int> pairL, pairR, dist;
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

    // build undirected adjacency (ignore directed flag, problem states undirected)
    auto adj = adjacency_undirected(g);
    int n = g.n;

    // attempt bipartite coloring
    vector<int> color(n, -1);
    bool bipartite = true;
    for (int i = 0; i < n; ++i) if (color[i] == -1) {
        queue<int> q;
        color[i] = 0;
        q.push(i);
        while (!q.empty() && bipartite) {
            int v = q.front(); q.pop();
            for (int nb : adj[v]) {
                if (color[nb] == -1) {
                    color[nb] = color[v] ^ 1;
                    q.push(nb);
                } else if (color[nb] == color[v]) {
                    bipartite = false;
                    break;
                }
            }
        }
        if (!bipartite) break;
    }

    vector<int> indep_set;

    if (bipartite) {
        // map nodes to left/right indices
        vector<int> leftId(n, -1), rightId(n, -1);
        int L = 0, R = 0;
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) leftId[i] = L++;
            else rightId[i] = R++;
        }
        HopcroftKarp hk(L, R);
        for (int u = 0; u < n; ++u) {
            for (int v : adj[u]) if (color[u] == 0) {
                hk.addEdge(leftId[u], rightId[v]);
            }
        }
        hk.maxMatching();

        // BFS for alternating paths from free left vertices
        vector<char> visL(L, 0), visR(R, 0);
        queue<pair<int,bool>> q; // node index, isLeft
        for (int i = 0; i < L; ++i) if (hk.pairL[i] == -1) {
            q.emplace(i, true);
            visL[i] = 1;
        }
        while (!q.empty()) {
            auto [idx, isL] = q.front(); q.pop();
            if (isL) {
                // traverse non‑matched edges to right
                for (int r : hk.adj[idx]) {
                    if (hk.pairL[idx] != r && !visR[r]) {
                        visR[r] = 1;
                        q.emplace(r, false);
                    }
                }
            } else {
                // traverse matched edge back to left
                int l = hk.pairR[idx];
                if (l != -1 && !visL[l]) {
                    visL[l] = 1;
                    q.emplace(l, true);
                }
            }
        }
        // Independent set = (Left ∩ Z) ∪ (Right \ Z)
        for (int i = 0; i < n; ++i) {
            if (color[i] == 0) {
                if (visL[leftId[i]]) indep_set.push_back(i);
            } else {
                if (!visR[rightId[i]]) indep_set.push_back(i);
            }
        }
    } else {
        // fallback greedy maximal independent set
        vector<char> taken(n, 0);
        for (int v = 0; v < n; ++v) {
            bool ok = true;
            for (int nb : adj[v]) if (taken[nb]) { ok = false; break; }
            if (ok) taken[v] = 1;
        }
        for (int i = 0; i < n; ++i) if (taken[i]) indep_set.push_back(i);
    }

    sort(indep_set.begin(), indep_set.end());
    cout << '[';
    for (size_t i = 0; i < indep_set.size(); ++i) {
        if (i) cout << ", ";
        cout << indep_set[i];
    }
    cout << "]\n";
    return 0;
}
