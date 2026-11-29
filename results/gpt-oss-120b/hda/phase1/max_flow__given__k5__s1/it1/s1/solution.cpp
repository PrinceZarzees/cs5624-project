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

// Dinic max flow implementation
struct Dinic {
    struct Edge {
        int to;
        long long cap;
        int rev;
    };
    int n;
    vector<vector<Edge>> g;
    vector<int> level, it;
    Dinic(int n): n(n), g(n), level(n), it(n) {}
    void addEdge(int fr, int to, long long cap) {
        Edge a{to, cap, (int)g[to].size()};
        Edge b{fr, 0, (int)g[fr].size()};
        g[fr].push_back(a);
        g[to].push_back(b);
    }
    bool bfs(int s, int t) {
        fill(level.begin(), level.end(), -1);
        queue<int> q;
        level[s]=0; q.push(s);
        while(!q.empty()){
            int v=q.front(); q.pop();
            for(const auto &e:g[v]){
                if(e.cap>0 && level[e.to]==-1){
                    level[e.to]=level[v]+1;
                    q.push(e.to);
                }
            }
        }
        return level[t]!=-1;
    }
    long long dfs(int v, int t, long long f){
        if(v==t) return f;
        for(int &i=it[v]; i<(int)g[v].size(); ++i){
            Edge &e=g[v][i];
            if(e.cap>0 && level[e.to]==level[v]+1){
                long long ret=dfs(e.to,t,min(f,e.cap));
                if(ret>0){
                    e.cap-=ret;
                    g[e.to][e.rev].cap+=ret;
                    return ret;
                }
            }
        }
        return 0;
    }
    long long maxflow(int s, int t){
        long long flow=0, INF=LLONG_MAX;
        while(bfs(s,t)){
            fill(it.begin(), it.end(), 0);
            while(true){
                long long f=dfs(s,t,INF);
                if(f==0) break;
                flow+=f;
            }
        }
        return flow;
    }
};

int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    if(g.query_k<2){
        cout << 0 << "\n";
        return 0;
    }
    int s = (int)g.query[0];
    int t = (int)g.query[1];
    Dinic mf(g.n);
    for(const auto &e: g.edges){
        mf.addEdge(e.u, e.v, e.w);
    }
    long long ans = mf.maxflow(s,t);
    cout << ans << "\n";
    return 0;
}
