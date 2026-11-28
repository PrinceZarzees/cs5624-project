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
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    return adj;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    
    // Create a set of edges for quick lookup
    set<pair<int, int>> edge_set;
    for (const auto &e : g.edges) {
        if (e.u < e.v) {
            edge_set.insert({e.u, e.v});
        } else {
            edge_set.insert({e.v, e.u});
        }
    }
    
    // Count triangles
    int triangle_count = 0;
    for (int u = 0; u < g.n; ++u) {
        // Sort the neighbors of u for binary search
        vector<int> neighbors = adj[u];
        sort(neighbors.begin(), neighbors.end());
        
        // For each pair of neighbors of u, check if they are connected
        for (int i = 0; i < neighbors.size(); ++i) {
            for (int j = i + 1; j < neighbors.size(); ++j) {
                int v = neighbors[i];
                int w = neighbors[j];
                // Use the edge set to check if v and w are connected
                if (edge_set.find({v, w}) != edge_set.end()) {
                    triangle_count++;
                }
            }
        }
    }
    
    // Each triangle is counted three times (once for each node), so divide by 3
    cout << triangle_count / 3 << "\n";
    return 0;
}
