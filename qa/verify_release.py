"""Run local tests, optional 1.4.0 comparison, and a bounded capacity timing probe."""
import argparse
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    proc = subprocess.run([sys.executable, '-B', '-X', 'utf8', '-m', 'unittest', 'discover',
                           '-s', str(ROOT / 'qa/tests'), '-v'], capture_output=True,
                          encoding='utf-8', env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'), timeout=120)
    log = proc.stdout + proc.stderr
    (ROOT / 'qa/test-results.txt').write_text(log, encoding='utf-8')
    match = re.search(r'Ran (\d+) tests?', log)
    report = {'date': '2026-12-05', 'python': platform.python_version(),
              'local_tests': {'status': 'PASS' if proc.returncode == 0 else 'FAIL',
                              'count': int(match.group(1)) if match else None,
                              'exit_code': proc.returncode},
              'baseline_comparison': {'status': 'NOT_RUN'},
              'semantic_trials': 'AUTHORED_NOT_EXECUTED', 'live_host_trial': 'NOT_RUN'}
    try:
        if proc.returncode:
            raise AssertionError('Unit tests failed; see qa/test-results.txt')
        new = load('verified_patch', ROOT / 'skill/polymath-cartographer/scripts/analyze_graph.py')
        if args.baseline is not None:
            old_root = args.baseline.resolve()
            old = load('comparison_baseline', old_root / 'skill/polymath-cartographer/scripts/analyze_graph.py')
            pairs = list(itertools.product('ABC', repeat=2))
            differences = 0
            for mask in range(512):
                g = {'schema_version': '1.0.0', 'nodes': [{'id': n} for n in 'ABC'],
                     'edges': [{'id': f'e{i}', 'source': a, 'target': b}
                               for i, (a, b) in enumerate(pairs) if mask & (1 << i)],
                     'entry_nodes': list('ABC'), 'target_nodes': list('ABC')}
                if old.analyze(g)['structural_observations'] != new.analyze(g)['structural_observations']:
                    differences += 1
            notice = 'skill/polymath-cartographer/NOTICE.txt'
            same_notice = (old_root / notice).read_bytes() == (ROOT / notice).read_bytes()
            report['baseline_comparison'] = {'status': 'PASS' if differences == 0 and same_notice else 'FAIL',
                                              'graphs': 512, 'structural_differences': differences,
                                              'notice_unchanged': same_notice}
            if differences or not same_notice:
                raise AssertionError('Baseline structural/notice mismatch')
        g = {'schema_version': '2.0.0', 'nodes': [{'id': f'n{i}'} for i in range(200)],
             'edges': [{'id': f'e{i}', 'source': f'n{i}', 'target': f'n{i+1}', 'capacity': 1e-10}
                       for i in range(199)], 'entry_nodes': ['n0'], 'target_nodes': ['n199']}
        start = time.perf_counter()
        result = new.analyze(g)['structural_observations']['weighted_flow_analysis']['pairs'][0]
        elapsed = time.perf_counter() - start
        if result['max_flow'] != 1e-10:
            raise AssertionError('Bounded capacity probe incorrect')
        report['bounded_timing_probe'] = {'status': 'PASS', 'nodes': 200, 'edges': 199,
                                         'endpoint_pairs': 1, 'seconds': round(elapsed, 6),
                                         'scope': 'single local chain; not a worst-case performance guarantee'}
        base = ROOT.parent / 'polymath-cartographer-v2_0_0.zip'
        expected = json.loads((ROOT / 'qa/source-baseline.json').read_text(encoding='utf-8'))
        report['base_archive_unchanged'] = hashlib.sha256(base.read_bytes()).hexdigest() == expected['base_archive_sha256']
        if not report['base_archive_unchanged']:
            raise AssertionError('Base archive changed')
        report['status'] = 'PASS'
    except Exception as exc:
        report['status'] = 'FAIL'
        report['error'] = str(exc)
    (ROOT / 'qa/verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report))
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
