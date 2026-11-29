from graphharness.agent import BASELINE_A, run_agent
from graphharness.csandbox import CSandbox
from graphharness.evaluate_answer import score_response
from graphharness.models import ScriptedModel


def record():
    return {
        "id": "shortest_path/test/0", "task": "shortest_path", "split": "test",
        "graph": {"directed": False, "nodes": [0, 1, 2], "edges": [[0, 1], [1, 2]]},
        "params": {"source": 0, "target": 2},
        "question": "Find a shortest path from node 0 to node 2.",
        "answer": {"length": 2, "path": [0, 1, 2]}, "meta": {},
    }


def test_c_sandbox_graph_io():
    code = r'''
#include "graph_io.h"
int main() {
    Graph g = load_graph();
    printf("%d %d %s\n", g.n, g.m, get_param("source"));
    free_graph(&g);
    return 0;
}
'''
    with CSandbox(record()) as box:
        result = box.run(code)
    assert result.ok, result.stderr
    assert result.stdout.strip() == "3 2 0"


def test_c_agent_tool_loop():
    h = BASELINE_A.copy(tool_backend="c", graph_view="summary")
    code = r'''
#include "graph_io.h"
int main() {
    Graph g = load_graph();
    printf("nodes=%d edges=%d\n", g.n, g.m);
    free_graph(&g);
    return 0;
}
'''
    model = ScriptedModel(["```c\n" + code + "\n```", "<answer>[0, 1, 2]</answer>"])
    result = run_agent(h, model, record())
    assert result.tool_calls == 1
    assert "nodes=3" in result.steps[0]["stdout"]
    assert score_response(record(), result.response)["correct"]


def _random_id_record():
    # arbitrary ids (as in the generated splits) and one isolated node (77) that is in no edge
    return {
        "id": "connected_components/test/9", "task": "connected_components", "split": "test",
        "graph": {"directed": False, "nodes": [12, 40, 7, 77, 33],
                  "edges": [[12, 40], [40, 7], [33, 7]]},
        "params": {}, "question": "Return one node per connected component.",
        "answer": {"count": 2, "representatives": [12, 77]}, "meta": {},
    }


def test_c_node_ids_include_isolated_nodes():
    code = r'''
#include "graph_io.h"
int main() {
    int *ids; int n = load_node_ids(&ids);
    int s = 0; for (int i = 0; i < n; i++) s += ids[i];
    printf("%d %d\n", n, s);
    return 0;
}
'''
    with CSandbox(_random_id_record()) as box:
        r = box.run(code)
    assert r.ok, r.stderr
    assert r.stdout.split() == ["5", str(12 + 40 + 7 + 77 + 33)]


def test_c_library_ignores_phantom_ids():
    code = r'''
#include "graph_algos.h"
int main() {
    Graph g = load_graph();
    int *comp = malloc(sizeof(int) * (g.max_id + 1));
    int c = ga_components(&g, comp);
    int sub = 0;  /* diameter of the 4-node path 12-40-7-33 is 3 but the graph is disconnected */
    printf("%d %d\n", c, ga_diameter(&g));
    return 0;
}
'''
    with CSandbox(_random_id_record(), library=True) as box:
        r = box.run(code)
    assert r.ok, r.stderr
    assert r.stdout.split() == ["2", "-1"]   # 2 components (path + isolated 77); disconnected -> -1
