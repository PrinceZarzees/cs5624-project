// ---------------------------------------------------------------------------
// Maximum Clique solver (exact) using Bron–Kerbosch with pivot and pruning.
// Works for modest sized graphs (up to ~100 nodes comfortably).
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

// adjacency bitsets
struct BitGraph {
    int n;
    int W; // words
    vector<vector<uint64_t>> adj; // adj[i][word]
    BitGraph(int n_=0): n(n_) {
        W = (n + 63) >> 6;
        adj.assign(n, vector<uint64_t>(W, 0));
    }
    void add_edge(int u, int v) {
        adj[u][v>>6] |= 1ULL << (v & 63);
        adj[v][u>>6] |= 1ULL << (u & 63);
    }
};

int n;
BitGraph bg;
vector<int> bestClique;

inline int bitcount(const vector<uint64_t>& bs) {
    int c = 0;
    for (uint64_t w : bs) c += __builtin_popcountll(w);
    return c;
}

inline bool test_bit(const vector<uint64_t>& bs, int v) {
    return (bs[v>>6] >> (v&63)) & 1ULL;
}

inline void set_bit(vector<uint64_t>& bs, int v) {
    bs[v>>6] |= 1ULL << (v&63);
}
inline void clear_bit(vector<uint64_t>& bs, int v) {
    bs[v>>6] &= ~(1ULL << (v&63));
}

// copy and intersect
inline vector<uint64_t> intersect(const vector<uint64_t>& a, const vector<uint64_t>& b) {
    vector<uint64_t> res(a.size());
    for (size_t i=0;i<a.size();++i) res[i]=a[i]&b[i];
    return res;
}
inline vector<uint64_t> setminus(const vector<uint64_t>& a, const vector<uint64_t>& b) {
    vector<uint64_t> res(a.size());
    for (size_t i=0;i<a.size();++i) res[i]=a[i]&~b[i];
    return res;
}

// get any vertex from bitset (least)
inline int any_vertex(const vector<uint64_t>& bs) {
    for (size_t wi=0; wi<bs.size(); ++wi) {
        uint64_t w = bs[wi];
        if (w) {
            int bit = __builtin_ctzll(w);
            return int(wi*64 + bit);
        }
    }
    return -1;
}

// recursive Bron–Kerbosch with pivot
void bronk(vector<uint64_t>& Rbits, vector<uint64_t>& Pbits, vector<uint64_t>& Xbits,
           vector<int>& Rvec) {
    int pc = bitcount(Pbits);
    int xc = bitcount(Xbits);
    if (pc==0 && xc==0) { // maximal
        if ((int)Rvec.size() > (int)bestClique.size())
            bestClique = Rvec;
        return;
    }
    // pruning
    if ((int)Rvec.size() + pc <= (int)bestClique.size()) return;
    // choose pivot u from P ∪ X maximizing |P ∩ N(u)|
    vector<uint64_t> unionPX = Pbits;
    for (size_t i=0;i<unionPX.size();++i) unionPX[i] |= Xbits[i];
    int best_u = -1;
    int best_deg = -1;
    // iterate over vertices in unionPX
    for (size_t wi=0; wi<unionPX.size(); ++wi) {
        uint64_t w = unionPX[wi];
        while (w) {
            int v = __builtin_ctzll(w);
            int u = int(wi*64 + v);
            // degree = |P ∩ N(u)|
            int deg = 0;
            for (size_t k=0;k<Pbits.size();++k) deg += __builtin_popcountll(Pbits[k] & bg.adj[u][k]);
            if (deg > best_deg) {
                best_deg = deg;
                best_u = u;
            }
            w &= w-1;
        }
    }
    // candidates = P \ N(best_u)
    vector<uint64_t> cand = Pbits;
    if (best_u!=-1) {
        for (size_t i=0;i<cand.size();++i) cand[i] &= ~bg.adj[best_u][i];
    }
    // iterate over candidates
    while (true) {
        int v = any_vertex(cand);
        if (v==-1) break;
        // add v to R
        Rvec.push_back(v);
        // new sets
        vector<uint64_t> newR = Rbits; // unused
        vector<uint64_t> newP = intersect(Pbits, bg.adj[v]);
        vector<uint64_t> newX = intersect(Xbits, bg.adj[v]);
        bronk(newR, newP, newX, Rvec);
        // backtrack
        Rvec.pop_back();
        // move v from P to X
        clear_bit(Pbits, v);
        set_bit(Xbits, v);
        // remove v from cand
        clear_bit(cand, v);
        // pruning again
        if ((int)Rvec.size() + bitcount(Pbits) <= (int)bestClique.size()) return;
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    n = g.n;
    bg = BitGraph(n);
    for (auto &e : g.edges) {
        bg.add_edge(e.u, e.v);
    }
    // initial sets
    vector<uint64_t> Rbits(bg.W, 0), Pbits(bg.W, 0), Xbits(bg.W, 0);
    for (int v=0; v<n; ++v) set_bit(Pbits, v);
    vector<int> Rvec;
    bronk(Rbits, Pbits, Xbits, Rvec);
    sort(bestClique.begin(), bestClique.end());
    cout << "[";
    for (size_t i=0;i<bestClique.size();++i){
        if (i) cout << ", ";
        cout << bestClique[i];
    }
    cout << "]\n";
    return 0;
}
