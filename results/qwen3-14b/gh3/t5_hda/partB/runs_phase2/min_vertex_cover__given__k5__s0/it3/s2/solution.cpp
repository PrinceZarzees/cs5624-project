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

// Optional helper: adjacency lists (for undirected graphs each edge is added
// in both directions). Pair = (neighbor, weight).
static vector<vector<pair<int,long long>>> adjacency(const Graph &g) {
    vector<vector<pair<int,long long>>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back({e.v, e.w});
        if (!g.directed) adj[e.v].push_back({e.u, e.w});
    }
    return adj;
}

// Maximum flow implementation using Edmonds-Karp algorithm
struct EdgeFlow {
    int to, rev; // to is the destination node, rev is the index of the reverse edge
    long long cap; // capacity
};

class MaxFlow {
public:
    vector<vector<EdgeFlow>> graph;
    vector<int> prev_v;
    vector<int> prev_e;
    MaxFlow(int n) : graph(n) {}

    void add_edge(int from, int to, long long cap) {
        graph[from].push_back({to, (int)graph[to].size(), cap});
        graph[to].push_back({from, (int)graph[from].size() - 1, 0});
    }

    long long max_flow(int s, int t) {
        long long flow = 0;
        while (true) {
            prev_v.assign(graph.size(), -1);
            prev_e.assign(graph.size(), -1);
            queue<int> q;
            q.push(s);
            while (!q.empty() && prev_v[t] == -1) {
                int v = q.front();
                q.pop();
                for (int i = 0; i < graph[v].size(); ++i) {
                    EdgeFlow &e = graph[v][i];
                    if (e.cap > 0 && prev_v[e.to] == -1) {
                        prev_v[e.to] = v;
                        prev_e[e.to] = i;
                        q.push(e.to);
                    }
                }
            }
            if (prev_v[t] == -1) break;
            long long f = numeric_limits<long long>::max();
            for (int v = t; v != s; v = prev_v[v]) {
                f = min(f, graph[prev_v[v]][prev_e[v]].cap);
            }
            for (int v = t; v != s; v = prev_v[v]) {
                EdgeFlow &e = graph[prev_v[v]][prev_e[v]];
                e.cap -= f;
                graph[v][e.rev].cap += f;
            }
            flow += f;
        }
        return flow;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);

    // Construct bipartite graph for Konig's theorem
    int n = g.n;
    int source = n;
    int sink = n + 1;
    MaxFlow mf(n + 2);

    // Create bipartition of the graph
    vector<bool> in_left(n, false);
    queue<int> q;
    vector<bool> visited(n, false);
    for (int i = 0; i < n; ++i) {
        if (!visited[i]) {
            q.push(i);
            visited[i] = true;
            in_left[i] = true;
            while (!q.empty()) {
                int u = q.front();
                q.pop();
                for (const auto &e : adj[u]) {
                    int v = e.first;
                    if (!visited[v]) {
                        visited[v] = true;
                        in_left[v] = !in_left[u];
                        q.push(v);
                    }
                }
            }
        }
    }

    // Add edges from source to left partition and from right partition to sink
    for (int i = 0; i < n; ++i) {
        if (in_left[i]) {
            mf.add_edge(source, i, 1);
        } else {
            mf.add_edge(i, sink, 1);
        }
    }

    // Add edges between left and right partitions
    for (const auto &e : g.edges) {
        if (in_left[e.u] && !in_left[e.v]) {
            mf.add_edge(e.u, e.v, 1);
        } else if (!in_left[e.u] && in_left[e.v]) {
            mf.add_edge(e.v, e.u, 1);
        }
    }

    long long max_matching = mf.max_flow(source, sink);
    int min_vertex_cover_size = max_matching;

    // Find the minimum vertex cover using the residual graph
    vector<bool> in_cover(n, false);
    for (int i = 0; i < n; ++i) {
        if (in_left[i] && mf.prev_v[i] == -1) {
            in_cover[i] = true;
        } else if (!in_left[i] && mf.prev_v[i] != -1) {
            in_cover[i] = true;
        }
    }

    // Output the result
    cout << "[";
    for (int i = 0; i < n; ++i) {
        if (in_cover[i]) {
            cout << i;
            if (i != n - 1) cout << ", ";
        }
    }
    cout << "]\n";
    return 0;
}
