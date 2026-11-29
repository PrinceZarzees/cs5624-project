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

/* ---------- adjacency (undirected) ---------- */
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

/* ---------- Exact MIS for n <= 60 (branch & bound) ---------- */
static void exact_mis_small(const vector<vector<int>>& adj, vector<int>& best) {
    int n = (int)adj.size();
    vector<uint64_t> mask(n, 0);
    for (int i = 0; i < n; ++i) {
        uint64_t m = 0;
        for (int nb : adj[i]) m |= (1ULL << nb);
        mask[i] = m;
    }
    uint64_t all = (n == 64) ? ~0ULL : ((1ULL << n) - 1);
    uint64_t bestMask = 0;
    int bestSize = 0;

    function<void(uint64_t,uint64_t)> dfs = [&](uint64_t cur, uint64_t cand) {
        if (cand == 0) {
            int sz = __builtin_popcountll(cur);
            if (sz > bestSize) {
                bestSize = sz;
                bestMask = cur;
            }
            return;
        }
        int curSize = __builtin_popcountll(cur);
        int candSize = __builtin_popcountll(cand);
        if (curSize + candSize <= bestSize) return;

        int v = __builtin_ctzll(cand);
        dfs(cur | (1ULL << v), cand & ~mask[v] & ~(1ULL << v));
        dfs(cur, cand & ~(1ULL << v));
    };
    dfs(0ULL, all);
    best.clear();
    for (int i = 0; i < n; ++i)
        if (bestMask & (1ULL << i)) best.push_back(i);
}

/* ---------- Forest (tree) DP ---------- */
static bool is_forest(const vector<vector<int>>& adj) {
    int n = adj.size();
    vector<char> vis(n, 0);
    for (int s = 0; s < n; ++s) if (!vis[s]) {
        int verts = 0, edges = 0;
        stack<pair<int,int>> st;
        st.emplace(s, -1);
        vis[s] = 1;
        while (!st.empty()) {
            auto [v, p] = st.top(); st.pop();
            ++verts;
            edges += (int)adj[v].size();
            for (int nb : adj[v]) if (nb != p) {
                if (!vis[nb]) {
                    vis[nb] = 1;
                    st.emplace(nb, v);
                }
            }
        }
        edges /= 2;
        if (edges != verts - 1) return false;
    }
    return true;
}

static void solve_forest(const vector<vector<int>>& adj, vector<int>& ans) {
    int n = adj.size();
    vector<int> parent(n, -1), order;
    vector<int> dp0(n, 0), dp1(n, 0);
    vector<char> vis(n, 0);
    for (int s = 0; s < n; ++s) if (!vis[s]) {
        // build order
        stack<int> st;
        st.push(s);
        parent[s] = -1;
        while (!st.empty()) {
            int v = st.top(); st.pop();
            if (vis[v]) continue;
            vis[v] = 1;
            order.push_back(v);
            for (int nb : adj[v]) if (nb != parent[v]) {
                if (!vis[nb]) {
                    parent[nb] = v;
                    st.push(nb);
                }
            }
        }
    }
    // DP bottom‑up
    for (int i = (int)order.size() - 1; i >= 0; --i) {
        int v = order[i];
        dp1[v] = 1;
        dp0[v] = 0;
        for (int nb : adj[v]) if (nb != parent[v]) {
            dp1[v] += dp0[nb];
            dp0[v] += max(dp0[nb], dp1[nb]);
        }
    }
    // reconstruction iterative
    vector<char> inAns(n, 0);
    // process components again
    fill(vis.begin(), vis.end(), 0);
    for (int s = 0; s < n; ++s) if (!vis[s]) {
        struct Node { int v, p; bool parentInc; };
        stack<Node> st;
        st.push({s, -1, false});
        while (!st.empty()) {
            Node cur = st.top(); st.pop();
            int v = cur.v, p = cur.p;
            bool parInc = cur.parentInc;
            vis[v] = 1;
            if (parInc) {
                for (int nb : adj[v]) if (nb != p) st.push({nb, v, false});
            } else {
                bool take = dp1[v] > dp0[v];
                if (take) inAns[v] = 1;
                for (int nb : adj[v]) if (nb != p) st.push({nb, v, take});
            }
        }
    }
    ans.clear();
    for (int i = 0; i < n; ++i) if (inAns[i]) ans.push_back(i);
}

/* ---------- Bipartite maximum independent set via matching ---------- */
static bool bfs_color(const vector<vector<int>>& adj, vector<int>& color) {
    int n = adj.size();
    color.assign(n, -1);
    queue<int> q;
    for (int s = 0; s < n; ++s) if (color[s] == -1) {
        color[s] = 0;
        q.push(s);
        while (!q.empty()) {
            int v = q.front(); q.pop();
            for (int nb : adj[v]) {
                if (color[nb] == -1) {
                    color[nb] = color[v] ^ 1;
                    q.push(nb);
                } else if (color[nb] == color[v]) {
                    return false; // not bipartite
                }
            }
        }
    }
    return true;
}

static void hopcroft_karp(const vector<vector<int>>& gL, vector<int>& matchL, vector<int>& matchR) {
    int L = gL.size();
    int R = matchR.size();
    const int INF = 1e9;
    vector<int> dist(L);
    auto bfs = [&]() -> bool {
        queue<int> q;
        for (int u = 0; u < L; ++u) {
            if (matchL[u] == -1) {
                dist[u] = 0;
                q.push(u);
            } else dist[u] = INF;
        }
        bool reachable = false;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v : gL[u]) {
                int mu = matchR[v];
                if (mu != -1 && dist[mu] == INF) {
                    dist[mu] = dist[u] + 1;
                    q.push(mu);
                }
                if (mu == -1) reachable = true;
            }
        }
        return reachable;
    };
    function<bool(int)> dfs = [&](int u) -> bool {
        for (int v : gL[u]) {
            int mu = matchR[v];
            if (mu == -1 || (dist[mu] == dist[u] + 1 && dfs(mu))) {
                matchL[u] = v;
                matchR[v] = u;
                return true;
            }
        }
        dist[u] = INF;
        return false;
    };
    while (bfs()) {
        for (int u = 0; u < L; ++u)
            if (matchL[u] == -1) dfs(u);
    }
}

static void solve_bipartite(const vector<vector<int>>& adj,
                            const vector<int>& color,
                            vector<int>& ans) {
    int n = adj.size();
    vector<int> leftId(n, -1), rightId(n, -1);
    int L = 0, R = 0;
    for (int i = 0; i < n; ++i) {
        if (color[i] == 0) leftId[i] = L++;
        else rightId[i] = R++;
    }
    vector<vector<int>> gL(L);
    for (int u = 0; u < n; ++u) if (color[u] == 0) {
        for (int v : adj[u]) {
            // edge u (left) - v (right)
            gL[leftId[u]].push_back(rightId[v]);
        }
    }
    vector<int> matchL(L, -1), matchR(R, -1);
    hopcroft_karp(gL, matchL, matchR);

    // BFS for alternating paths from unmatched left vertices
    vector<char> visL(L, 0), visR(R, 0);
    queue<int> q;
    for (int u = 0; u < L; ++u) if (matchL[u] == -1) {
        visL[u] = 1;
        q.push(u);
    }
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : gL[u]) {
            if (!visR[v] && matchL[u] != v) {
                visR[v] = 1;
                int mu = matchR[v];
                if (mu != -1 && !visL[mu]) {
                    visL[mu] = 1;
                    q.push(mu);
                }
            }
        }
    }
    // Minimum vertex cover = (L \ visL) ∪ (R ∩ visR)
    // Independent set = complement
    ans.clear();
    for (int i = 0; i < n; ++i) {
        if (color[i] == 0) { // left
            if (visL[leftId[i]]) ans.push_back(i);
        } else { // right
            if (!visR[rightId[i]]) ans.push_back(i);
        }
    }
}

/* ---------- Simple heuristic MIS for larger graphs (fallback) ---------- */
static vector<int> heuristic_mis(const vector<vector<int>>& adj) {
    int n = adj.size();
    vector<int> deg(n);
    for (int i = 0; i < n; ++i) deg[i] = adj[i].size();
    vector<int> order(n);
    iota(order.begin(), order.end(), 0);
    sort(order.begin(), order.end(),
         [&](int a, int b) { return deg[a] < deg[b]; });
    vector<char> banned(n, 0);
    vector<int> indep;
    indep.reserve(n);
    for (int v : order) {
        if (!banned[v]) {
            indep.push_back(v);
            banned[v] = 1;
            for (int nb : adj[v]) banned[nb] = 1;
        }
    }
    return indep;
}

/* ---------- Main ---------- */
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.n == 0) { cout << "[]\n"; return 0; }
    auto adj = adjacency(g);
    vector<int> answer;

    if (g.n <= 60) {
        exact_mis_small(adj, answer);
    } else if (is_forest(adj)) {
        solve_forest(adj, answer);
    } else {
        vector<int> color;
        if (bfs_color(adj, color)) {
            solve_bipartite(adj, color, answer);
        } else {
            answer = heuristic_mis(adj);
        }
    }

    sort(answer.begin(), answer.end());
    cout << "[";
    for (size_t i = 0; i < answer.size(); ++i) {
        if (i) cout << ", ";
        cout << answer[i];
    }
    cout << "]\n";
    return 0;
}
