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

// Function to check if a set of nodes forms a clique
bool isClique(const vector<vector<int>>& adj, const vector<int>& clique) {
    for (size_t i = 0; i < clique.size(); ++i) {
        for (size_t j = i + 1; j < clique.size(); ++j) {
            bool connected = false;
            for (int neighbor : adj[clique[i]]) {
                if (neighbor == clique[j]) {
                    connected = true;
                    break;
                }
            }
            if (!connected) {
                return false;
            }
        }
    }
    return true;
}

// Function to find a maximum clique using a more efficient approach
vector<int> findMaxClique(const vector<vector<int>>& adj) {
    vector<int> maxClique;
    
    // Start with all nodes as a candidate
    vector<int> candidate(adj.size());
    for (int i = 0; i < adj.size(); ++i) {
        candidate[i] = i;
    }
    
    // Iteratively refine the candidate set
    while (true) {
        // Check if the candidate set is a clique
        if (isClique(adj, candidate)) {
            if (candidate.size() > maxClique.size()) {
                maxClique = candidate;
            }
            break;
        }
        
        // If not a clique, remove one node and try again
        if (candidate.empty()) break;
        candidate.pop_back();
    }
    
    return maxClique;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    
    // Convert adjacency list to list of neighbors (without weights)
    vector<vector<int>> neighbors(g.n);
    for (int u = 0; u < g.n; ++u) {
        for (const auto& pair : adj[u]) {
            neighbors[u].push_back(pair.first);
        }
    }
    
    // Find maximum clique
    vector<int> maxClique = findMaxClique(neighbors);
    
    // Output the result
    cout << "[";
    for (size_t i = 0; i < maxClique.size(); ++i) {
        cout << maxClique[i];
        if (i != maxClique.size() - 1) {
            cout << ", ";
        }
    }
    cout << "]\n";
    
    return 0;
}
