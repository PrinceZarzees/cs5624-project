// ---------------------------------------------------------------------------
#include <bits/stdc++.h>
using namespace std;
struct Edge{int u,v; long long w;};
struct Graph{
    int n=0; long long m=0; bool directed=false, weighted=false;
    vector<Edge> edges;
    int query_k=0; vector<long long> query;
};
static Graph read_graph(){
    Graph g; int d=0,w=0;
    if(!(cin>>g.n>>g.m>>d>>w)) return g;
    g.directed=d; g.weighted=w;
    g.edges.resize(g.m);
    for(auto &e:g.edges){
        cin>>e.u>>e.v; e.w=1;
        if(g.weighted) cin>>e.w;
    }
    int k; if(cin>>k){g.query_k=k; g.query.resize(k); for(auto &q:g.query)cin>>q;}
    return g;
}
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g=read_graph();
    vector<vector<int>> adj(g.n);
    for(auto &e:g.edges){
        adj[e.u].push_back(e.v);
        if(!g.directed) adj[e.v].push_back(e.u);
    }
    vector<char> vis(g.n,0);
    int start=-1;
    for(int i=0;i<g.n;i++) if(!adj[i].empty()){start=i;break;}
    if(start==-1){
        // no edges: connected only if n<=1
        cout<<(g.n<=1?"YES":"NO")<<"\n";
        return 0;
    }
    queue<int> q; q.push(start); vis[start]=1;
    int cnt=0;
    while(!q.empty()){
        int u=q.front();q.pop();cnt++;
        for(int v:adj[u]) if(!vis[v]){vis[v]=1;q.push(v);}
    }
    bool all=true;
    for(int i=0;i<g.n;i++) if(!vis[i]){all=false;break;}
    cout<<(all?"YES":"NO")<<"\n";
    return 0;
}
