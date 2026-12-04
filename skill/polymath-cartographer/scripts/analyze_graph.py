"""Bounded graph structure analysis (v2.0.1). Python 3.11+, standard library only."""
import argparse
from collections import deque
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import sys

MAX_BYTES = 1024 * 1024
SUPPORTED_SCHEMAS = {"1.0.0", "2.0.0"}
ID = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{0,63}\Z")
KINDS = {"sequence", "dependency", "information_flow", "causal", "unspecified"}
ANALYSIS_MODES = {"system_dynamics", "deductive_chain"}


class InputError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise InputError(message)


def fields(obj, required, optional, location):
    require(isinstance(obj, dict), f"{location}: expected object")
    require(required <= obj.keys(), f"{location}: missing fields")
    require(obj.keys() <= required | optional, f"{location}: unknown fields")


def identifier(value):
    require(isinstance(value, str) and ID.fullmatch(value), "invalid identifier")
    return value


def text(value):
    require(isinstance(value, str) and 0 < len(value) <= 2000, "invalid text field")
    return value


def finite_positive(value, label):
    require(type(value) in (int, float), f"{label}: expected finite number > 0")
    try:
        valid = math.isfinite(value) and value > 0
    except OverflowError:
        valid = False
    require(valid, f"{label}: expected finite number > 0 within binary64 range")
    return value


def unit_interval(value, label):
    require(type(value) in (int, float) and math.isfinite(value) and 0.0 <= value <= 1.0, f"{label}: expected finite number in [0, 1]")
    return float(value)


def validate_graph(raw):
    require(isinstance(raw, dict), "graph: expected object")
    schema_version = raw.get("schema_version")
    require(isinstance(schema_version, str) and schema_version in SUPPORTED_SCHEMAS, "unsupported schema_version")
    is_v2 = schema_version == "2.0.0"

    root_optional = {"entry_nodes", "target_nodes"}
    node_optional = {"label", "source_ref", "cluster", "parent"}
    edge_optional = {"kind", "sign", "label", "source_ref"}
    if is_v2:
        root_optional |= {"analysis_mode", "flow_threshold"}
        node_optional |= {"capacity", "step_score"}
        edge_optional |= {"capacity"}

    fields(raw, {"schema_version", "nodes", "edges"}, root_optional, "graph")
    require(isinstance(raw["nodes"], list) and 1 <= len(raw["nodes"]) <= 200, "nodes: expected 1..200 items")
    require(isinstance(raw["edges"], list) and len(raw["edges"]) <= 1000, "edges: expected <=1000 items")

    nodes, edges, ids, edge_ids = [], [], set(), set()
    for node in raw["nodes"]:
        fields(node, {"id"}, node_optional, "node")
        key = identifier(node["id"])
        require(key not in ids, "duplicate node id")
        ids.add(key)
        clean = {"id": key}
        for field in ("label", "source_ref", "cluster"):
            if field in node:
                clean[field] = text(node[field])
        if "parent" in node:
            clean["parent"] = identifier(node["parent"])
        if is_v2 and "capacity" in node:
            clean["capacity"] = finite_positive(node["capacity"], "node.capacity")
        if is_v2 and "step_score" in node:
            clean["step_score"] = unit_interval(node["step_score"], "node.step_score")
        nodes.append(clean)

    parents = {n["id"]: n["parent"] for n in nodes if "parent" in n}
    for key in parents:
        seen, current = set(), key
        while current in parents:
            require(current not in seen, "cyclic parent hierarchy")
            seen.add(current)
            current = parents[current]
            require(current in ids, "unknown parent")

    for edge in raw["edges"]:
        fields(edge, {"id", "source", "target"}, edge_optional, "edge")
        key = identifier(edge["id"])
        require(key not in edge_ids, "duplicate edge id")
        edge_ids.add(key)
        source, target = identifier(edge["source"]), identifier(edge["target"])
        require(source in ids and target in ids, "dangling edge")
        kind = edge.get("kind", "unspecified")
        require(isinstance(kind, str) and kind in KINDS, "unknown edge kind")
        clean = {"id": key, "source": source, "target": target, "kind": kind}
        if "sign" in edge:
            require(kind == "causal" and edge["sign"] in ("+", "-"), "sign requires causal edge and +/-")
            clean["sign"] = edge["sign"]
        for field in ("label", "source_ref"):
            if field in edge:
                clean[field] = text(edge[field])
        if is_v2 and "capacity" in edge:
            clean["capacity"] = finite_positive(edge["capacity"], "edge.capacity")
        edges.append(clean)

    result = {"schema_version": schema_version, "nodes": nodes, "edges": edges}
    for field in ("entry_nodes", "target_nodes"):
        values = raw.get(field, [])
        require(isinstance(values, list) and len(values) <= 200, f"invalid {field}")
        checked = [identifier(v) for v in values]
        require(len(set(checked)) == len(checked) and set(checked) <= ids, f"invalid {field}")
        result[field] = checked

    if is_v2:
        mode = raw.get("analysis_mode", "system_dynamics")
        require(isinstance(mode, str) and mode in ANALYSIS_MODES, "invalid analysis_mode")
        result["analysis_mode"] = mode
        if "flow_threshold" in raw:
            result["flow_threshold"] = finite_positive(raw["flow_threshold"], "flow_threshold")

    return result


# Extended safe Mermaid subset (v2.0.0):
# Supports A[rect], A(round), A([stadium]), A{diamond}, A((circle)),
# directed edges --> and -.-> with optional |plain label|, and flat subgraph ... end blocks.
LABEL_CHARS = r"[^\[\](){};|\"'`<>]"
SQUARE_LABEL_CHARS = r"[^\[\];|\"'`<>]"


def _atom_pattern(prefix):
    c = LABEL_CHARS
    shape = (
        rf"(?:"
        rf"\(\[(?P<{prefix}_st>{c}+)\]\)"
        rf"|\(\((?P<{prefix}_ci>{c}+)\)\)"
        rf"|\[(?P<{prefix}_sq>{SQUARE_LABEL_CHARS}+)\]"
        rf"|\((?P<{prefix}_rd>{c}+)\)"
        rf"|\{{(?P<{prefix}_dm>{c}+)\}}"
        rf")"
    )
    return rf"(?P<{prefix}_id>[A-Za-z_][A-Za-z0-9_-]{{0,63}})(?:{shape})?"


NODE_RE = re.compile(_atom_pattern("a") + r"\Z")
EDGE_RE = re.compile(
    _atom_pattern("a")
    + r"\s*(?P<arrow>-->|-\.->)\s*(?:\|(?P<elabel>[^|\[\];\"'`<>]+)\|\s*)?"
    + _atom_pattern("b")
    + r"\Z"
)
SUBGRAPH_RE = re.compile(
    r"subgraph\s+(?P<cid>[A-Za-z_][A-Za-z0-9_-]{0,63})(?:\[(?P<clabel>[^\[\];|\"'`<>]+)\])?\Z"
)


def _extract_label(match, prefix):
    for suffix in ("_st", "_ci", "_sq", "_rd", "_dm"):
        val = match.group(prefix + suffix)
        if val is not None:
            return val
    return None


def parse_mermaid(source):
    nodes, edges, explicit = {}, [], {}
    header = False
    active_cluster = None
    declared_clusters = {}
    cluster_labels = {}

    def add(key, label, line, declare=False):
        is_new = key not in nodes
        if label is not None:
            label = label.strip()
            require(bool(label), f"line {line}: empty label")
            require(key not in explicit or explicit[key] == label, f"line {line}: conflicting node label")
            explicit[key] = label
            entry = nodes.get(key, {"id": key, "source_ref": f"line:{line}"})
            entry["label"] = label
            entry.setdefault("source_ref", f"line:{line}")
            nodes[key] = entry
        elif key not in nodes:
            nodes[key] = {"id": key, "label": key, "source_ref": f"line:{line}"}
        # An edge may reference a node owned by another subgraph. Only a new
        # node or an explicit declaration can establish membership here.
        if active_cluster is not None and (is_new or declare):
            existing = nodes[key].get("cluster")
            require(existing is None or existing == active_cluster, f"line {line}: conflicting subgraph cluster for {key}")
            nodes[key]["cluster"] = active_cluster
        require(len(nodes) <= 200, "too many nodes")

    for line_no, line in enumerate(source.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("%%"):
            continue
        for statement in line.split(";"):
            statement = statement.strip()
            if not statement:
                continue
            if not header:
                require(re.fullmatch(r"(?:flowchart|graph)\s+(?:TD|TB|BT|LR|RL)", statement), "expected Mermaid flowchart header")
                header = True
                continue
            if statement == "end":
                require(active_cluster is not None, f"line {line_no}: unexpected end outside subgraph")
                active_cluster = None
                continue
            sub = SUBGRAPH_RE.fullmatch(statement)
            if sub:
                require(active_cluster is None, f"line {line_no}: nested subgraphs are unsupported")
                cid = sub.group("cid")
                require(cid not in declared_clusters, f"line {line_no}: repeated subgraph id")
                clabel = sub.group("clabel")
                if clabel is not None:
                    clabel = clabel.strip()
                    require(bool(clabel), f"line {line_no}: empty subgraph label")
                    active_cluster = clabel
                else:
                    active_cluster = cid
                require(active_cluster not in cluster_labels,
                        f"line {line_no}: distinct subgraph ids with identical labels are ambiguous; use unique labels or explicit JSON clusters")
                declared_clusters[cid] = active_cluster
                cluster_labels[active_cluster] = cid
                continue
            match = EDGE_RE.fullmatch(statement)
            if match:
                left, ll = match.group("a_id"), _extract_label(match, "a")
                right, rl = match.group("b_id"), _extract_label(match, "b")
                elabel = match.group("elabel")
                add(left, ll, line_no, declare=ll is not None)
                add(right, rl, line_no, declare=rl is not None)
                edge = {
                    "id": f"e{len(edges) + 1}",
                    "source": left,
                    "target": right,
                    "kind": "unspecified",
                    "source_ref": f"line:{line_no}",
                }
                if elabel is not None:
                    cleaned = elabel.strip()
                    require(bool(cleaned), f"line {line_no}: empty edge label")
                    edge["label"] = cleaned
                edges.append(edge)
                require(len(edges) <= 1000, "too many edges")
            else:
                match = NODE_RE.fullmatch(statement)
                require(match is not None and match.group("a_id") not in {"end", "subgraph"}, f"line {line_no}: unsupported Mermaid statement")
                add(match.group("a_id"), _extract_label(match, "a"), line_no, declare=True)
    require(header, "missing Mermaid header")
    require(active_cluster is None, "unclosed subgraph block")
    return validate_graph({"schema_version": "1.0.0", "nodes": list(nodes.values()), "edges": edges})


def reachable(start, adj, removed=None):
    if start == removed:
        return set()
    seen, pending = {start}, deque([start])
    while pending:
        for neighbor in sorted(adj[pending.popleft()]):
            if neighbor != removed and neighbor not in seen:
                seen.add(neighbor)
                pending.append(neighbor)
    return seen


def components(adj):
    indices, low, stack, active, result = {}, {}, [], set(), []

    def visit(node):
        indices[node] = low[node] = len(indices)
        stack.append(node)
        active.add(node)
        for neighbor in sorted(adj[node]):
            if neighbor not in indices:
                visit(neighbor)
                low[node] = min(low[node], low[neighbor])
            elif neighbor in active:
                low[node] = min(low[node], indices[neighbor])
        if low[node] == indices[node]:
            group = []
            while True:
                member = stack.pop()
                active.remove(member)
                group.append(member)
                if member == node:
                    break
            result.append(sorted(group))

    for node in sorted(adj):
        if node not in indices:
            visit(node)
    return sorted(result)


def topological_sort(ids, adj):
    """Deterministic Kahn's topological sort (O(V+E), pure stdlib). Returns [] if cyclic."""
    in_deg = {n: 0 for n in ids}
    for u in ids:
        for v in adj[u]:
            in_deg[v] += 1
    ready = deque(sorted(n for n in ids if in_deg[n] == 0))
    order = []
    while ready:
        u = ready.popleft()
        order.append(u)
        newly = []
        for v in sorted(adj[u]):
            in_deg[v] -= 1
            if in_deg[v] == 0:
                newly.append(v)
        if newly:
            ready = deque(sorted(list(ready) + newly))
    return order if len(order) == len(ids) else []


def edmonds_karp_node_split(graph, source_id, target_id, threshold=None):
    """Node-splitting Edmonds-Karp Max-Flow Min-Cut over supplied capacities (pure stdlib).

    Nodes without declared capacity default to infinite capacity; edges without declared
    capacity default to infinite capacity. Returns exact finite flow + min-cut, or
    status='unbounded' when an uncapacitated path connects source_id to target_id.
    """
    node_caps = {n["id"]: n.get("capacity") for n in graph["nodes"]}
    # Exact rational arithmetic on the normalized numbers' decimal renderings.
    # JSON fractional literals are already parsed to binary64 at the CLI boundary.
    # No absolute epsilon may erase a supplied positive capacity.
    number = lambda value: Fraction(str(value))
    finite_caps = [number(c) for c in node_caps.values() if c is not None] + [
        number(e["capacity"]) for e in graph["edges"] if "capacity" in e
    ]
    # Any bounded cut is <= this sum. No finite capacity can reach the sentinel.
    inf_cap = sum(finite_caps, Fraction(0)) + 1

    cap = {}

    def add_cap(u, v, c):
        cap.setdefault(u, {})[v] = cap.get(u, {}).get(v, Fraction(0)) + c
        cap.setdefault(v, {}).setdefault(u, Fraction(0))

    for nid, ncap in node_caps.items():
        add_cap(f"{nid}:in", f"{nid}:out", number(ncap) if ncap is not None else inf_cap)
    for edge in graph["edges"]:
        ecap = edge.get("capacity")
        add_cap(f"{edge['source']}:out", f"{edge['target']}:in", number(ecap) if ecap is not None else inf_cap)

    s = f"{source_id}:in"
    t = f"{target_id}:out"
    total_flow = Fraction(0)

    while True:
        parent = {s: None}
        q = deque([s])
        while q and t not in parent:
            u = q.popleft()
            for v in sorted(cap.get(u, {})):
                if v not in parent and cap[u][v] > 0:
                    parent[v] = u
                    q.append(v)
        if t not in parent:
            break
        bottleneck = inf_cap
        curr = t
        while curr != s:
            prev = parent[curr]
            bottleneck = min(bottleneck, cap[prev][curr])
            curr = prev
        if bottleneck >= inf_cap:
            return {
                "entry": source_id,
                "target": target_id,
                "status": "unbounded",
                "max_flow": None,
                "min_cut_nodes": [],
                "min_cut_edges": [],
            }
        curr = t
        while curr != s:
            prev = parent[curr]
            cap[prev][curr] -= bottleneck
            cap[curr][prev] += bottleneck
            curr = prev
        total_flow += bottleneck

    visited = {s}
    q = deque([s])
    while q:
        u = q.popleft()
        for v in sorted(cap.get(u, {})):
            if v not in visited and cap[u][v] > 0:
                visited.add(v)
                q.append(v)

    cut_nodes = sorted(
        nid for nid in node_caps if f"{nid}:in" in visited and f"{nid}:out" not in visited
    )
    cut_edges = [
        {"edge_id": e["id"], "source": e["source"], "target": e["target"]}
        for e in graph["edges"]
        if f"{e['source']}:out" in visited and f"{e['target']}:in" not in visited
    ]
    try:
        exported_flow = float(total_flow)
    except OverflowError as exc:
        raise InputError("computed max_flow exceeds binary64 output range") from exc
    require(math.isfinite(exported_flow), "computed max_flow exceeds binary64 output range")
    result = {
        "entry": source_id,
        "target": target_id,
        "status": "computed",
        "max_flow": exported_flow,
        "min_cut_nodes": cut_nodes,
        "min_cut_edges": cut_edges,
    }
    if threshold is not None:
        result["flow_threshold"] = threshold
        result["below_threshold"] = total_flow < number(threshold)
    return result


def analyze(graph):
    graph = validate_graph(graph)
    is_v2 = graph["schema_version"] == "2.0.0"
    mode = graph.get("analysis_mode", "system_dynamics")
    ids = sorted(n["id"] for n in graph["nodes"])
    adj, reverse = {n: set() for n in ids}, {n: set() for n in ids}
    for edge in graph["edges"]:
        adj[edge["source"]].add(edge["target"])
        reverse[edge["target"]].add(edge["source"])

    scc = components(adj)
    cyclic = [c for c in scc if len(c) > 1 or c[0] in adj[c[0]]]
    cycles = []
    for group in cyclic:
        members = set(group)
        internal = [e for e in graph["edges"] if e["source"] in members and e["target"] in members]
        if mode == "deductive_chain":
            cycles.append({
                "nodes": group,
                "edge_ids": [e["id"] for e in internal],
                "classification": "circular_tautology_candidate",
                "basis": "cycle detected in deductive_chain mode via Tarjan SCC",
            })
        else:
            simple = all(
                sum(e["source"] == n for e in internal) == 1 and sum(e["target"] == n for e in internal) == 1
                for n in group
            )
            signed = all(e["kind"] == "causal" and "sign" in e for e in internal)
            polarity = "unclassified"
            if simple and signed:
                polarity = "reinforcing_candidate" if sum(e["sign"] == "-" for e in internal) % 2 == 0 else "balancing_candidate"
            cycles.append({
                "nodes": group,
                "edge_ids": [e["id"] for e in internal],
                "classification": polarity,
                "basis": "declared signs on simple causal cycle" if polarity != "unclassified" else "not a simple fully signed causal cycle",
            })

    weak, remaining = [], set(ids)
    undirected = {n: adj[n] | reverse[n] for n in ids}
    while remaining:
        group = reachable(min(remaining), undirected)
        weak.append(sorted(group))
        remaining -= group

    comp_id = {n: i for i, group in enumerate(scc) for n in group}
    incoming = {i: set() for i in range(len(scc))}
    for node in ids:
        for neighbor in adj[node]:
            a, b = comp_id[node], comp_id[neighbor]
            if a != b:
                incoming[b].add(a)
    layers, todo = [], set(incoming)
    while todo:
        layer = sorted(i for i in todo if not (incoming[i] & todo))
        layers.append([scc[i] for i in layer])
        todo -= set(layer)

    cuts, unreachable = [], []
    for start in graph["entry_nodes"]:
        targets = [t for t in graph["target_nodes"] if t != start]
        baseline = reachable(start, adj)
        for target in targets:
            if target not in baseline:
                unreachable.append({"entry": start, "target": target})
        for removed in ids:
            if removed == start:
                continue
            after = reachable(start, adj, removed)
            affected = [t for t in targets if t != removed and t in baseline and t not in after]
            if affected:
                cuts.append({
                    "node": removed,
                    "entry": start,
                    "disconnected_targets": affected,
                    "status": "observed",
                    "scope": "supplied graph; intermediate node removal only",
                })

    denominator = max(1, len(ids) - 1)
    observations = {
        "strongly_connected_components": scc,
        "cyclic_components": cycles,
        "weak_components": weak,
        "orphans": [n for n in ids if not adj[n] and not reverse[n]],
        "sinks": [n for n in ids if reverse[n] and not adj[n]],
        "degree_centrality": {
            n: {"in": len(reverse[n] - {n}) / denominator, "out": len(adj[n] - {n}) / denominator}
            for n in ids
        },
        "dependency_layers": layers,
        "hierarchy": [{"child": n["id"], "parent": n["parent"]} for n in graph["nodes"] if "parent" in n],
        "clusters": {
            c: sorted(n["id"] for n in graph["nodes"] if n.get("cluster") == c)
            for c in sorted({n["cluster"] for n in graph["nodes"] if "cluster" in n})
        },
        "intermediate_node_cuts": cuts,
        "unreachable_declared_pairs": unreachable,
        "cut_analysis_available": bool(graph["entry_nodes"] and graph["target_nodes"]),
    }

    limitations = [
        "Absence from the graph is not absence from reality.",
        "Centrality and cuts do not establish operational bottlenecks or real-world single points of failure.",
        "Cycle polarity uses supplied causal labels/signs only; complex cyclic components remain unclassified.",
        "Capacity annotations are evaluated only in schema 2.0.0; duration, delay, stability and evidence authenticity are not evaluated.",
        "Alternative topologies, tensions and Oracle questions require skill-level interpretation.",
    ]

    if is_v2:
        is_dag = len(cyclic) == 0
        observations["analysis_mode"] = mode
        observations["is_acyclic_dag"] = is_dag
        observations["topological_order"] = topological_sort(ids, adj) if is_dag else []

        # Optional weighted Max-Flow Min-Cut (only when capacities AND entry/target endpoints are supplied)
        has_capacities = any("capacity" in n for n in graph["nodes"]) or any("capacity" in e for e in graph["edges"])
        if has_capacities and graph["entry_nodes"] and graph["target_nodes"]:
            threshold = graph.get("flow_threshold")
            pair_flows = []
            for start in graph["entry_nodes"]:
                for target in graph["target_nodes"]:
                    if start == target:
                        continue
                    res = edmonds_karp_node_split(graph, start, target, threshold=threshold)
                    pair_flows.append(res)
            observations["weighted_flow_analysis"] = {
                "available": True,
                "scope": "Edmonds-Karp node-splitting over supplied capacities only; uncapacitated elements treated as unbounded",
                "pairs": pair_flows,
            }
            limitations.append(
                "Weighted flow uses only supplied capacity annotations; it does not authenticate measurements or real-world SPOFs."
            )
        else:
            observations["weighted_flow_analysis"] = {
                "available": False,
                "reason": "requires schema 2.0.0 with declared entry_nodes, target_nodes, and at least one supplied capacity",
            }

        # Optional Min-Form Weakest-Link Chain score (only when step_score annotations are supplied)
        scored = [(n["id"], n["step_score"]) for n in graph["nodes"] if "step_score" in n]
        if scored:
            min_score = min(score for _, score in scored)
            weakest = sorted(nid for nid, score in scored if score == min_score)
            observations["min_form_chain_analysis"] = {
                "available": True,
                "min_score": min_score,
                "weakest_nodes": weakest,
                "scored_node_count": len(scored),
                "unscored_node_count": len(graph["nodes"]) - len(scored),
                "scope": "min-form over supplied node step_score values only; unscored nodes remain unassessed",
            }
        else:
            observations["min_form_chain_analysis"] = {
                "available": False,
                "reason": "no node step_score annotations supplied",
            }

    return {
        "schema_version": graph["schema_version"],
        "graph": graph,
        "scope": "structural observations on supplied graph; no real-world causal or safety verification",
        "structural_observations": observations,
        "limitations": limitations,
    }


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value):
    raise InputError(f"non-finite JSON constant: {value}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--format", choices=("json", "mermaid"), default="json", help="input format")
    args = parser.parse_args(argv)
    try:
        with args.input.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        require(len(data) <= MAX_BYTES, "input exceeds 1 MiB")
        source = data.decode("utf-8-sig")
        raw = parse_mermaid(source) if args.format == "mermaid" else json.loads(source, object_pairs_hook=unique_object, parse_constant=reject_constant)
        print(json.dumps(analyze(raw), ensure_ascii=True, indent=2, allow_nan=False))
        return 0
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        print(json.dumps({"error": str(exc), "status": "invalid_or_unsupported_input"}, ensure_ascii=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
