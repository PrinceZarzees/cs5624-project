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

// adjacency list (undirected)
static vector<vector<int>> adjacency(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        if (!g.directed) adj[e.v].push_back(e.u);
    }
    return adj;
}

// BFS returning distance vector from src
static vector<int> bfs_dist(const vector<vector<int>>& adj, int src) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    dist[src] = 0;
    q.push(src);
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) {
            if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                q.push(v);
            }
        }
    }
    return dist;
}

// Return farthest node and its distance from src
static pair<int,int> farthest(const vector<int>& dist) {
    int node = -1, d = -1;
    for (int i = 0; i < (int)dist.size(); ++i) {
        if (dist[i] > d) {
            d = dist[i];
            node = i;
        }
    }
    return {node, d};
}

// Exact diameter using iterative refinement based on distance bounds
static int compute_diameter(const vector<vector<int>>& adj) {
    if (adj.empty()) return 0;
    int n = adj.size();

    // start from an arbitrary node (0)
    int start = 0;
    while (start < n && adj[start].empty()) ++start;
    if (start == n) return 0;

    // first sweep
    vector<int> dist0 = bfs_dist(adj, start);
    auto [a, da] = farthest(dist0);

    // second sweep
    vector<int> distA = bfs_dist(adj, a);
    auto [b, db] = farthest(distA);
    int diameter = db;

    // third sweep from b
    vector<int> distB = bfs_dist(adj, b);
    // we now have two distance arrays distA, distB

    // iterative improvement
    while (true) {
        int bestNode = -1;
        int bestBound = -1;
        for (int v = 0; v < n; ++v) {
            int bound = max(distA[v], distB[v]); // lower bound on eccentricity of v
            if (bound > diameter && bound > bestBound) {
                bestBound = bound;
                bestNode = v;
            }
        }
        if (bestNode == -1) break; // no node can improve the current diameter

        // compute true eccentricity of bestNode
        vector<int> distV = bfs_dist(adj, bestNode);
        int ecc = *max_element(distV.begin(), distV.end());
        if (ecc > diameter) {
            diameter = ecc;
            // refresh distance arrays from the two new farthest nodes
            auto [newA, dna] = farthest(distV);
            distA = bfs_dist(adj, newA);
            auto [newB, dnb] = farthest(distA);
            distB = bfs_dist(adj, newB);
        } else {
            // even though bound > diameter, true eccentricity not larger; still we can discard this node
            // to avoid infinite loop we set its bound to diameter by marking it examined
            // (simply continue; next iteration won't pick it because bound <= diameter)
        }
    }
    return diameter;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    int ans = compute_diameter(adj);
    cout << ans << "\n";
    return 0;
}
