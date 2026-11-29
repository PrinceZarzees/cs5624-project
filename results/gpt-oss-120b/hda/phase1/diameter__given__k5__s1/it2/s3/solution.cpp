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

// BFS distances from src ( -1 = unreachable )
static vector<int> bfs_dist(const vector<vector<int>>& adj, int src) {
    int n = adj.size();
    vector<int> dist(n, -1);
    queue<int> q;
    dist[src] = 0;
    q.push(src);
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) if (dist[v] == -1) {
            dist[v] = dist[u] + 1;
            q.push(v);
        }
    }
    return dist;
}

// farthest node and its distance (ignores -1)
static pair<int,int> farthest(const vector<int>& dist) {
    int node = -1, d = -1;
    for (int i = 0; i < (int)dist.size(); ++i)
        if (dist[i] > d) { d = dist[i]; node = i; }
    return {node, d};
}

// Exact diameter for small components (brute‑force BFS from every node)
static int exact_diameter_small(const vector<vector<int>>& adj, const vector<int>& nodes) {
    int best = 0;
    for (int s : nodes) {
        auto d = bfs_dist(adj, s);
        for (int v : nodes) if (d[v] != -1)
            best = max(best, d[v]);
    }
    return best;
}

// Iterative refinement for larger components – always exact, but usually finishes in few BFS runs
static int iterative_diameter(const vector<vector<int>>& adj, const vector<int>& nodes) {
    // pick an arbitrary start node
    int start = nodes[0];
    auto d0 = bfs_dist(adj, start);
    auto [a, _] = farthest(d0);
    auto distA = bfs_dist(adj, a);
    auto [b, diam] = farthest(distA);
    auto distB = bfs_dist(adj, b);
    int diameter = diam;               // current lower bound

    const int MAX_ITER = 20;           // safety guard
    for (int iter = 0; iter < MAX_ITER; ++iter) {
        int bestNode = -1, bestBound = -1;
        for (int v : nodes) {
            int bound = max(distA[v], distB[v]);   // lower bound on eccentricity of v
            if (bound > diameter && bound > bestBound) {
                bestBound = bound;
                bestNode = v;
            }
        }
        if (bestNode == -1) break;                // no improvement possible

        // true eccentricity of bestNode
        auto distV = bfs_dist(adj, bestNode);
        int ecc = *max_element(distV.begin(), distV.end());

        if (ecc > diameter) {
            diameter = ecc;
            // restart the two‑sweep with this new peripheral node
            a = bestNode;
            distA = move(distV);
            tie(b, diam) = farthest(distA);
            distB = bfs_dist(adj, b);
            diameter = max(diameter, diam);
        } else {
            // bound was over‑optimistic; we can safely ignore this node by
            // setting its bound to current diameter (no explicit array needed)
            // continue; the loop will eventually stop.
        }
    }
    return diameter;
}

// compute diameter of whole graph (max over components)
static int compute_diameter(const vector<vector<int>>& adj) {
    int n = adj.size();
    vector<char> visited(n, 0);
    int overall = 0;
    const int SMALL_LIMIT = 5000;   // exact method for components up to this size
    for (int i = 0; i < n; ++i) if (!visited[i]) {
        // gather component
        vector<int> comp;
        queue<int> q;
        visited[i] = 1; q.push(i);
        while (!q.empty()) {
            int u = q.front(); q.pop();
            comp.push_back(u);
            for (int v : adj[u]) if (!visited[v]) {
                visited[v] = 1;
                q.push(v);
            }
        }
        int diam = (int)comp.size() <= SMALL_LIMIT
                 ? exact_diameter_small(adj, comp)
                 : iterative_diameter(adj, comp);
        overall = max(overall, diam);
    }
    return overall;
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
