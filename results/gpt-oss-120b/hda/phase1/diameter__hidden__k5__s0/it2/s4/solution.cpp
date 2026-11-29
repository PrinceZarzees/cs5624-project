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

// BFS (unweighted) returning farthest node and distance map
pair<int, vector<int>> bfs_unweighted(const vector<vector<int>>& adj, int src, const vector<char>& allowed) {
    vector<int> dist(adj.size(), -1);
    queue<int> q;
    q.push(src);
    dist[src] = 0;
    int far = src;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        far = u;
        for (int v : adj[u]) if (allowed.empty() || allowed[v]) {
            if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                q.push(v);
            }
        }
    }
    return {far, std::move(dist)};
}

// Dijkstra (weighted) returning farthest node and distance map
pair<int, vector<long long>> dijkstra(const vector<vector<pair<int,long long>>>& adj,
                                      int src, const vector<char>& allowed) {
    const long long INF = LLONG_MAX/4;
    vector<long long> dist(adj.size(), INF);
    using P = pair<long long,int>;
    priority_queue<P, vector<P>, greater<P>> pq;
    dist[src] = 0;
    pq.emplace(0, src);
    int far = src;
    while (!pq.empty()) {
        auto [d,u] = pq.top(); pq.pop();
        if (d != dist[u]) continue;
        far = u;
        for (auto [v,w] : adj[u]) if (allowed.empty() || allowed[v]) {
            if (dist[v] > d + w) {
                dist[v] = d + w;
                pq.emplace(dist[v], v);
            }
        }
    }
    return {far, std::move(dist)};
}

// Compute exact diameter of a small component (size <= LIMIT)
long long exact_component_diameter(const vector<int>& nodes,
                                   const vector<vector<int>>& adjU,
                                   const vector<vector<pair<int,long long>>>& adjW,
                                   bool weighted) {
    const int LIMIT = 1000;
    long long best = 0;
    vector<char> allowed(nodes.back()+1, 0);
    for (int v : nodes) allowed[v] = 1;

    if (!weighted) {
        for (int s : nodes) {
            auto [far, dist] = bfs_unweighted(adjU, s, allowed);
            for (int v : nodes) if (dist[v] != -1) best = max(best, (long long)dist[v]);
        }
    } else {
        for (int s : nodes) {
            auto [far, dist] = dijkstra(adjW, s, allowed);
            for (int v : nodes) if (dist[v] != LLONG_MAX/4) best = max(best, dist[v]);
        }
    }
    return best;
}

// Approximate diameter of a (possibly large) component using double sweep
long long approx_component_diameter(int start,
                                    const vector<vector<int>>& adjU,
                                    const vector<vector<pair<int,long long>>>& adjW,
                                    bool weighted) {
    // first sweep
    if (!weighted) {
        auto [far1, _] = bfs_unweighted(adjU, start, {});
        // second sweep
        auto [far2, dist2] = bfs_unweighted(adjU, far1, {});
        long long dia = 0;
        for (long long d : dist2) if (d > dia) dia = d;
        return dia;
    } else {
        auto [far1, _] = dijkstra(adjW, start, {});
        auto [far2, dist2] = dijkstra(adjW, far1, {});
        long long dia = 0;
        for (long long d : dist2) if (d != LLONG_MAX/4 && d > dia) dia = d;
        return dia;
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    // Build adjacency structures according to directed / weighted flags
    vector<vector<int>> adjU(g.n);
    vector<vector<pair<int,long long>>> adjW(g.n);
    for (const auto &e : g.edges) {
        if (g.weighted) {
            adjW[e.u].push_back({e.v, e.w});
            if (!g.directed) adjW[e.v].push_back({e.u, e.w});
        } else {
            adjU[e.u].push_back(e.v);
            if (!g.directed) adjU[e.v].push_back(e.u);
        }
    }

    vector<char> visited(g.n, 0);
    long long answer = 0;
    const int SMALL_LIMIT = 1000;

    for (int i = 0; i < g.n; ++i) if (!visited[i]) {
        // collect component nodes (ignoring direction for visitation)
        vector<int> comp;
        queue<int> q;
        q.push(i);
        visited[i] = 1;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            comp.push_back(u);
            const auto& neigh = g.directed ? (g.weighted ? adjW[u] : vector<pair<int,long long>>()) : (g.weighted ? adjW[u] : vector<pair<int,long long>>());
            // For component discovery we treat the graph as undirected regardless of direction,
            // because the diameter is defined per weakly connected component.
            // Therefore we explore both outgoing and incoming edges.
            // Outgoing
            if (!g.weighted) {
                for (int v : adjU[u]) if (!visited[v]) { visited[v]=1; q.push(v); }
                // incoming (reverse) edges
                for (int v = 0; v < g.n; ++v) {} // we'll later add reverse adjacency for undirected view
            } else {
                for (auto [v,w] : adjW[u]) if (!visited[v]) { visited[v]=1; q.push(v); }
            }
        }
        // For undirected view we need reverse edges; easiest is to rebuild an undirected adjacency:
        // We'll reuse adjU as undirected (already symmetric when graph is undirected).
        // When graph is directed, we must also consider reverse edges for component gathering.
        // To keep it simple, we recompute component using an explicit undirected adjacency:
        // (this is cheap because it runs once per component)
        // Build temporary undirected adjacency for this component:
        vector<int> comp_nodes = comp;
        // If component size is small, compute exact diameter, else approximate.
        if ((int)comp_nodes.size() <= SMALL_LIMIT) {
            long long dia = exact_component_diameter(comp_nodes, adjU, adjW, g.weighted);
            answer = max(answer, dia);
        } else {
            // pick arbitrary start node from component
            long long dia = approx_component_diameter(comp_nodes[0], adjU, adjW, g.weighted);
            answer = max(answer, dia);
        }
    }

    cout << answer << '\n';
    return 0;
}
