"""Compile and run model-written C against a tiny graph I/O library.

This is the C tool backend for the language/library ablation. The model gets a
``graph.txt`` file, ``graph_io.h`` and ``gcc``; it must implement graph
algorithms itself. It does not get NetworkX or Python.

The harness/prompt/orchestration remains Python; only the model-facing tool is
C. Rewriting the whole agent loop in C would add no scientific signal and would
remove the model API/JSON layer this project depends on.
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .sandbox import SandboxLimits, SandboxResult

GRAPH_IO_H = r"""
#ifndef GRAPH_IO_H
#define GRAPH_IO_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    int n;          /* number of nodes */
    int m;          /* number of edges */
    int max_id;     /* largest node id */
    int *eu;
    int *ev;
    int *ew;
} Graph;

Graph load_graph(void);
/* All node ids of the graph (arbitrary integers, NOT 0..n-1), including isolated
   nodes that appear in no edge. Returns the count; *ids is malloc'ed. */
int load_node_ids(int **ids);
const char *get_param(const char *key);
void free_graph(Graph *g);
#endif
"""

GRAPH_IO_C = r"""
#include "graph_io.h"

Graph load_graph(void) {
    Graph g = {0, 0, -1, NULL, NULL, NULL};
    FILE *f = fopen("graph.txt", "r");
    if (!f) { perror("graph.txt"); exit(2); }
    int n = 0, m = 0;
    if (fscanf(f, "%d %d", &n, &m) != 2) { exit(2); }
    g.m = m;
    g.n = n;
    g.eu = malloc(sizeof(int) * (m > 0 ? m : 1));
    g.ev = malloc(sizeof(int) * (m > 0 ? m : 1));
    g.ew = malloc(sizeof(int) * (m > 0 ? m : 1));
    for (int i = 0; i < m; i++) {
        if (fscanf(f, "%d %d %d", &g.eu[i], &g.ev[i], &g.ew[i]) != 3) { exit(2); }
        if (g.eu[i] > g.max_id) g.max_id = g.eu[i];
        if (g.ev[i] > g.max_id) g.max_id = g.ev[i];
    }
    fclose(f);
    /* isolated nodes appear in no edge: take max_id over nodes.txt as well */
    FILE *fn = fopen("nodes.txt", "r");
    int k = 0;
    if (fn && fscanf(fn, "%d", &k) == 1) {
        for (int i = 0, v; i < k && fscanf(fn, "%d", &v) == 1; i++) if (v > g.max_id) g.max_id = v;
    }
    if (fn) fclose(fn);
    return g;
}

int load_node_ids(int **ids) {
    FILE *f = fopen("nodes.txt", "r");
    int n = 0;
    if (!f || fscanf(f, "%d", &n) != 1) { if (f) fclose(f); *ids = NULL; return 0; }
    *ids = malloc(sizeof(int) * (n > 0 ? n : 1));
    for (int i = 0; i < n; i++) if (fscanf(f, "%d", &(*ids)[i]) != 1) { n = i; break; }
    fclose(f);
    return n;
}

const char *get_param(const char *key) {
    static char value[512];
    FILE *f = fopen("params.txt", "r");
    if (!f) return "";
    char k[128], v[512];
    while (fscanf(f, "%127s %511s", k, v) == 2) {
        if (strcmp(k, key) == 0) { strcpy(value, v); fclose(f); return value; }
    }
    fclose(f);
    return "";
}

void free_graph(Graph *g) {
    free(g->eu); free(g->ev); free(g->ew);
    g->eu = g->ev = g->ew = NULL;
}
"""


GRAPH_ALGOS_H = r"""
#ifndef GRAPH_ALGOS_H
#define GRAPH_ALGOS_H
#include "graph_io.h"

int ga_components(const Graph *g, int *comp);
int ga_has_cycle(const Graph *g);
int ga_diameter(const Graph *g);
int ga_max_clique(const Graph *g, int *out, int cap);
int ga_max_independent_set(const Graph *g, int *out, int cap);
int ga_min_vertex_cover(const Graph *g, int *out, int cap);
/* Shortest path (fewest edges) from s to t: writes the node ids s..t into out, returns the
   number of nodes on the path, or -1 if t is unreachable. */
int ga_shortest_path(const Graph *g, int s, int t, int *out, int cap);
/* A diameter witness: writes the node ids of one longest shortest path into out and returns the
   number of nodes on it (diameter = return value - 1); -1 if the graph is disconnected. */
int ga_diameter_path(const Graph *g, int *out, int cap);
/* One cycle: writes its node ids in visiting order into out (the edge from the last node back to
   the first is implied) and returns the number of nodes; 0 if the graph has no cycle. */
int ga_find_cycle(const Graph *g, int *out, int cap);
#endif
"""

GRAPH_ALGOS_C = r"""
#include "graph_algos.h"
#include <stdlib.h>
#include <string.h>

/* present[i] = 1 if i is a real node id (from nodes.txt; all ids if the file is missing). */
static char *present_mask(int n) {
    char *pr = calloc(n > 0 ? n : 1, 1);
    FILE *f = fopen("nodes.txt", "r");
    int k = 0;
    if (!f || fscanf(f, "%d", &k) != 1) { if (f) fclose(f); memset(pr, 1, n > 0 ? n : 1); return pr; }
    for (int i = 0, v; i < k && fscanf(f, "%d", &v) == 1; i++) if (v >= 0 && v < n) pr[v] = 1;
    fclose(f);
    return pr;
}

static char *matrix(const Graph *g, int n, int complement) {
    char *A = calloc((size_t)n * n, 1);
    if (!A) return NULL;
    if (!complement) {
        for (int i = 0; i < g->m; i++) {
            int u = g->eu[i], v = g->ev[i];
            if (u >= 0 && v >= 0 && u < n && v < n) { A[u*n+v] = 1; A[v*n+u] = 1; }
        }
    } else {
        for (int u = 0; u < n; u++)
            for (int v = u + 1; v < n; v++)
                if (!A[u*n+v]) { A[u*n+v] = 1; A[v*n+u] = 1; }
        /* fill complement properly from edges */
        char *pr = present_mask(n);
        for (int u = 0; u < n; u++) for (int v = 0; v < n; v++) A[u*n+v] = (pr[u] && pr[v]) ? 1 : 0;
        for (int u = 0; u < n; u++) A[u*n+u] = 0;
        free(pr);
        for (int i = 0; i < g->m; i++) {
            int u = g->eu[i], v = g->ev[i];
            if (u >= 0 && v >= 0 && u < n && v < n) { A[u*n+v] = 0; A[v*n+u] = 0; }
        }
    }
    return A;
}

int ga_components(const Graph *g, int *comp) {
    int n = g->max_id + 1;
    char *A = matrix(g, n, 0);
    int *q = malloc(sizeof(int) * n);
    char *pr = present_mask(n);
    for (int i = 0; i < n; i++) comp[i] = -1;
    int c = 0;
    for (int s = 0; s < n; s++) {
        if (comp[s] != -1 || !pr[s]) continue;
        int head = 0, tail = 0;
        q[tail++] = s; comp[s] = c;
        while (head < tail) {
            int u = q[head++];
            for (int v = 0; v < n; v++) if (A[u*n+v] && comp[v] == -1) { comp[v] = c; q[tail++] = v; }
        }
        c++;
    }
    free(q); free(A); free(pr);
    return c;
}

static int uf_find(int *p, int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }

int ga_has_cycle(const Graph *g) {
    int n = g->max_id + 1;
    int *p = malloc(sizeof(int) * n);
    for (int i = 0; i < n; i++) p[i] = i;
    for (int i = 0; i < g->m; i++) {
        int u = g->eu[i], v = g->ev[i];
        if (u == v) { free(p); return 1; }
        int a = uf_find(p, u), b = uf_find(p, v);
        if (a == b) { free(p); return 1; }
        p[a] = b;
    }
    free(p);
    return 0;
}

int ga_diameter(const Graph *g) {
    int n = g->max_id + 1;
    char *A = matrix(g, n, 0);
    int *dist = malloc(sizeof(int) * n), *q = malloc(sizeof(int) * n);
    char *pr = present_mask(n);
    int best = 0;
    for (int s = 0; s < n; s++) {
        if (!pr[s]) continue;
        for (int i = 0; i < n; i++) dist[i] = -1;
        int head = 0, tail = 0;
        q[tail++] = s; dist[s] = 0;
        while (head < tail) {
            int u = q[head++];
            for (int v = 0; v < n; v++) if (A[u*n+v] && dist[v] == -1) {
                dist[v] = dist[u] + 1; q[tail++] = v;
            }
        }
        for (int i = 0; i < n; i++) {
            if (!pr[i]) continue;
            if (dist[i] < 0) { free(dist); free(q); free(A); free(pr); return -1; }
            if (dist[i] > best) best = dist[i];
        }
    }
    free(dist); free(q); free(A); free(pr);
    return best;
}

static void bk(const char *A, int n, int *R, int r, int *P, int p, int *X, int x,
               int *best, int *bestn) {
    if (p == 0 && x == 0) {
        if (r > *bestn) { *bestn = r; memcpy(best, R, sizeof(int) * r); }
        return;
    }
    int pivot = -1, bestdeg = -1;
    for (int i = 0; i < p + x; i++) {
        int u = (i < p) ? P[i] : X[i - p];
        int deg = 0;
        for (int j = 0; j < p; j++) if (A[u*n+P[j]]) deg++;
        if (deg > bestdeg) { bestdeg = deg; pivot = u; }
    }
    int *cand = malloc(sizeof(int) * (p > 0 ? p : 1));
    int nc = 0;
    for (int i = 0; i < p; i++) if (pivot < 0 || !A[pivot*n+P[i]]) cand[nc++] = P[i];
    for (int i = 0; i < nc; i++) {
        int v = cand[i];
        R[r] = v;
        int *np = malloc(sizeof(int) * (p > 0 ? p : 1));
        int *nx = malloc(sizeof(int) * (p > 0 ? p : 1));
        int npi = 0, nxi = 0;
        for (int j = 0; j < p; j++) if (A[v*n+P[j]]) np[npi++] = P[j];
        for (int j = 0; j < x; j++) if (A[v*n+X[j]]) nx[nxi++] = X[j];
        bk(A, n, R, r + 1, np, npi, nx, nxi, best, bestn);
        free(np); free(nx);
        int pos = -1;
        for (int j = 0; j < p; j++) if (P[j] == v) { pos = j; break; }
        if (pos >= 0) { for (int j = pos; j < p - 1; j++) P[j] = P[j + 1]; p--; }
        X[x++] = v;
    }
    free(cand);
}

static int clique_of(const char *A, int n, int *out, int cap) {
    int *R = malloc(sizeof(int) * n), *P = malloc(sizeof(int) * n), *X = malloc(sizeof(int) * n);
    char *pr = present_mask(n);
    int np0 = 0;
    for (int i = 0; i < n; i++) if (pr[i]) P[np0++] = i;
    free(pr);
    int bestn = 0, *best = malloc(sizeof(int) * n);
    bk(A, n, R, 0, P, np0, X, 0, best, &bestn);
    int k = bestn < cap ? bestn : cap;
    memcpy(out, best, sizeof(int) * k);
    free(R); free(P); free(X); free(best);
    return bestn;
}

int ga_max_clique(const Graph *g, int *out, int cap) {
    int n = g->max_id + 1;
    char *A = matrix(g, n, 0);
    int k = clique_of(A, n, out, cap);
    free(A);
    return k;
}

int ga_max_independent_set(const Graph *g, int *out, int cap) {
    int n = g->max_id + 1;
    char *A = matrix(g, n, 1);
    int k = clique_of(A, n, out, cap);
    free(A);
    return k;
}

int ga_min_vertex_cover(const Graph *g, int *out, int cap) {
    int n = g->max_id + 1;
    char *A = matrix(g, n, 1);
    int *is = malloc(sizeof(int) * n);
    int k = clique_of(A, n, is, n);
    char *in_is = calloc(n, 1), *pr = present_mask(n);
    for (int i = 0; i < k; i++) in_is[is[i]] = 1;
    int c = 0, total = 0;
    for (int v = 0; v < n; v++) if (pr[v]) { total++; if (!in_is[v] && c < cap) out[c++] = v; }
    free(in_is); free(is); free(A); free(pr);
    return total - k;
}
/* adjacency lists (CSR) over ids 0..max_id, for the BFS-based functions */
static void csr(const Graph *g, int n, int **off, int **adj) {
    int *deg = calloc(n + 1, sizeof(int));
    for (int i = 0; i < g->m; i++) {
        int u = g->eu[i], v = g->ev[i];
        if (u < 0 || v < 0 || u >= n || v >= n || u == v) continue;
        deg[u]++; deg[v]++;
    }
    *off = malloc(sizeof(int) * (n + 1)); (*off)[0] = 0;
    for (int i = 0; i < n; i++) (*off)[i + 1] = (*off)[i] + deg[i];
    *adj = malloc(sizeof(int) * ((*off)[n] > 0 ? (*off)[n] : 1));
    for (int i = 0; i < n; i++) deg[i] = (*off)[i];
    for (int i = 0; i < g->m; i++) {
        int u = g->eu[i], v = g->ev[i];
        if (u < 0 || v < 0 || u >= n || v >= n || u == v) continue;
        (*adj)[deg[u]++] = v; (*adj)[deg[v]++] = u;
    }
    free(deg);
}

/* BFS from s; fills dist (-1 = unreached) and par; returns the farthest reached node. */
static int bfs(int n, const int *off, const int *adj, int s, int *dist, int *par, int *q) {
    for (int i = 0; i < n; i++) { dist[i] = -1; par[i] = -1; }
    int head = 0, tail = 0, far = s;
    q[tail++] = s; dist[s] = 0;
    while (head < tail) {
        int u = q[head++];
        if (dist[u] > dist[far]) far = u;
        for (int j = off[u]; j < off[u + 1]; j++) {
            int v = adj[j];
            if (dist[v] == -1) { dist[v] = dist[u] + 1; par[v] = u; q[tail++] = v; }
        }
    }
    return far;
}

static int path_to(const int *par, int s, int t, int *out, int cap) {
    int len = 0;
    for (int v = t; v != -1; v = par[v]) len++;
    int i = len - 1;
    for (int v = t; v != -1; v = par[v], i--) if (i < cap) out[i] = v;
    (void)s;
    return len;
}

int ga_shortest_path(const Graph *g, int s, int t, int *out, int cap) {
    int n = g->max_id + 1;
    if (s < 0 || t < 0 || s >= n || t >= n) return -1;
    int *off, *adj; csr(g, n, &off, &adj);
    int *dist = malloc(sizeof(int) * n), *par = malloc(sizeof(int) * n), *q = malloc(sizeof(int) * n);
    bfs(n, off, adj, s, dist, par, q);
    int len = dist[t] < 0 ? -1 : path_to(par, s, t, out, cap);
    free(off); free(adj); free(dist); free(par); free(q);
    return len;
}

int ga_diameter_path(const Graph *g, int *out, int cap) {
    int n = g->max_id + 1;
    int *off, *adj; csr(g, n, &off, &adj);
    int *dist = malloc(sizeof(int) * n), *par = malloc(sizeof(int) * n), *q = malloc(sizeof(int) * n);
    char *pr = present_mask(n);
    int best = -1, bs = -1, bt = -1, ok = 1;
    for (int s = 0; s < n && ok; s++) {
        if (!pr[s]) continue;
        int far = bfs(n, off, adj, s, dist, par, q);
        for (int i = 0; i < n; i++) if (pr[i] && dist[i] < 0) { ok = 0; break; }
        if (ok && dist[far] > best) { best = dist[far]; bs = s; bt = far; }
    }
    int len = -1;
    if (ok && bs >= 0) { bfs(n, off, adj, bs, dist, par, q); len = path_to(par, bs, bt, out, cap); }
    free(off); free(adj); free(dist); free(par); free(q); free(pr);
    return len;
}
int ga_find_cycle(const Graph *g, int *out, int cap) {
    int n = g->max_id + 1;
    int *p = malloc(sizeof(int) * n);
    for (int i = 0; i < n; i++) p[i] = i;
    Graph f = {0, 0, g->max_id, malloc(sizeof(int) * (g->m > 0 ? g->m : 1)),
               malloc(sizeof(int) * (g->m > 0 ? g->m : 1)), NULL};
    int cu = -1, cv = -1;
    for (int i = 0; i < g->m; i++) {
        int u = g->eu[i], v = g->ev[i];
        if (u < 0 || v < 0 || u >= n || v >= n || u == v) continue;
        int a = uf_find(p, u), b = uf_find(p, v);
        if (a == b) {
            /* skip a repeated edge: it closes no simple cycle of length >= 3 */
            int dup = 0;
            for (int j = 0; j < f.m; j++)
                if ((f.eu[j] == u && f.ev[j] == v) || (f.eu[j] == v && f.ev[j] == u)) { dup = 1; break; }
            if (dup) continue;
            cu = u; cv = v; break;
        }
        p[a] = b; f.eu[f.m] = u; f.ev[f.m] = v; f.m++;
    }
    int len = 0;
    if (cu >= 0) {   /* cycle = forest path cu..cv, closed by the edge (cv, cu) */
        int *off, *adj; csr(&f, n, &off, &adj);
        int *dist = malloc(sizeof(int) * n), *par = malloc(sizeof(int) * n), *q = malloc(sizeof(int) * n);
        bfs(n, off, adj, cu, dist, par, q);
        len = path_to(par, cu, cv, out, cap);
        free(off); free(adj); free(dist); free(par); free(q);
    }
    free(p); free(f.eu); free(f.ev);
    return len;
}
"""

LIMIT_RUNNER = r"""
import os, resource, sys
resource.setrlimit(resource.RLIMIT_CPU, ({cpu}, {cpu} + 1))
resource.setrlimit(resource.RLIMIT_AS, ({mem},) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, ({fsize},) * 2)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.execv("./solution", ["./solution"])
"""


class CSandbox:
    def __init__(self, record: dict, limits: SandboxLimits | None = None,
                 workdir: str | Path | None = None, library: bool = False):
        self.record = record
        self.limits = limits or SandboxLimits()
        self._owns_dir = workdir is None
        if workdir:
            self.workdir = Path(workdir)
        else:
            base = os.environ.get("GRAPH_HARNESS_SANDBOX_DIR")
            if base:
                Path(base).mkdir(parents=True, exist_ok=True)
            self.workdir = Path(tempfile.mkdtemp(prefix="gh-c-sandbox-", dir=base))
        self.workdir.mkdir(parents=True, exist_ok=True)
        (self.workdir / "graph_io.h").write_text(GRAPH_IO_H)
        (self.workdir / "graph_io.c").write_text(GRAPH_IO_C)
        self.library = library
        if library:
            (self.workdir / "graph_algos.h").write_text(GRAPH_ALGOS_H)
            (self.workdir / "graph_algos.c").write_text(GRAPH_ALGOS_C)
        (self.workdir / "_run_limits.py").write_text(LIMIT_RUNNER.format(
            cpu=self.limits.cpu_seconds,
            mem=self.limits.memory_mb * 1024 * 1024,
            fsize=self.limits.max_output_bytes * 4,
        ))
        self._write_task()
        self._closed = False

    def _write_task(self):
        g = self.record["graph"]
        nodes = g["nodes"]
        if any(not isinstance(v, int) for v in nodes):
            raise ValueError("C backend currently requires integer node ids")
        edges = g["edges"]
        weights = {}
        for u, v, d in g.get("edge_attrs", []):
            if "weight" in d:
                weights[(u, v)] = int(d["weight"])
                weights[(v, u)] = int(d["weight"])
        lines = [f"{len(nodes)} {len(edges)}"]
        for u, v in edges:
            lines.append(f"{u} {v} {weights.get((u, v), 1)}")
        (self.workdir / "graph.txt").write_text("\n".join(lines) + "\n")
        # every node id, including isolated ones (ids are arbitrary, not 0..n-1)
        (self.workdir / "nodes.txt").write_text(f"{len(nodes)}\n" + " ".join(str(v) for v in nodes) + "\n")
        params = self.record.get("params") or {}
        lines = []
        for k, v in params.items():
            if isinstance(v, (int, str)):
                lines.append(f"{k} {v}")
        (self.workdir / "params.txt").write_text("\n".join(lines) + "\n")

    def run(self, code: str) -> SandboxResult:
        if self._closed:
            raise RuntimeError("sandbox is closed")
        (self.workdir / "solution.c").write_text(code, encoding="utf-8")
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "HOME": str(self.workdir), "TMPDIR": str(self.workdir),
               "LANG": "C.UTF-8"}
        started = time.perf_counter()
        try:
            sources = ["solution.c", "graph_io.c"] + (["graph_algos.c"] if self.library else [])
            compile_proc = subprocess.run(
                ["gcc", "-O2", "-std=c11", "-o", "solution", *sources, "-lm"],
                cwd=self.workdir, env=env, stdin=subprocess.DEVNULL,
                capture_output=True, text=True, timeout=20,
            )
        except subprocess.TimeoutExpired:
            return SandboxResult(False, "", "gcc compile timed out", None,
                                 time.perf_counter() - started, timed_out=True)
        if compile_proc.returncode != 0:
            return SandboxResult(False, compile_proc.stdout, compile_proc.stderr,
                                 compile_proc.returncode, time.perf_counter() - started)
        out_path = self.workdir / "_stdout.txt"
        err_path = self.workdir / "_stderr.txt"
        timed_out = False
        with open(out_path, "wb") as out, open(err_path, "wb") as err:
            proc = subprocess.Popen(
                [sys.executable, str(self.workdir / "_run_limits.py")],
                cwd=self.workdir, env=env, stdin=subprocess.DEVNULL,
                stdout=out, stderr=err, start_new_session=True,
            )
            try:
                rc = proc.wait(timeout=self.limits.timeout_s)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    proc.kill()
                proc.wait(timeout=5)
                rc = proc.returncode
        stdout = out_path.read_text(errors="replace")[:self.limits.max_output_bytes]
        stderr = err_path.read_text(errors="replace")[:self.limits.max_output_bytes]
        return SandboxResult(rc == 0 and not timed_out, stdout, stderr, rc,
                             time.perf_counter() - started, timed_out=timed_out,
                             truncated=out_path.stat().st_size > self.limits.max_output_bytes)

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._owns_dir:
            shutil.rmtree(self.workdir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()
