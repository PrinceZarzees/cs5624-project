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
    
    // Dijkstra's algorithm for shortest path in a directed weighted graph
    if (g.query_k != 2) {
        cout << 0 << "\n";
        return 0;
    }
    
    int start = g.query[0];
    int end = g.query[1];
    
    // Initialize distances with infinity
    vector<long long> dist(g.n, LLONG_MAX);
    dist[start] = 0;
    
    // Priority queue for Dijkstra's algorithm
    priority_queue<pair<long long, int>, vector<pair<long long, int>>, greater<>> pq;
    pq.push({0, start});
    
    while (!pq.empty()) {
        long long current_dist = pq.top().first;
        int current_node = pq.top().second;
        pq.pop();
        
        // Skip if we've already found a shorter path to this node
        if (current_dist > dist[current_node]) continue;
        
        // Explore neighbors
        for (const auto &neighbor : adj[current_node]) {
            int next_node = neighbor.first;
            long long weight = neighbor.second;
            long long new_dist = current_dist + weight;
            
            // Update distance if we found a shorter path
            if (new_dist < dist[next_node]) {
                dist[next_node] = new_dist;
                pq.push({new_dist, next_node});
            }
        }
    }
    
    // If the distance is still infinity, it means there is no path
    if (dist[end] == LLONG_MAX) {
        cout << -1 << "\n";
    } else {
        cout << dist[end] << "\n";
    }
    
    return 0;
}
