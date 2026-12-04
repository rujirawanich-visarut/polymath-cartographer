"""Compare recorded adjacency with declared sequence edges. Stdlib Python 3.11+."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import importlib.util
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys

MAX_BYTES = 5 * 1024 * 1024
MAX_EVENTS = 10000
MAX_CASES = 1000


class InputError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise InputError(message)


def fields(obj, required, optional=()):
    require(isinstance(obj, dict), 'Expected object')
    require(set(required) <= obj.keys() <= set(required) | set(optional), 'Missing or unknown fields')


def text(value, limit=2000):
    require(isinstance(value, str) and bool(value.strip()) and len(value) <= limit, 'Invalid bounded text')
    return value


def moment(value):
    text(value, 100)
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise InputError('Expected ISO datetime with timezone') from exc
    require(result.tzinfo is not None and result.utcoffset() is not None, 'Datetime needs timezone')
    return result


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def finite_float(value):
    result = float(value)
    require(math.isfinite(result), 'Non-finite JSON number')
    return result


def reject_constant(value):
    raise InputError('Non-finite JSON constant')


def load_json(raw):
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_object,
                      parse_constant=reject_constant, parse_float=finite_float)


def read_bytes(path, limit):
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, 'Input size limit exceeded')
    return raw


def graph_module():
    # Resolve the packaged sibling even when runpy does not modify sys.path.
    helper = Path(__file__).with_name('analyze_graph.py').resolve()
    mod_name = 'cartographer_graph_helper_' + hashlib.sha256(str(helper).encode('utf-8')).hexdigest()
    cached = sys.modules.get(mod_name)
    if cached is not None and Path(getattr(cached, '__file__', '')).resolve() == helper:
        return cached
    spec = importlib.util.spec_from_file_location(mod_name, helper)
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(mod_name, None)
        raise
    return module


def validate_trace(raw, node_ids):
    fields(raw, {'schema_version', 'observation_window', 'scope', 'coverage', 'source_ref', 'model_ref', 'mapping', 'events'})
    require(raw['schema_version'] == '1.0.0', 'Unsupported trace schema_version')
    window = raw['observation_window']
    fields(window, {'start', 'end'})
    start, end = moment(window['start']), moment(window['end'])
    require(start <= end, 'Observation window reversed')
    for key in ['scope', 'source_ref', 'model_ref']:
        text(raw[key])
    coverage = raw['coverage']
    fields(coverage, {'status', 'limitations'})
    require(isinstance(coverage['status'], str) and coverage['status'] in {'unknown', 'partial', 'declared_complete'}, 'Invalid coverage status')
    require(isinstance(coverage['limitations'], list) and 1 <= len(coverage['limitations']) <= 20, 'Coverage needs 1..20 limitations')
    for limitation in coverage['limitations']:
        text(limitation)
    mapping = raw['mapping']
    require(isinstance(mapping, dict) and 1 <= len(mapping) <= 1000, 'Expected 1..1000 explicit activity mappings')
    for label, node in mapping.items():
        text(label)
        require(isinstance(node, str) and node in node_ids, 'Mapping refers to unknown node')
    events = raw['events']
    require(isinstance(events, list) and len(events) <= MAX_EVENTS, 'Expected at most 10000 events')
    event_ids, orders, cases = set(), set(), set()
    for event in events:
        fields(event, {'event_id', 'case_id', 'activity', 'order'}, {'timestamp'})
        key, case = text(event['event_id'], 200), text(event['case_id'], 200)
        activity = text(event['activity'])
        require(key not in event_ids, 'Duplicate event ID')
        event_ids.add(key)
        require(activity in mapping, 'Unmapped activity; resolve mapping before comparison')
        order = event['order']
        require(type(order) is int and 0 <= order <= 2**53 - 1, 'Order must be a bounded nonnegative integer')
        require((case, order) not in orders, 'Ambiguous order within case')
        orders.add((case, order)); cases.add(case)
        require(len(cases) <= MAX_CASES, 'At most 1000 cases')
        if 'timestamp' in event:
            require(start <= moment(event['timestamp']) <= end, 'Timestamp outside declared window')
    return raw


def csv_events(raw, csv_source):
    """Explicit adapter. Header extras allowed; malformed row widths always reject."""
    fields(raw, {'schema_version', 'observation_window', 'scope', 'coverage', 'source_ref', 'model_ref', 'mapping', 'csv'})
    fields(raw['csv'], {'columns'})
    columns = raw['csv']['columns']
    fields(columns, {'event_id', 'case_id', 'activity', 'order'}, {'timestamp'})
    for header in columns.values():
        text(header, 200)
    require(len(set(columns.values())) == len(columns), 'Ambiguous CSV column mapping')
    reader = csv.reader(io.StringIO(csv_source, newline=''), strict=True)
    headers = next(reader, None)
    require(headers is not None and len(set(headers)) == len(headers), 'Missing or duplicate CSV headers')
    require(set(columns.values()) <= set(headers), 'Mapped CSV header missing')
    indexes = {key: headers.index(name) for key, name in columns.items()}
    events = []
    for row in reader:
        require(len(row) == len(headers), 'Malformed CSV row width')
        require(len(events) < MAX_EVENTS, 'Expected at most 10000 events')
        event = {key: row[index] for key, index in indexes.items()}
        require(bool(re.fullmatch(r'0|[1-9][0-9]{0,15}', event['order'])), 'CSV order must be decimal integer')
        event['order'] = int(event['order'])
        if event.get('timestamp') == '':
            del event['timestamp']
        events.append(event)
    return {**{key: value for key, value in raw.items() if key != 'csv'}, 'events': events}


def compare(model, raw):
    graph = graph_module().validate_graph(model)
    node_ids = {node['id'] for node in graph['nodes']}
    validate_trace(raw, node_ids)
    groups = defaultdict(list)
    visits = Counter()
    for event in raw['events']:
        node = raw['mapping'][event['activity']]
        groups[event['case_id']].append((event['order'], node))
        visits[node] += 1
    transitions = Counter()
    for events in groups.values():
        ordered = sorted(events)
        transitions.update((first[1], second[1]) for first, second in zip(ordered, ordered[1:]))
    edges = [edge for edge in graph['edges'] if edge['kind'] == 'sequence']
    allowed = {(edge['source'], edge['target']) for edge in edges}
    available = bool(edges and raw['events'])
    pairs = [{'source': a, 'target': b, 'count': count} for (a, b), count in sorted(transitions.items())]
    return {
        'schema_version': '1.0.0', 'trace_contract': '1.0.0',
        'status': 'recorded_adjacency_compared' if available else 'not_assessable',
        'comparison_available': available,
        'scope': raw['scope'], 'source_ref': raw['source_ref'], 'model_ref': raw['model_ref'],
        'observation_window': raw['observation_window'], 'coverage': raw['coverage'], 'mapping': raw['mapping'],
        'counts': {'events': len(raw['events']), 'cases': len(groups), 'recorded_adjacent_pairs': sum(transitions.values())},
        'visits': {node: visits[node] for node in sorted(node_ids)},
        'adjacent_pairs': pairs,
        'sequence_edges': [{'edge_id': edge['id'], 'source': edge['source'], 'target': edge['target'],
                            'count': transitions[(edge['source'], edge['target'])],
                            'seen_in_supplied_traces': bool(transitions[(edge['source'], edge['target'])])}
                           for edge in edges],
        'discrepancy_candidates': [pair for pair in pairs if (pair['source'], pair['target']) not in allowed] if available else [],
        'limitations': [
            'Counts concern only supplied records and explicit mappings, not authenticated operational truth.',
            'Recorded adjacency is not proof of a direct real-world handoff or a skipped mandatory step.',
            'Missing records, parallel work, sampling, case boundaries or model-version differences can explain discrepancies.',
            'An unseen model edge is not proof that the transition never happens.',
            'Declared coverage is supplied metadata, not verified completeness.',
            'No causal, capacity, waiting-time, bottleneck or compliance verdict is computed.',
            'Parallel sequence edges share pair counts; counts cannot identify the edge actually taken.',
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph', type=Path, help='graph JSON contract 1.0.0')
    parser.add_argument('trace', type=Path, help='trace JSON or CSV descriptor contract 1.0.0')
    parser.add_argument('--csv', type=Path, help='CSV observations; trace argument becomes explicit descriptor')
    args = parser.parse_args(argv)
    try:
        model = load_json(read_bytes(args.graph, 1024 * 1024))
        trace_bytes = read_bytes(args.trace, MAX_BYTES)
        raw = load_json(trace_bytes)
        if args.csv:
            csv_raw = read_bytes(args.csv, MAX_BYTES - len(trace_bytes))
            raw = csv_events(raw, csv_raw.decode('utf-8-sig'))
        result = compare(model, raw)
        encoded = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
        require(len(encoded.encode('ascii')) <= MAX_BYTES, 'Output size limit exceeded')
        print(encoded)
        return 0
    except (OSError, UnicodeError, ValueError, RecursionError, csv.Error) as exc:
        print(json.dumps({'status': 'invalid_or_unsupported_input', 'error': str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
