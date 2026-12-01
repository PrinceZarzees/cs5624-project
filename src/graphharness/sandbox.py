"""Run model-written Python for one graph problem in a resource-limited process.

The sandbox is deliberately small: each call starts a fresh Python process in a
temporary working directory that contains

* ``graph.json`` with ``{"graph": ..., "params": ...}`` (never the answer), and
* a preamble that defines ``G`` (a networkx graph), ``params`` and ``nodes``.

Calls do not share Python state, but files written in the working directory do
persist between calls, which is enough for most multi-step solutions.

Isolation is process-level: a separate working directory, a clean environment,
CPU/address-space/output limits and a hard wall-clock timeout.  This is meant to
protect an experiment from runaway model code, not to run untrusted code from an
adversary.  Do not point it at code you would not run yourself.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import warnings
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SandboxLimits:
    """Resource limits for one code execution."""

    timeout_s: float = 30.0
    cpu_seconds: int = 30
    memory_mb: int = 2048
    max_output_bytes: int = 16_000

    def __post_init__(self):
        if self.timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        if self.cpu_seconds <= 0:
            raise ValueError("cpu_seconds must be positive")
        if self.memory_mb < 128:
            raise ValueError("memory_mb must be at least 128")
        if self.max_output_bytes < 256:
            raise ValueError("max_output_bytes must be at least 256")


@dataclass
class SandboxResult:
    ok: bool
    stdout: str
    stderr: str
    returncode: int | None
    duration_s: float
    timed_out: bool = False
    truncated: bool = False
    network_isolated: bool | None = None

    def observation(self, max_chars: int = 12_000) -> str:
        """A compact message to send back to the model."""
        if self.timed_out:
            text = (
                f"The code timed out after {self.duration_s:.1f}s and was killed. "
                "Use a simpler or more efficient algorithm; do not rerun the same code."
            )
        elif self.ok:
            text = f"The code finished successfully ({self.duration_s:.2f}s)."
        else:
            text = (
                f"The code failed with exit code {self.returncode} "
                f"({self.duration_s:.2f}s)."
            )
        if self.stdout:
            text += f"\n\nstdout:\n{self.stdout}"
        else:
            text += "\n\nstdout: (empty)"
        if self.stderr:
            text += f"\n\nstderr:\n{self.stderr}"
        if self.truncated:
            text += "\n\n(output was truncated)"
        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n(output truncated by the harness)"
        return text



# --- network isolation ---------------------------------------------------
# Model-written code runs inside a private, empty network namespace
# (``unshare -rn``: an unprivileged user namespace plus a network namespace
# with no interfaces), so it cannot reach the internet or local services.
# Control with GRAPH_HARNESS_SANDBOX_NETWORK:
#   "isolate" (default) isolate when the host supports it, otherwise warn once
#                       and run without isolation;
#   "require"           refuse to run code if isolation is unavailable;
#   "allow"             never isolate (old behaviour).
_NET_LOCK = threading.Lock()
_NET_PREFIX: list[str] | None = None


def _probe_network_isolation() -> list[str]:
    exe = shutil.which("unshare")
    if not exe:
        return []
    try:
        ok = subprocess.run([exe, "-rn", "true"], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=10).returncode == 0
    except Exception:
        ok = False
    return [exe, "-rn"] if ok else []


def network_mode() -> str:
    mode = os.environ.get("GRAPH_HARNESS_SANDBOX_NETWORK", "isolate").strip().lower()
    if mode not in {"isolate", "require", "allow"}:
        raise ValueError("GRAPH_HARNESS_SANDBOX_NETWORK must be isolate, require or allow")
    return mode


def network_isolation_prefix() -> list[str]:
    """Command prefix that runs a process without network access ([] if off)."""
    global _NET_PREFIX
    mode = network_mode()
    if mode == "allow":
        return []
    with _NET_LOCK:
        if _NET_PREFIX is None:
            _NET_PREFIX = _probe_network_isolation()
            if not _NET_PREFIX and mode == "isolate":
                warnings.warn("sandbox network isolation (unshare -rn) is unavailable on "
                              "this host; model code will run WITH network access",
                              RuntimeWarning, stacklevel=2)
        prefix = list(_NET_PREFIX)
    if not prefix and mode == "require":
        raise RuntimeError("GRAPH_HARNESS_SANDBOX_NETWORK=require but unshare -rn is unavailable")
    return prefix


def network_isolation_status() -> dict:
    """For run metadata: requested mode and whether isolation is active."""
    mode = network_mode()
    active = bool(network_isolation_prefix()) if mode != "allow" else False
    return {"sandbox_network_mode": mode, "sandbox_network_isolated": active}


_PREAMBLE = """\
# --- injected by graphharness.sandbox ---
import ast as _gh_ast
import json as _gh_json
import networkx as _gh_nx

with open("graph.json", "r", encoding="utf-8") as _gh_f:
    _gh_data = _gh_json.load(_gh_f)

def _gh_load_graph(_g):
    _H = _gh_nx.DiGraph() if _g.get("directed") else _gh_nx.Graph()
    _H.add_nodes_from(_g["nodes"])
    _H.add_edges_from(tuple(e) for e in _g["edges"])
    for _node, _attrs in _g.get("node_attrs", []):
        _H.nodes[_node].update(_attrs)
    for _u, _v, _attrs in _g.get("edge_attrs", []):
        _H.edges[_u, _v].update(_attrs)
    return _H

if _gh_data.get("graphs"):
    graphs = [_gh_load_graph(_g) for _g in _gh_data["graphs"]]
    G1, G2 = graphs[0], graphs[1]
    G = G1
    if "hyperedges" in _gh_data["graphs"][0]:
        hyperedges1 = [list(_e) for _e in _gh_data["graphs"][0]["hyperedges"]]
        hyperedges2 = [list(_e) for _e in _gh_data["graphs"][1]["hyperedges"]]
        hyperedge_names1 = list(_gh_data["graphs"][0].get("hyperedge_names") or [f"e{i}" for i in range(len(hyperedges1))])
        hyperedge_names2 = list(_gh_data["graphs"][1].get("hyperedge_names") or [f"e{i}" for i in range(len(hyperedges2))])
        hyperedge_map1 = dict(zip(hyperedge_names1, hyperedges1))
        hyperedge_map2 = dict(zip(hyperedge_names2, hyperedges2))
        hyperedges = hyperedges1
        hyperedge_names = hyperedge_names1
        hyperedge_map = hyperedge_map1
        G1.graph["hyperedges"] = hyperedges1
        G1.graph["hyperedge_map"] = hyperedge_map1
        G2.graph["hyperedges"] = hyperedges2
        G2.graph["hyperedge_map"] = hyperedge_map2
else:
    G = _gh_load_graph(_gh_data["graph"])
    graphs = [G]
    if "hyperedges" in _gh_data["graph"]:
        hyperedges = [list(_e) for _e in _gh_data["graph"]["hyperedges"]]
        hyperedge_names = list(_gh_data["graph"].get("hyperedge_names") or [f"e{i}" for i in range(len(hyperedges))])
        hyperedge_map = dict(zip(hyperedge_names, hyperedges))
        G.graph["hyperedges"] = hyperedges
        G.graph["hyperedge_map"] = hyperedge_map
params = _gh_data["params"]
nodes = list(G.nodes)
del _gh_data, _gh_f, _gh_load_graph

# Execute user code with notebook-like behaviour: if the last statement is an
# expression, print its repr. Models often write `path` instead of `print(path)`;
# without this the observation is empty and the model tends to guess.
with open("user_code.py", "r", encoding="utf-8") as _gh_f:
    _gh_source = _gh_f.read()
_gh_tree = _gh_ast.parse(_gh_source, filename="user_code.py")
_gh_last = None
if _gh_tree.body and isinstance(_gh_tree.body[-1], _gh_ast.Expr):
    _gh_last = _gh_ast.Expression(_gh_tree.body[-1].value)
    _gh_tree.body = _gh_tree.body[:-1]
exec(compile(_gh_tree, "user_code.py", "exec"), globals())
if _gh_last is not None:
    _gh_value = eval(compile(_gh_last, "user_code.py", "eval"), globals())
    if _gh_value is not None:
        print(repr(_gh_value))
# --- model code has finished ---
"""


def _limited_starter(limits: SandboxLimits) -> str:
    """A tiny wrapper that sets rlimits and then execs the step script.

    Doing this in a wrapper avoids ``preexec_fn`` in the parent, which is not
    safe when the experiment runner uses worker threads.
    """
    return f"""\
import os
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, ({limits.cpu_seconds}, {limits.cpu_seconds + 1}))
resource.setrlimit(resource.RLIMIT_AS, ({limits.memory_mb * 1024 * 1024},) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, ({limits.max_output_bytes * 4},) * 2)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

os.execv(sys.executable, [sys.executable, "-I", "-u", "step.py"])
"""



# --- graph-only NetworkX mode ----------------------------------------------
# `G` is still a networkx graph (neighbours, degrees, edges, subgraphs), but the
# library's algorithm functions are hidden: `import networkx` returns a shim that
# only exposes the graph classes and exceptions, and networkx submodules cannot
# be imported.  This is a guard against convenience, not against an adversary.
_GRAPH_ONLY_BLOCK = """\
import sys as _gh_sys
import types as _gh_types
_gh_shim = _gh_types.ModuleType("networkx")
for _gh_n in ("Graph", "DiGraph", "MultiGraph", "MultiDiGraph", "NetworkXError",
              "NetworkXException", "NodeNotFound", "NetworkXNoPath",
              "NetworkXPointlessConcept", "NetworkXUnfeasible"):
    setattr(_gh_shim, _gh_n, getattr(_gh_nx, _gh_n))
def _gh_disabled(name):
    if name.startswith("__"):
        raise AttributeError(name)
    raise AttributeError(
        "networkx." + name + " is disabled in this sandbox (graph-only mode): only the "
        "graph classes are available; implement the algorithm yourself")
_gh_shim.__getattr__ = _gh_disabled
_gh_shim.__path__ = []  # a package, so submodule imports reach the finder below
for _gh_k in [k for k in _gh_sys.modules if k == "networkx" or k.startswith("networkx.")]:
    del _gh_sys.modules[_gh_k]
_gh_sys.modules["networkx"] = _gh_shim
class _GhBlockNXSub:
    def find_spec(self, name, path=None, target=None):
        if name.startswith("networkx."):
            raise ImportError(name + " is disabled in this sandbox (graph-only mode)")
        return None
_gh_sys.meta_path.insert(0, _GhBlockNXSub())
del _gh_nx, _gh_n, _gh_k, _gh_types, _gh_shim, _gh_disabled
"""

_PREAMBLE_NOLIB = """\
# --- injected by graphharness.sandbox (no NetworkX) ---
import ast as _gh_ast
import json as _gh_json
import sys as _gh_sys

class _GhBlockNX:
    def find_spec(self, name, path=None, target=None):
        if name == "networkx" or name.startswith("networkx."):
            raise ImportError("NetworkX is not available in this sandbox")
        return None

if not any(getattr(f, "__name__", "") == "_GhBlockNX" for f in _gh_sys.meta_path):
    _gh_sys.meta_path.insert(0, _GhBlockNX())

with open("graph.json", "r", encoding="utf-8") as _gh_f:
    _gh_data = _gh_json.load(_gh_f)

def _gh_adj(_g):
    a = {v: [] for v in _g["nodes"]}
    for e in _g["edges"]:
        u, v = e[0], e[1]
        a.setdefault(u, []).append(v)
        a.setdefault(v, []).append(u)
    return a

if _gh_data.get("graphs"):
    adj1 = _gh_adj(_gh_data["graphs"][0]); adj2 = _gh_adj(_gh_data["graphs"][1])
    edge_list1 = [tuple(e[:2]) for e in _gh_data["graphs"][0]["edges"]]
    edge_list2 = [tuple(e[:2]) for e in _gh_data["graphs"][1]["edges"]]
    adj, edge_list = adj1, edge_list1
    if "hyperedges" in _gh_data["graphs"][0]:
        hyperedges1 = [list(_e) for _e in _gh_data["graphs"][0]["hyperedges"]]
        hyperedges2 = [list(_e) for _e in _gh_data["graphs"][1]["hyperedges"]]
        hyperedge_names1 = list(_gh_data["graphs"][0].get("hyperedge_names") or [f"e{i}" for i in range(len(hyperedges1))])
        hyperedge_names2 = list(_gh_data["graphs"][1].get("hyperedge_names") or [f"e{i}" for i in range(len(hyperedges2))])
        hyperedge_map1 = dict(zip(hyperedge_names1, hyperedges1))
        hyperedge_map2 = dict(zip(hyperedge_names2, hyperedges2))
        hyperedges = hyperedges1
        hyperedge_names = hyperedge_names1
        hyperedge_map = hyperedge_map1
else:
    adj = _gh_adj(_gh_data["graph"])
    edge_list = [tuple(e[:2]) for e in _gh_data["graph"]["edges"]]
    if "hyperedges" in _gh_data["graph"]:
        hyperedges = [list(_e) for _e in _gh_data["graph"]["hyperedges"]]
        hyperedge_names = list(_gh_data["graph"].get("hyperedge_names") or [f"e{i}" for i in range(len(hyperedges))])
        hyperedge_map = dict(zip(hyperedge_names, hyperedges))
params = _gh_data["params"]
nodes = list(adj)
del _gh_data, _gh_f

with open("user_code.py", "r", encoding="utf-8") as _gh_f:
    _gh_source = _gh_f.read()
_gh_tree = _gh_ast.parse(_gh_source, filename="user_code.py")
_gh_last = None
if _gh_tree.body and isinstance(_gh_tree.body[-1], _gh_ast.Expr):
    _gh_last = _gh_ast.Expression(_gh_tree.body[-1].value)
    _gh_tree.body = _gh_tree.body[:-1]
exec(compile(_gh_tree, "user_code.py", "exec"), globals())
if _gh_last is not None:
    _gh_value = eval(compile(_gh_last, "user_code.py", "eval"), globals())
    if _gh_value is not None:
        print(repr(_gh_value))
# --- model code has finished ---
"""


_EXEC_MARKER = "# Execute user code"
assert _EXEC_MARKER in _PREAMBLE
_PREAMBLE_GRAPH_ONLY = _PREAMBLE.replace(
    _EXEC_MARKER, "# graph-only mode\n" + _GRAPH_ONLY_BLOCK + "\n" + _EXEC_MARKER, 1)


# --- optional harness helpers (scale-aware harnesses) -----------------------
# Injected right before the model's code runs, after `G`/`adj`, `params` and
# `nodes` exist.  Pure Python (no NetworkX), so they work in every mode.  They
# never see the ground truth: graph.json does not contain it.
_USER_CODE_ANCHOR = 'with open("user_code.py", "r", encoding="utf-8") as _gh_f:'

HELPER_ADJ = """\
def _gh_adjsets():
    _g = globals()
    if "G" in _g and hasattr(_g["G"], "adj"):
        return {_v: set(_nb) for _v, _nb in _g["G"].adj.items()}
    return {_v: set(_nb) for _v, _nb in _g["adj"].items()}
"""

SAVE_ANSWER_HELPER = """\
def _gh_answer_text(value):
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return "[]"
    if isinstance(value, (int, float, str)):
        return str(value)
    if isinstance(value, dict):
        return str(value)
    try:
        items = list(value)
    except TypeError:
        return str(value)
    return "[" + ", ".join(str(_x) for _x in items) + "]"

def save_answer(value):
    \"\"\"Store your final answer in answer.json; then reply <answer>file</answer>.\"\"\"
    import json as _j
    if not isinstance(value, (str, bytes, dict, bool, int, float)) and value is not None \\
            and hasattr(value, "__iter__"):
        value = list(value)
    text = _gh_answer_text(value)
    try:
        jv = _j.loads(_j.dumps(value, default=str))
    except Exception:
        jv = str(value)
    with open("answer.json", "w", encoding="utf-8") as _f:
        _j.dump({"text": text, "value": jv}, _f)
    if isinstance(value, list):
        msg = "saved answer.json (a list of %d items)" % len(value)
        if value and all(isinstance(_x, (list, tuple)) for _x in value):
            msg += ("; note: the items are pairs/lists - node-list answers must "
                    "list node ids, not edges")
        else:
            _known = set(_gh_adjsets())
            _bad = [_x for _x in value
                    if not isinstance(_x, (list, tuple, dict)) and _x not in _known]
            if _bad:
                msg += "; note: %d item(s) are not node ids of this graph, e.g. %r" % (
                    len(_bad), _bad[0])
    else:
        msg = "saved answer.json (%s)" % (text if len(text) <= 40 else text[:40] + "...")
    print(msg)
    return None
"""

VERIFY_HELPERS = """\
def _gh_shape_problem(nodes):
    if (len(nodes) == 2 and isinstance(nodes[0], (list, tuple, set, frozenset))
            and isinstance(nodes[1], (int, float)) and not isinstance(nodes[1], bool)):
        return ("got a (nodes, weight) pair, not a node list; nx.max_weight_clique "
                "returns (clique, weight), so pass only the first item")
    for _v in nodes:
        try:
            hash(_v)
        except TypeError:
            return "every item must be a node id, but got %r" % (_v,)
    return ""

def _gh_path_problem(nodes, A):
    nodes = list(nodes)
    if not nodes:
        return "the list is empty"
    why = _gh_shape_problem(nodes)
    if why:
        return why
    for _v in nodes:
        if _v not in A:
            return "%r is not a node of the graph" % (_v,)
    if len(set(nodes)) != len(nodes):
        return "a node is repeated"
    for _a, _b in zip(nodes, nodes[1:]):
        if _b not in A[_a]:
            return "no edge between %r and %r" % (_a, _b)
    return ""

def check_path(nodes, source=None, target=None):
    \"\"\"Feasibility only: simple path with the right end points (NOT optimality).\"\"\"
    A = _gh_adjsets(); nodes = list(nodes)
    why = _gh_path_problem(nodes, A)
    if why:
        return "INVALID path: " + why
    if source is not None and nodes[0] != source:
        return "INVALID path: starts at %r, not at %r" % (nodes[0], source)
    if target is not None and nodes[-1] != target:
        return "INVALID path: ends at %r, not at %r" % (nodes[-1], target)
    return "VALID: a simple path with %d edges (optimality is not checked)" % (len(nodes) - 1)

def check_diameter_path(nodes):
    \"\"\"Feasibility only: simple path that is a shortest path between its end points.\"\"\"
    A = _gh_adjsets(); nodes = list(nodes)
    why = _gh_path_problem(nodes, A)
    if why:
        return "INVALID path: " + why
    _src, _dst = nodes[0], nodes[-1]
    _dist = {_src: 0}; _frontier = [_src]
    while _frontier and _dst not in _dist:
        _nxt = []
        for _u in _frontier:
            for _w in A[_u]:
                if _w not in _dist:
                    _dist[_w] = _dist[_u] + 1; _nxt.append(_w)
        _frontier = _nxt
    if _dist.get(_dst) != len(nodes) - 1:
        return ("INVALID: the path has %d edges but its end points are %s apart"
                % (len(nodes) - 1, _dist.get(_dst)))
    return ("VALID: a shortest path between its end points, %d edges (whether that is "
            "the diameter is not checked)" % (len(nodes) - 1))

def check_cycle(nodes):
    \"\"\"Feasibility only: the nodes form a simple cycle in this order.\"\"\"
    A = _gh_adjsets(); nodes = list(nodes)
    if len(nodes) >= 2 and nodes[0] == nodes[-1]:
        nodes = nodes[:-1]
    if len(nodes) < 3:
        return "INVALID cycle: a cycle needs at least 3 distinct nodes"
    why = _gh_path_problem(nodes, A)
    if why:
        return "INVALID cycle: " + why
    if nodes[0] not in A[nodes[-1]]:
        return "INVALID cycle: no edge from the last node back to the first"
    return "VALID: a cycle with %d nodes" % len(nodes)

def check_clique(nodes):
    \"\"\"Feasibility only: pairwise adjacency (maximality is NOT checked).\"\"\"
    A = _gh_adjsets(); nodes = list(nodes)
    if not nodes:
        return "INVALID clique: the list is empty"
    why = _gh_shape_problem(nodes)
    if why:
        return "INVALID clique: " + why
    for _v in nodes:
        if _v not in A:
            return "INVALID clique: %r is not a node of the graph" % (_v,)
    if len(set(nodes)) != len(nodes):
        return "INVALID clique: a node is repeated"
    for _i, _a in enumerate(nodes):
        for _b in nodes[_i + 1:]:
            if _b not in A[_a]:
                return "INVALID clique: %r and %r are not adjacent" % (_a, _b)
    return ("VALID: %d pairwise adjacent nodes (whether a larger clique exists is not "
            "checked)" % len(nodes))

def check_components(reps):
    \"\"\"Feasibility only: representatives lie in distinct components (NOT completeness).\"\"\"
    A = _gh_adjsets(); reps = list(reps)
    why = _gh_shape_problem(reps)
    if why:
        return "INVALID: " + why
    for _v in reps:
        if _v not in A:
            return "INVALID: %r is not a node of the graph" % (_v,)
    if len(set(reps)) != len(reps):
        return "INVALID: a node is repeated"
    _parent = {}
    def _find(_x):
        while _parent.get(_x, _x) != _x:
            _parent[_x] = _parent.get(_parent[_x], _parent[_x]); _x = _parent[_x]
        return _x
    for _u in A:
        for _w in A[_u]:
            _ru, _rw = _find(_u), _find(_w)
            if _ru != _rw:
                _parent[_ru] = _rw
    _seen = {}
    for _v in reps:
        _r = _find(_v)
        if _r in _seen:
            return "INVALID: %r and %r are in the same component" % (_seen[_r], _v)
        _seen[_r] = _v
    return ("VALID: the %d nodes lie in %d different components (whether every "
            "component is represented is not checked)" % (len(reps), len(reps)))
"""


def harness_helper_code(save_answer: bool = False, verify: bool = False) -> str:
    """Code for the optional sandbox helpers ('' when both are off)."""
    if not (save_answer or verify):
        return ""
    parts = ["# --- harness helpers ---", HELPER_ADJ]
    if save_answer:
        parts.append(SAVE_ANSWER_HELPER)
    if verify:
        parts.append(VERIFY_HELPERS)
    return "\n".join(parts) + "\n"


def _with_extra_code(preamble: str, extra_code: str) -> str:
    if not extra_code:
        return preamble
    idx = preamble.rfind(_USER_CODE_ANCHOR)
    assert idx >= 0, "sandbox preamble has no user-code anchor"
    return preamble[:idx] + extra_code + "\n" + preamble[idx:]


class PythonSandbox:
    """A temporary working directory plus a method to execute code in it."""

    def __init__(self, record: dict, limits: SandboxLimits | None = None,
                 workdir: str | Path | None = None, preamble: str = "",
                 block_networkx: bool = False, networkx_graph_only: bool = False,
                 extra_code: str = ""):
        if block_networkx and networkx_graph_only:
            raise ValueError("block_networkx and networkx_graph_only are mutually exclusive")
        self.record = record
        self.networkx_graph_only = networkx_graph_only
        self.limits = limits or SandboxLimits()
        self.preamble = preamble or ""
        self.block_networkx = block_networkx
        self.extra_code = extra_code or ""
        self._owns_dir = workdir is None
        if workdir:
            self.workdir = Path(workdir)
        else:
            base = os.environ.get("GRAPH_HARNESS_SANDBOX_DIR")
            if base:
                Path(base).mkdir(parents=True, exist_ok=True)
            self.workdir = Path(tempfile.mkdtemp(prefix="gh-sandbox-", dir=base))
        self.workdir.mkdir(parents=True, exist_ok=True)
        self._write_task()
        self._starter = self.workdir / "_start.py"
        self._starter.write_text(_limited_starter(self.limits), encoding="utf-8")
        self._closed = False

    def _write_task(self) -> None:
        payload = {
            "graph": self.record["graph"],
            "params": self.record.get("params") or {},
        }
        if self.record.get("graphs"):
            payload["graphs"] = self.record["graphs"]
        # Make sure a record's ground truth can never leak into the sandbox.
        assert "answer" not in payload
        (self.workdir / "graph.json").write_text(
            json.dumps(payload, separators=(",", ":")), encoding="utf-8"
        )

    def run(self, code: str) -> SandboxResult:
        if self._closed:
            raise RuntimeError("sandbox is closed")
        if not isinstance(code, str):
            code = str(code)
        step = self.workdir / "step.py"
        user_code = (self.preamble + "\n" + code) if self.preamble else code
        (self.workdir / "user_code.py").write_text(user_code + "\n", encoding="utf-8")
        if self.block_networkx:
            preamble = _PREAMBLE_NOLIB
        elif self.networkx_graph_only:
            preamble = _PREAMBLE_GRAPH_ONLY
        else:
            preamble = _PREAMBLE
        preamble = _with_extra_code(preamble, self.extra_code)
        step.write_text(preamble, encoding="utf-8")

        out_path = self.workdir / "_stdout.txt"
        err_path = self.workdir / "_stderr.txt"
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.workdir),
            "TMPDIR": str(self.workdir),
            "PYTHONHASHSEED": "0",
            "LANG": "C.UTF-8",
        }
        try:
            net_prefix = network_isolation_prefix()
        except RuntimeError as exc:
            return SandboxResult(False, "", f"sandbox error: {exc}", None, 0.0)
        started = time.perf_counter()
        timed_out = False
        returncode: int | None = None
        try:
            with open(out_path, "wb") as out, open(err_path, "wb") as err:
                proc = subprocess.Popen(
                    net_prefix + [sys.executable, str(self._starter)],
                    cwd=str(self.workdir),
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    start_new_session=True,
                )
                try:
                    returncode = proc.wait(timeout=self.limits.timeout_s)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError):
                        proc.kill()
                    proc.wait(timeout=5)
                    returncode = proc.returncode
        except Exception as exc:  # infrastructure failure, not model code
            duration = time.perf_counter() - started
            return SandboxResult(False, "", f"sandbox error: {exc}", None, duration)

        duration = time.perf_counter() - started
        stdout, trunc_out = _read_limited(out_path, self.limits.max_output_bytes)
        stderr, trunc_err = _read_limited(err_path, self.limits.max_output_bytes)
        return SandboxResult(
            ok=(returncode == 0 and not timed_out),
            stdout=stdout,
            stderr=stderr,
            returncode=returncode,
            duration_s=duration,
            timed_out=timed_out,
            truncated=trunc_out or trunc_err,
            network_isolated=bool(net_prefix),
        )

    def read_saved_answer(self) -> dict | None:
        """The last value stored by ``save_answer`` (``{"text", "value"}``) or None."""
        path = self.workdir / "answer.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or not isinstance(data.get("text"), str):
            return None
        return data

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._owns_dir:
            shutil.rmtree(self.workdir, ignore_errors=True)

    def __enter__(self) -> "PythonSandbox":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()


def _read_limited(path: Path, limit: int) -> tuple[str, bool]:
    try:
        data = path.read_bytes()
    except OSError:
        return "", False
    truncated = len(data) > limit
    if truncated:
        data = data[:limit]
    return data.decode("utf-8", errors="replace"), truncated
