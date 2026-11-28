"""Network isolation and graph-only NetworkX mode for the Python sandbox."""

import pytest

from graphharness import sandbox as sb
from graphharness.agent import Harness
from graphharness.runner import _harness_hash
from graphharness.sandbox import PythonSandbox

RECORD = {
    "graph": {"nodes": [0, 1, 2, 3], "edges": [[0, 1], [1, 2], [2, 3]], "directed": False},
    "params": {"source": 0, "target": 3},
}

NET_CODE = """
import socket
try:
    socket.create_connection(("1.1.1.1", 53), timeout=2)
    print("CONNECTED")
except OSError as exc:
    print("BLOCKED", type(exc).__name__)
"""


def _isolation_available():
    return bool(sb._probe_network_isolation())


@pytest.mark.skipif(not _isolation_available(), reason="unshare -rn unavailable on this host")
def test_sandbox_has_no_network(monkeypatch):
    monkeypatch.setenv("GRAPH_HARNESS_SANDBOX_NETWORK", "isolate")
    with PythonSandbox(RECORD) as box:
        res = box.run(NET_CODE)
    assert res.ok, res.stderr
    assert res.network_isolated is True
    assert "BLOCKED" in res.stdout and "CONNECTED" not in res.stdout


@pytest.mark.skipif(not _isolation_available(), reason="unshare -rn unavailable on this host")
def test_isolated_sandbox_still_solves_with_networkx(monkeypatch):
    monkeypatch.setenv("GRAPH_HARNESS_SANDBOX_NETWORK", "isolate")
    with PythonSandbox(RECORD) as box:
        res = box.run("import networkx as nx\nprint(nx.shortest_path(G, 0, 3))")
    assert res.ok, res.stderr
    assert res.stdout.strip() == "[0, 1, 2, 3]"


def test_allow_mode_disables_isolation(monkeypatch):
    monkeypatch.setenv("GRAPH_HARNESS_SANDBOX_NETWORK", "allow")
    assert sb.network_isolation_prefix() == []
    with PythonSandbox(RECORD) as box:
        res = box.run("print(1)")
    assert res.ok and res.network_isolated is False


def test_require_mode_fails_closed_without_unshare(monkeypatch):
    monkeypatch.setenv("GRAPH_HARNESS_SANDBOX_NETWORK", "require")
    monkeypatch.setattr(sb, "_NET_PREFIX", [])
    with PythonSandbox(RECORD) as box:
        res = box.run("print(1)")
    assert not res.ok and "unavailable" in res.stderr


def test_bad_network_mode_rejected(monkeypatch):
    monkeypatch.setenv("GRAPH_HARNESS_SANDBOX_NETWORK", "maybe")
    with pytest.raises(ValueError):
        sb.network_mode()


@pytest.mark.parametrize("code", [
    "import networkx as nx\nprint(nx.shortest_path(G, 0, 3))",
    "from networkx import connected_components\nprint(1)",
    "import networkx.algorithms.shortest_paths as sp\nprint(1)",
    "import networkx as nx\nprint(nx.find_cliques(G))",
])
def test_graph_only_blocks_solvers(code):
    with PythonSandbox(RECORD, networkx_graph_only=True) as box:
        res = box.run(code)
    assert not res.ok
    assert "disabled" in res.stderr or "cannot import" in res.stderr


def test_graph_only_allows_graph_methods_and_own_bfs():
    code = """
from collections import deque
import networkx as nx
H = nx.Graph(); H.add_edge(5, 6)
assert H.has_edge(5, 6) and G.has_edge(0, 1)
sub = G.subgraph([0, 1, 2]); assert sub.number_of_edges() == 2
assert dict(G.degree)[1] == 2 and list(G.adj[3]) == [2]
dist = {0: 0}; q = deque([0])
while q:
    u = q.popleft()
    for v in G.neighbors(u):
        if v not in dist:
            dist[v] = dist[u] + 1; q.append(v)
print(dist[3], len(nodes))
"""
    with PythonSandbox(RECORD, networkx_graph_only=True) as box:
        res = box.run(code)
    assert res.ok, res.stderr
    assert res.stdout.strip() == "3 4"


def test_graph_only_and_nolib_are_exclusive():
    with pytest.raises(ValueError):
        PythonSandbox(RECORD, block_networkx=True, networkx_graph_only=True)
    with pytest.raises(ValueError):
        Harness(name="x", system_prompt="s", block_networkx=True, networkx_graph_only=True)


def test_graph_only_harness_roundtrip_and_prompt():
    h = Harness(name="x", system_prompt="s", networkx_graph_only=True)
    d = h.to_dict()
    assert d["networkx_graph_only"] is True
    assert Harness.from_dict(d).networkx_graph_only is True
    assert "algorithm functions are disabled" in h.system_message()


def test_existing_harness_hash_unchanged_by_new_field():
    # The new key must not appear for ordinary harnesses, so resumable run
    # directories created before this change keep matching their hash.
    h = Harness(name="x", system_prompt="s")
    assert "networkx_graph_only" not in h.to_dict()
    assert _harness_hash(h) == _harness_hash(Harness.from_dict(h.to_dict()))
