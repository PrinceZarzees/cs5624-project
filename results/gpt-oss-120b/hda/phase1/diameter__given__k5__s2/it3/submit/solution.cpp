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

// adjacency list (undirected, unweighted)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    return adj;
}

// BFS returning farthest node and distance vector
static pair<int, vector<int>> bfs_farthest(const vector<vector<int>>& adj, int start) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    dist[start] = 0;
    q.push(start);
    int far = start;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) if (dist[v] == -1) {
            dist[v] = dist[u] + 1;
            q.push(v);
            if (dist[v] > dist[far]) far = v;
        }
    }
    return {far, move(dist)};
}

// exact diameter by exhaustive BFS (used for small components)
static int exact_diameter_small(const vector<vector<int>>& adj, const vector<int>& nodes) {
    int diam = 0;
    vector<int> dist;
    for (int s : nodes) {
        queue<int> q;
        dist.assign(adj.size(), -1);
        dist[s] = 0;
        q.push(s);
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v : adj[u]) if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                q.push(v);
                if (dist[v] > diam) diam = dist[v];
            }
        }
    }
    return diam;
}

// iterative peripheral search for large cyclic components
static int diameter_general(const vector<vector<int>>& adj, const vector<int>& comp) {
    int best = 0;
    unordered_set<int> processed;
    vector<int> frontier = {comp[0]};
    while (!frontier.empty()) {
        vector<int> next;
        for (int s : frontier) {
            if (processed.count(s)) continue;
            processed.insert(s);
            auto [far, dist] = bfs_farthest(adj, s);
            for (int d : dist) if (d > best) best = d;
            int maxd = dist[far];
            for (int i = 0; i < (int)dist.size(); ++i)
                if (dist[i] == maxd && !processed.count(i))
                    next.push_back(i);
        }
        frontier.swap(next);
    }
    return best;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.n == 0) { cout << 0 << "\n"; return 0; }

    auto adj = adjacency(g);
    vector<char> visited(g.n, 0);
    int overall = 0;
    const int SMALL_LIMIT = 5000;          // exact BFS threshold for small components

    for (int i = 0; i < g.n; ++i) if (!visited[i]) {
        // gather component nodes
        vector<int> comp;
        queue<int> q;
        visited[i] = 1;
        q.push(i);
        long long edge_twice = 0;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            comp.push_back(u);
            edge_twice += adj[u].size();
            for (int v : adj[u]) if (!visited[v]) {
                visited[v] = 1;
                q.push(v);
            }
        }
        long long edges_in_comp = edge_twice / 2;

        int comp_diam = 0;
        if (edges_in_comp == (long long)comp.size() - 1) {
            // Tree: exact via double BFS
            auto [far1, _] = bfs_farthest(adj, comp[0]);
            auto [far2, dist2] = bfs_farthest(adj, far1);
            for (int d : dist2) if (d > comp_diam) comp_diam = d;
        } else if ((int)comp.size() <= SMALL_LIMIT) {
            comp_diam = exact_diameter_small(adj, comp);
        } else {
            comp_diam = diameter_general(adj, comp);
        }
        overall = max(overall, comp_diam);
    }

    cout << overall << "\n";
    return 0;
}
