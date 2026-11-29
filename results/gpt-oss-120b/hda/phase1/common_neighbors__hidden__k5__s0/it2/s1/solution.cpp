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
    if (cin >> k) {
        g.query_k = k;
        g.query.resize(k);
        for (auto &q : g.query) cin >> q;
    }
    return g;
}

/*** Dinic max‑flow with unit capacities ***/
struct Dinic {
    struct DEdge { int to, rev; int cap; };
    int N;
    vector<vector<DEdge>> G;
    vector<int> level, it;
    Dinic(int n): N(n), G(n), level(n), it(n) {}
    void addEdge(int fr, int to, int cap) {
        DEdge a{to, (int)G[to].size(), cap};
        DEdge b{fr, (int)G[fr].size(), 0};
        G[fr].push_back(a);
        G[to].push_back(b);
    }
    bool bfs(int s, int t) {
        fill(level.begin(), level.end(), -1);
        queue<int> q;
        level[s]=0; q.push(s);
        while(!q.empty()){
            int v=q.front(); q.pop();
            for(const auto& e:G[v]){
                if(e.cap>0 && level[e.to]==-1){
                    level[e.to]=level[v]+1;
                    q.push(e.to);
                }
            }
        }
        return level[t]!=-1;
    }
    int dfs(int v, int t, int f){
        if(v==t) return f;
        for(int &i=it[v]; i<(int)G[v].size(); ++i){
            DEdge &e=G[v][i];
            if(e.cap>0 && level[e.to]==level[v]+1){
                int ret=dfs(e.to,t,min(f,e.cap));
                if(ret){
                    e.cap-=ret;
                    G[e.to][e.rev].cap+=ret;
                    return ret;
                }
            }
        }
        return 0;
    }
    int maxflow(int s, int t){
        int flow=0, inf=1e9;
        while(bfs(s,t)){
            fill(it.begin(), it.end(), 0);
            int f;
            while((f=dfs(s,t,inf))>0) flow+=f;
        }
        return flow;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if (g.query_k != 2) { cout << 0 << "\n"; return 0; }
    int s = (int)g.query[0];
    int t = (int)g.query[1];
    Dinic dinic(g.n);
    for (const auto &e : g.edges) {
        if (g.directed) {
            dinic.addEdge(e.u, e.v, 1);
        } else {
            // undirected edge -> two directed edges with capacity 1 each
            dinic.addEdge(e.u, e.v, 1);
            dinic.addEdge(e.v, e.u, 1);
        }
    }
    int ans = dinic.maxflow(s, t);
    cout << ans << "\n";
    return 0;
}
