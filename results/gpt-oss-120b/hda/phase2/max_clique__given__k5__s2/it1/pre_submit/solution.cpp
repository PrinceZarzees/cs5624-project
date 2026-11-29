// ---------------------------------------------------------------------------
// Maximum Clique (exact for small graphs, greedy heuristic for large)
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

// ---------------------------------------------------------------------------
// Bitset adjacency for exact algorithm
// ---------------------------------------------------------------------------
struct BitGraph {
    int n, W;
    vector<vector<uint64_t>> adj;
    BitGraph(int n_ = 0) : n(n_) {
        W = (n + 63) >> 6;
        adj.assign(n, vector<uint64_t>(W, 0));
    }
    void add_edge(int u, int v) {
        adj[u][v >> 6] |= 1ULL << (v & 63);
        adj[v][u >> 6] |= 1ULL << (u & 63);
    }
};

int n;
BitGraph bg;
vector<int> bestClique;

// helpers -----------------------------------------------------------------
inline int bitcnt(const vector<uint64_t> &bs) {
    int c = 0;
    for (uint64_t w : bs) c += __builtin_popcountll(w);
    return c;
}
inline void set_bit(vector<uint64_t> &bs, int v) { bs[v >> 6] |= 1ULL << (v & 63); }
inline void clear_bit(vector<uint64_t> &bs, int v) { bs[v >> 6] &= ~(1ULL << (v & 63)); }
inline vector<uint64_t> intersect(const vector<uint64_t> &a,
                                   const vector<uint64_t> &b) {
    vector<uint64_t> r(a.size());
    for (size_t i = 0; i < a.size(); ++i) r[i] = a[i] & b[i];
    return r;
}
inline int any_vertex(const vector<uint64_t> &bs) {
    for (size_t i = 0; i < bs.size(); ++i)
        if (bs[i]) {
            int bit = __builtin_ctzll(bs[i]);
            return int(i * 64 + bit);
        }
    return -1;
}

// ---------------------------------------------------------------------------
// Exact Bron–Kerbosch with pivot, using bitsets
// ---------------------------------------------------------------------------
void bronk(vector<uint64_t> &P, vector<uint64_t> &X, vector<int> &R) {
    if (bitcnt(P) == 0 && bitcnt(X) == 0) {
        if (R.size() > bestClique.size()) bestClique = R;
        return;
    }
    if ((int)R.size() + bitcnt(P) <= (int)bestClique.size()) return;

    // choose pivot u from P ∪ X with max degree inside P
    vector<uint64_t> unionPX = P;
    for (size_t i = 0; i < unionPX.size(); ++i) unionPX[i] |= X[i];
    int piv = -1, maxdeg = -1;
    for (size_t wi = 0; wi < unionPX.size(); ++wi) {
        uint64_t w = unionPX[wi];
        while (w) {
            int v = __builtin_ctzll(w);
            int u = int(wi * 64 + v);
            int deg = 0;
            for (size_t k = 0; k < P.size(); ++k)
                deg += __builtin_popcountll(P[k] & bg.adj[u][k]);
            if (deg > maxdeg) {
                maxdeg = deg;
                piv = u;
            }
            w &= w - 1;
        }
    }

    // candidates = P \\ N(piv)
    vector<uint64_t> cand = P;
    if (piv != -1)
        for (size_t i = 0; i < cand.size(); ++i) cand[i] &= ~bg.adj[piv][i];

    while (true) {
        int v = any_vertex(cand);
        if (v == -1) break;
        R.push_back(v);
        vector<uint64_t> newP = intersect(P, bg.adj[v]);
        vector<uint64_t> newX = intersect(X, bg.adj[v]);
        bronk(newP, newX, R);
        R.pop_back();
        clear_bit(P, v);
        set_bit(X, v);
        clear_bit(cand, v);
        if ((int)R.size() + bitcnt(P) <= (int)bestClique.size()) return;
    }
}

// ---------------------------------------------------------------------------
// Greedy heuristic for large graphs
// ---------------------------------------------------------------------------
vector<int> greedy_clique(const vector<vector<int>> &adjList) {
    int N = adjList.size();
    vector<int> deg(N);
    for (int i = 0; i < N; ++i) deg[i] = adjList[i].size();
    vector<int> order(N);
    iota(order.begin(), order.end(), 0);
    sort(order.begin(), order.end(),
         [&](int a, int b) { return deg[a] > deg[b]; });

    vector<int> clique;
    for (int v : order) {
        bool ok = true;
        for (int u : clique)
            if (!binary_search(adjList[u].begin(), adjList[u].end(), v)) {
                ok = false;
                break;
            }
        if (ok) clique.push_back(v);
    }
    return clique;
}

// ---------------------------------------------------------------------------
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    n = g.n;

    // adjacency list (sorted) for heuristic
    vector<vector<int>> adjList(n);
    for (auto &e : g.edges) {
        adjList[e.u].push_back(e.v);
        adjList[e.v].push_back(e.u);
    }
    for (int i = 0; i < n; ++i) {
        sort(adjList[i].begin(), adjList[i].end());
        adjList[i].erase(unique(adjList[i].begin(), adjList[i].end()),
                         adjList[i].end());
    }

    if (n <= 55) { // exact search
        bg = BitGraph(n);
        for (auto &e : g.edges) bg.add_edge(e.u, e.v);
        vector<uint64_t> P(bg.W, 0), X(bg.W, 0);
        for (int v = 0; v < n; ++v) set_bit(P, v);
        vector<int> R;
        bronk(P, X, R);
    } else { // heuristic
        bestClique = greedy_clique(adjList);
    }

    sort(bestClique.begin(), bestClique.end());
    cout << "[";
    for (size_t i = 0; i < bestClique.size(); ++i) {
        if (i) cout << ", ";
        cout << bestClique[i];
    }
    cout << "]\n";
    return 0;
}
