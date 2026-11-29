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
    if (cin >> k) {
        g.query_k = k;
        g.query.resize(k);
        for (auto &q : g.query) cin >> q;
    }
    return g;
}

/* Dinic max flow with iterative DFS (no recursion) */
struct Dinic {
    struct Arc { int to; long long cap; int rev; };
    int N;
    vector<vector<Arc>> G;
    vector<int> level, it;
    Dinic(int n): N(n), G(n), level(n), it(n) {}

    void addEdge(int fr, int to, long long cap) {
        Arc a{to, cap, (int)G[to].size()};
        Arc b{fr, 0,   (int)G[fr].size()};
        G[fr].push_back(a);
        G[to].push_back(b);
    }

    bool bfs(int s, int t) {
        fill(level.begin(), level.end(), -1);
        queue<int> q;
        level[s] = 0;
        q.push(s);
        while (!q.empty()) {
            int v = q.front(); q.pop();
            for (const auto &e : G[v]) {
                if (e.cap > 0 && level[e.to] == -1) {
                    level[e.to] = level[v] + 1;
                    q.push(e.to);
                }
            }
        }
        return level[t] != -1;
    }

    // iterative DFS that finds one augmenting path in the current level graph
    long long dfs_iter(int s, int t) {
        vector<int> pathV;          // vertices on current path (excluding t)
        vector<int> pathE;          // edge indices from pathV[i] to next vertex
        int v = s;
        while (true) {
            if (v == t) {                        // sink reached
                long long bottleneck = LLONG_MAX;
                for (size_t i = 0; i < pathV.size(); ++i) {
                    Arc &e = G[pathV[i]][pathE[i]];
                    bottleneck = min(bottleneck, e.cap);
                }
                // augment flow
                for (size_t i = 0; i < pathV.size(); ++i) {
                    Arc &e = G[pathV[i]][pathE[i]];
                    e.cap -= bottleneck;
                    G[e.to][e.rev].cap += bottleneck;
                }
                return bottleneck;
            }

            bool advanced = false;
            for (int &i = it[v]; i < (int)G[v].size(); ++i) {
                Arc &e = G[v][i];
                if (e.cap > 0 && level[e.to] == level[v] + 1) {
                    pathV.push_back(v);
                    pathE.push_back(i);
                    v = e.to;
                    advanced = true;
                    ++i; // move iterator for next time we backtrack to this node
                    break;
                }
            }
            if (!advanced) {                     // dead end, backtrack
                if (pathV.empty()) return 0;      // no more paths from s
                int prev = pathV.back(); pathV.pop_back();
                int edgeIdx = pathE.back(); pathE.pop_back();
                // we have already incremented it[prev] when we left the node,
                // so just continue from there
                v = prev;
            }
        }
    }

    long long maxflow(int s, int t) {
        long long flow = 0;
        while (bfs(s, t)) {
            fill(it.begin(), it.end(), 0);
            while (true) {
                long long pushed = dfs_iter(s, t);
                if (pushed == 0) break;
                flow += pushed;
            }
        }
        return flow;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.query_k < 2) {
        cout << 0 << "\n";
        return 0;
    }
    int s = (int)g.query[0];
    int t = (int)g.query[1];
    Dinic mf(g.n);
    for (const auto &e : g.edges) {
        mf.addEdge(e.u, e.v, e.w);
        if (!g.directed) mf.addEdge(e.v, e.u, e.w);
    }
    long long ans = mf.maxflow(s, t);
    cout << ans << "\n";
    return 0;
}
