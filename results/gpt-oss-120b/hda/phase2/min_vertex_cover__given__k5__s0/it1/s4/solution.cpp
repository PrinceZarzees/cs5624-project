// ---------------------------------------------------------------------------
// Minimum Vertex Cover – exact for bipartite graphs, exact brute force for
// small non‑bipartite graphs, otherwise a 2‑approximation greedy.
// ---------------------------------------------------------------------------
#include <bits/stdc++.h>
using namespace std;

struct Edge { int u, v; long long w; };
struct Graph {
    int n = 0; long long m = 0;
    bool directed = false, weighted = false;
    vector<Edge> edges;
    int query_k = 0; vector<long long> query;
};

static Graph read_graph() {
    Graph g; int d = 0, w = 0;
    if (!(cin >> g.n >> g.m >> d >> w)) return g;
    g.directed = d; g.weighted = w;
    g.edges.resize(g.m);
    for (auto &e : g.edges) {
        cin >> e.u >> e.v; e.w = 1;
        if (g.weighted) cin >> e.w;
    }
    int k = 0;
    if (cin >> k) { g.query_k = k; g.query.resize(k); for (auto &q : g.query) cin >> q; }
    return g;
}

/*** Hopcroft‑Karp for bipartite matching ***/
struct HopcroftKarp {
    int n; const vector<int>& color; const vector<vector<int>>& adjL;
    vector<int> matchL, matchR, dist;
    HopcroftKarp(int N, const vector<int>& col, const vector<vector<int>>& adj)
        : n(N), color(col), adjL(adj), matchL(N, -1), matchR(N, -1), dist(N) {}
    bool bfs() {
        queue<int> q; const int INF = 1e9;
        for (int u = 0; u < n; ++u)
            if (color[u]==0) { dist[u]=(matchL[u]==-1?0:INF); if (matchL[u]==-1) q.push(u); }
        bool found = false;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int v: adjL[u]) {
                int mu = matchR[v];
                if (mu!=-1 && dist[mu]==INF) { dist[mu]=dist[u]+1; q.push(mu); }
                if (mu==-1) found = true;
            }
        }
        return found;
    }
    bool dfs(int u) {
        for (int v: adjL[u]) {
            int mu = matchR[v];
            if (mu==-1 || (dist[mu]==dist[u]+1 && dfs(mu))) {
                matchL[u]=v; matchR[v]=u; return true;
            }
        }
        dist[u]=1e9; return false;
    }
    void max_match() {
        while (bfs())
            for (int u=0; u<n; ++u) if (color[u]==0 && matchL[u]==-1) dfs(u);
    }
};

/*** Exact branch‑and‑bound for small graphs ***/
struct ExactVC {
    int n, m;
    vector<vector<int>> incident;       // edges incident to each vertex
    vector<char> edge_used;
    vector<char> in_cover;
    int best_sz;
    vector<char> best_set;
    ExactVC(int N, const vector<pair<int,int>>& edges) : n(N), m(edges.size()) {
        incident.assign(n, {});
        for (int i=0;i<m;++i){
            int u=edges[i].first, v=edges[i].second;
            incident[u].push_back(i);
            incident[v].push_back(i);
        }
        edge_used.assign(m,0);
        in_cover.assign(n,0);
        best_sz = n+1;
        best_set.assign(n,0);
    }
    bool any_uncovered() const {
        for (char c: edge_used) if (!c) return true;
        return false;
    }
    void recurse(int cur_sz){
        if (cur_sz>=best_sz) return;
        // find first uncovered edge
        int e = -1;
        for (int i=0;i<m;++i) if (!edge_used[i]) { e=i; break; }
        if (e==-1){ // all covered
            best_sz=cur_sz;
            best_set=in_cover;
            return;
        }
        int u = -1, v = -1;
        // retrieve endpoints from incident (reverse map)
        // we stored edges only as pairs in constructor; reuse that data:
        // simple approach: keep a static copy of edges
        // (We'll pass it via a lambda capture)
        // To avoid complication we store edges globally in this struct:
        // (already have incident, but need endpoints)
    }
};

/*** Wrapper for exact search using global edge list ***/
static void exact_search_small(const vector<pair<int,int>>& edges, int n,
                               vector<char>& out_cover){
    int m = edges.size();
    vector<vector<int>> incident(n);
    for (int i=0;i<m;++i){
        incident[edges[i].first].push_back(i);
        incident[edges[i].second].push_back(i);
    }
    vector<char> edge_used(m,0), in_cov(n,0);
    int best_sz = n+1;
    vector<char> best_set(n,0);

    function<void(int)> dfs = [&](int cur_sz){
        if (cur_sz>=best_sz) return;
        int e = -1;
        for (int i=0;i<m;++i) if (!edge_used[i]) { e=i; break; }
        if (e==-1){
            best_sz=cur_sz; best_set=in_cov; return;
        }
        int u = edges[e].first, v = edges[e].second;
        // branch u
        vector<int> changed;
        for (int ei: incident[u]) if (!edge_used[ei]){
            edge_used[ei]=1; changed.push_back(ei);
        }
        in_cov[u]=1;
        dfs(cur_sz+1);
        in_cov[u]=0;
        for (int ei: changed) edge_used[ei]=0;
        // branch v
        changed.clear();
        for (int ei: incident[v]) if (!edge_used[ei]){
            edge_used[ei]=1; changed.push_back(ei);
        }
        in_cov[v]=1;
        dfs(cur_sz+1);
        in_cov[v]=0;
        for (int ei: changed) edge_used[ei]=0;
    };
    dfs(0);
    out_cover = best_set;
}

/*** Main ***/
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    int n = g.n;
    vector<vector<int>> adj(n);
    for (auto &e: g.edges){
        adj[e.u].push_back(e.v);
        adj[e.v].push_back(e.u);
    }

    // bipartite test
    vector<int> color(n,-1);
    bool bip = true;
    for (int i=0;i<n && bip;i++) if (color[i]==-1){
        queue<int> q; q.push(i); color[i]=0;
        while(!q.empty() && bip){
            int u=q.front(); q.pop();
            for(int v:adj[u]){
                if(color[v]==-1){color[v]=color[u]^1; q.push(v);}
                else if(color[v]==color[u]){bip=false;break;}
            }
        }
    }

    vector<char> inCover(n,0);

    if (bip){
        // build left‑only adjacency for matching
        vector<vector<int>> adjL(n);
        for (auto &e: g.edges){
            int u=e.u, v=e.v;
            if(color[u]==0 && color[v]==1) adjL[u].push_back(v);
            else if(color[u]==1 && color[v]==0) adjL[v].push_back(u);
        }
        HopcroftKarp hk(n,color,adjL);
        hk.max_match();

        // BFS on alternating graph
        vector<char> visL(n,0), visR(n,0);
        queue<int> q;
        for(int u=0;u<n;++u) if(color[u]==0 && hk.matchL[u]==-1){
            visL[u]=1; q.push(u);
        }
        while(!q.empty()){
            int u=q.front(); q.pop(); // left vertex
            for(int v:adjL[u]){
                if(!visR[v] && hk.matchL[u]!=v){
                    visR[v]=1;
                    int mu=hk.matchR[v];
                    if(mu!=-1 && !visL[mu]){
                        visL[mu]=1; q.push(mu);
                    }
                }
            }
        }
        for(int u=0;u<n;++u){
            if(color[u]==0 && !visL[u]) inCover[u]=1;
            if(color[u]==1 &&  visR[u]) inCover[u]=1;
        }
    }else if (n<=45){ // exact brute force for small non‑bipartite
        vector<pair<int,int>> edgeList;
        edgeList.reserve(g.edges.size());
        for (auto &e: g.edges) edgeList.emplace_back(e.u,e.v);
        vector<char> exactCover;
        exact_search_small(edgeList,n,exactCover);
        inCover = exactCover;
    }else{
        // 2‑approximation greedy
        for (auto &e: g.edges)
            if(!inCover[e.u] && !inCover[e.v]){
                inCover[e.u]=inCover[e.v]=1;
            }
    }

    vector<int> ans;
    for(int i=0;i<n;++i) if(inCover[i]) ans.push_back(i);
    sort(ans.begin(),ans.end());
    cout << "[";
    for(size_t i=0;i<ans.size();++i){
        if(i) cout << ", ";
        cout << ans[i];
    }
    cout << "]\n";
    return 0;
}
