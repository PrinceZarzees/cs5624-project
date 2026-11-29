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
    
    // Priority queue for Dijkstra's algorithm
    priority_queue<pair<long long, int>, vector<pair<long long, int>>, greater<pair<long long, int>>> pq;
    vector<long long> dist(g.n, LLONG_MAX);
    vector<long long> count(g.n, 0);
    dist[start] = 0;
    count[start] = 1;
    pq.push({0, start});
    
    while (!pq.empty()) {
        long long current_dist = pq.top().first;
        int current_node = pq.top().second;
        pq.pop();
        
        if (current_node == end) break;
        
        if (current_dist > dist[current_node]) continue;
        
        for (const auto &neighbor : adj[current_node]) {
            int next_node = neighbor.first;
            long long weight = neighbor.second;
            long long new_dist = current_dist + weight;
            
            if (new_dist < dist[next_node]) {
                dist[next_node] = new_dist;
                count[next_node] = count[current_node];
                pq.push({new_dist, next_node});
            } else if (new_dist == dist[next_node]) {
                count[next_node] += count[current_node];
            }
        }
    }
    
    cout << count[end] << "\n";
    return 0;
}
