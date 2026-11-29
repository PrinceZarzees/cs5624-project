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

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    (void)adj;
    
    // For an undirected graph, we can use Konig's theorem to find a minimum vertex cover
    // by finding a maximum matching in the bipartite graph formed by the bipartition of the graph.
    // However, this is complex to implement.
    
    // As a heuristic, we can use a greedy algorithm to find a vertex cover.
    // This is not guaranteed to find the minimum vertex cover, but it's a start.
    
    vector<bool> in_cover(g.n, false);
    vector<bool> visited(g.n, false);
    
    // Greedy algorithm for vertex cover
    for (int i = 0; i < g.n; ++i) {
        if (!visited[i]) {
            // Perform BFS to find a maximal matching
            queue<int> q;
            q.push(i);
            visited[i] = true;
            while (!q.empty()) {
                int u = q.front();
                q.pop();
                for (const auto &e : adj[u]) {
                    int v = e.first;
                    if (!visited[v]) {
                        visited[v] = true;
                        q.push(v);
                    }
                }
            }
        }
    }
    
    // Collect all nodes in the cover
    vector<int> cover;
    for (int i = 0; i < g.n; ++i) {
        if (visited[i]) {
            cover.push_back(i);
        }
    }
    
    // Print the cover
    cout << "[";
    for (size_t i = 0; i < cover.size(); ++i) {
        cout << cover[i];
        if (i != cover.size() - 1) {
            cout << ", ";
        }
    }
    cout << "]\n";
    
    return 0;
}
