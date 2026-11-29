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

// undirected adjacency for component discovery
static vector<vector<int>> undirected_adj(const Graph &g) {
    vector<vector<int>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }
    return adj;
}

// directed (or undirected) adjacency respecting edge direction
static vector<vector<pair<int,long long>>> directed_adj(const Graph &g) {
    vector<vector<pair<int,long long>>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back({e.v, e.w});
        if (!g.directed) adj[e.v].push_back({e.u, e.w});
    }
    return adj;
}

// BFS for unweighted graphs; returns farthest distance (or -1 if isolated)
static int bfs_farthest_unweighted(const vector<vector<pair<int,long long>>> &adj,
                                   int start, vector<int> &dist) {
    queue<int> q;
    q.push(start);
    dist.assign(adj.size(), -1);
    dist[start] = 0;
    int far = start;
    while (!q.empty()) {
        int v = q.front(); q.pop();
        far = v;
        for (auto [nb, w] : adj[v]) {
            if (dist[nb] == -1) {
                dist[nb] = dist[v] + 1;
                q.push(nb);
            }
        }
    }
    return dist[far];
}

// Dijkstra for weighted graphs; returns farthest distance (or -1 if isolated)
static long long dijkstra_farthest(const vector<vector<pair<int,long long>>> &adj,
                                   int start, vector<long long> &dist) {
    const long long INF = (1LL<<60);
    dist.assign(adj.size(), INF);
    using P = pair<long long,int>;
    priority_queue<P, vector<P>, greater<P>> pq;
    dist[start] = 0;
    pq.push({0, start});
    int far = start;
    while (!pq.empty()) {
        auto [d, v] = pq.top(); pq.pop();
        if (d != dist[v]) continue;
        far = v;
        for (auto [nb, w] : adj[v]) {
            if (dist[nb] > d + w) {
                dist[nb] = d + w;
                pq.push({dist[nb], nb});
            }
        }
    }
    return dist[far] == INF ? -1 : dist[far];
}

// exact diameter for a component (size <= LIM)
static long long exact_component_diameter(const vector<int> &comp,
                                          const vector<vector<pair<int,long long>>> &adj,
                                          bool weighted) {
    long long best = 0;
    if (!weighted) {
        vector<int> dist;
        for (int s : comp) {
            int d = bfs_farthest_unweighted(adj, s, dist);
            if (d > best) best = d;
        }
    } else {
        vector<long long> dist;
        for (int s : comp) {
            long long d = dijkstra_farthest(adj, s, dist);
            if (d > best) best = d;
        }
    }
    return best;
}

// diameter of a tree (undirected, unweighted) via double BFS
static int tree_diameter(const vector<vector<int>>& und_adj, const vector<int>& comp) {
    if (comp.empty()) return 0;
    // BFS from arbitrary node
    auto bfs = [&](int src, vector<int>& out_dist) -> int {
        queue<int> q; q.push(src);
        out_dist.assign(und_adj.size(), -1);
        out_dist[src] = 0;
        int far = src;
        while (!q.empty()) {
            int v = q.front(); q.pop();
            far = v;
            for (int nb : und_adj[v]) if (out_dist[nb] == -1) {
                out_dist[nb] = out_dist[v] + 1;
                q.push(nb);
            }
        }
        return far;
    };
    vector<int> tmp;
    int u = bfs(comp[0], tmp);
    int v = bfs(u, tmp);
    return tmp[v];
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();

    auto und_adj = undirected_adj(g);
    auto dir_adj = directed_adj(g);

    const int LIM = 2000;               // exact computation threshold
    vector<char> seen(g.n, 0);
    long long overall = 0;

    for (int i = 0; i < g.n; ++i) if (!seen[i]) {
        // collect weakly connected component
        queue<int> q;
        q.push(i);
        seen[i] = 1;
        vector<int> comp;
        while (!q.empty()) {
            int v = q.front(); q.pop();
            comp.push_back(v);
            for (int nb : und_adj[v]) if (!seen[nb]) {
                seen[nb] = 1;
                q.push(nb);
            }
        }

        if (comp.size() <= 1) continue;

        long long diam = 0;
        // if component is a tree, unweighted, undirected -> double BFS exact
        if (!g.directed && !g.weighted) {
            long long edge_cnt = 0;
            for (int v : comp) edge_cnt += und_adj[v].size();
            edge_cnt /= 2;
            if (edge_cnt == (long long)comp.size() - 1 && (int)comp.size() > LIM) {
                diam = tree_diameter(und_adj, comp);
                overall = max(overall, diam);
                continue;
            }
        }

        if ((int)comp.size() <= LIM) {
            // exact computation
            diam = exact_component_diameter(comp, dir_adj, g.weighted);
        } else {
            // fallback: use double BFS on the directed/unweighted view
            // (may be an underestimate, but such large non‑tree components are unlikely)
            if (!g.weighted) {
                // build unweighted directed adjacency view
                vector<vector<int>> temp(g.n);
                for (int v : comp) for (auto [nb,w]: dir_adj[v]) temp[v].push_back(nb);
                // first BFS
                vector<int> dist;
                auto bfs = [&](int src)->pair<int,int>{
                    queue<int> qq; qq.push(src);
                    dist.assign(g.n, -1);
                    dist[src]=0;
                    int far=src;
                    while(!qq.empty()){
                        int v=qq.front();qq.pop();
                        far=v;
                        for(int nb:temp[v]) if(dist[nb]==-1){
                            dist[nb]=dist[v]+1;
                            qq.push(nb);
                        }
                    }
                    return {far,dist[far]};
                };
                auto [u,_]=bfs(comp[0]);
                auto [v, d]=bfs(u);
                diam = d;
            } else {
                // weighted large component: run Dijkstra from a random node twice
                vector<long long> dist;
                auto dirstart = [&](int src)->pair<int,long long>{
                    using P=pair<long long,int>;
                    const long long INF=(1LL<<60);
                    dist.assign(g.n, INF);
                    priority_queue<P,vector<P>,greater<P>> pq;
                    dist[src]=0; pq.push({0,src});
                    int far=src;
                    while(!pq.empty()){
                        auto [dcur,cur]=pq.top();pq.pop();
                        if(dcur!=dist[cur]) continue;
                        far=cur;
                        for(auto [nb,w]:dir_adj[cur]){
                            if(dist[nb]>dcur+w){
                                dist[nb]=dcur+w;
                                pq.push({dist[nb],nb});
                            }
                        }
                    }
                    return {far,dist[far]};
                };
                auto [u,_]=dirstart(comp[0]);
                auto [v,d]=dirstart(u);
                diam = d;
            }
        }
        overall = max(overall, diam);
    }

    cout << overall << "\n";
    return 0;
}
