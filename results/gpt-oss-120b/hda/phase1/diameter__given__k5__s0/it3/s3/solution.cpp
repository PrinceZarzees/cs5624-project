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

// adjacency list (undirected if graph is undirected)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    return adj;
}

// BFS returning distance vector; also records farthest node and its distance.
static pair<vector<int>, pair<int,int>> bfs(const vector<vector<int>>& adj, int src) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    dist[src] = 0;
    q.push(src);
    int far = src, farDist = 0;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) if (dist[v] == -1) {
            dist[v] = dist[u] + 1;
            q.push(v);
            if (dist[v] > farDist) {
                farDist = dist[v];
                far = v;
            }
        }
    }
    return {move(dist), {far, farDist}};
}

// Compute diameter of a connected component using iterative farthest search.
static int component_diameter(const vector<vector<int>>& adj,
                              const vector<int>& comp) {
    // start from any node in the component
    int a = comp[0];
    auto bfs1 = bfs(adj, a);
    int farA = bfs1.second.first;

    auto bfs2 = bfs(adj, farA);
    int b = bfs2.second.first;
    int D = bfs2.second.second;

    // iterative improvement
    while (true) {
        auto bfs3 = bfs(adj, b);
        int c = bfs3.second.first;
        int d = bfs3.second.second;
        if (d > D) {
            D = d;
            a = b;
            b = c;
        } else {
            break;
        }
    }
    return D;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.n == 0) { cout << 0 << "\n"; return 0; }

    auto adj = adjacency(g);
    vector<char> visited(g.n, 0);
    int overall = 0;

    for (int i = 0; i < g.n; ++i) if (!visited[i]) {
        // gather component nodes
        vector<int> comp;
        queue<int> q;
        q.push(i);
        visited[i] = 1;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            comp.push_back(u);
            for (int v : adj[u]) if (!visited[v]) {
                visited[v] = 1;
                q.push(v);
            }
        }
        int diam = component_diameter(adj, comp);
        overall = max(overall, diam);
    }

    cout << overall << "\n";
    return 0;
}
