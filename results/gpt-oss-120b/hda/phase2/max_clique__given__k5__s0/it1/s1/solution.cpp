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

// Build undirected adjacency (ignore directed flag, problem states undirected)
static void build_adj(const Graph &g,
                      vector<vector<int>> &adjList,
                      vector<unordered_set<int>> &adjSet) {
    adjList.assign(g.n, {});
    adjSet.assign(g.n, {});
    for (const auto &e : g.edges) {
        int u = e.u, v = e.v;
        if (u==v) continue;
        adjList[u].push_back(v);
        adjList[v].push_back(u);
        adjSet[u].insert(v);
        adjSet[v].insert(u);
    }
    for (int i=0;i<g.n;i++) {
        sort(adjList[i].begin(), adjList[i].end());
    }
}

// Global best clique
static vector<int> bestClique;
static const vector<unordered_set<int>> *gAdjSetPtr = nullptr;

// Recursive expansion for maximum clique (branch and bound)
static void expand(vector<int> &R, vector<int> &P) {
    // pruning: even if we take all P we cannot beat best
    if ((int)R.size() + (int)P.size() <= (int)bestClique.size()) return;
    while (!P.empty()) {
        int v = P.back(); P.pop_back();
        // new candidate set = vertices in P that are adjacent to v
        vector<int> newP;
        const auto &adjSet = *gAdjSetPtr;
        for (int u : P) {
            if (adjSet[v].find(u) != adjSet[v].end())
                newP.push_back(u);
        }
        R.push_back(v);
        if (newP.empty()) {
            if (R.size() > bestClique.size()) {
                bestClique = R;
            }
        } else {
            expand(R, newP);
        }
        R.pop_back();
        // continue with remaining P (v is removed)
        if ((int)R.size() + (int)P.size() <= (int)bestClique.size()) return;
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    vector<vector<int>> adjList;
    vector<unordered_set<int>> adjSet;
    build_adj(g, adjList, adjSet);
    gAdjSetPtr = &adjSet;

    // Order vertices by decreasing degree (heuristic)
    vector<int> vertices(g.n);
    iota(vertices.begin(), vertices.end(), 0);
    sort(vertices.begin(), vertices.end(),
         [&](int a, int b){ return adjList[a].size() > adjList[b].size(); });

    // Initial greedy clique to have a lower bound
    bestClique.clear();
    for (int v : vertices) {
        bool ok = true;
        for (int u : bestClique) {
            if (adjSet[u].find(v) == adjSet[u].end()) { ok = false; break; }
        }
        if (ok) bestClique.push_back(v);
    }

    // Run exact search with branch and bound
    vector<int> R;
    vector<int> P = vertices;
    expand(R, P);

    // Output result in required format
    sort(bestClique.begin(), bestClique.end());
    cout << "[";
    for (size_t i = 0; i < bestClique.size(); ++i) {
        if (i) cout << ", ";
        cout << bestClique[i];
    }
    cout << "]\n";
    return 0;
}
