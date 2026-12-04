"""Build the skill ZIP, change diffs and delivery manifest. Author-side, stdlib."""
from datetime import date
import difflib
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent.parent
VERSION = '2.0.1'
SKILL = ROOT / 'skill/polymath-cartographer'
BASE = ROOT.parent / 'polymath-cartographer-v2_0_0.zip'


def files_under(root):
    return sorted(p for p in root.rglob('*') if p.is_file()
                  and '__pycache__' not in p.parts and p.suffix != '.pyc'
                  and not any(part.startswith(('.sandbox-', '.test-')) for part in p.parts))


def build():
    provenance = json.loads((ROOT / 'qa/source-baseline.json').read_text(encoding='utf-8'))
    if hashlib.sha256(BASE.read_bytes()).hexdigest() != provenance['base_archive_sha256']:
        raise ValueError('Base archive changed; review before regenerating diffs')
    with zipfile.ZipFile(BASE) as base:
        old = {i.filename.split('/', 1)[1]: base.read(i) for i in base.infolist() if not i.is_dir()}
    diff_root = ROOT / 'qa/diffs'
    diff_root.mkdir(exist_ok=True)
    changed = []
    for p in files_under(ROOT):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith(('qa/diffs/', 'skill_zips/')) or rel == 'DELIVERY_MANIFEST.json':
            continue
        data = p.read_bytes()
        if data == old.get(rel):
            continue
        try:
            before = old.get(rel, b'').decode('utf-8').splitlines(True)
            after = data.decode('utf-8').splitlines(True)
        except UnicodeError:
            continue
        diff = ''.join(difflib.unified_diff(before, after, fromfile='2.0.0/' + rel, tofile=VERSION + '/' + rel))
        (diff_root / (rel.replace('/', '__') + '.diff')).write_text(diff, encoding='utf-8')
        changed.append(rel)
    archive_dir = ROOT / 'skill_zips'
    archive_dir.mkdir(exist_ok=True)
    archive = archive_dir / ('polymath-cartographer-' + VERSION + '-copilot.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in files_under(SKILL):
            z.write(p, p.relative_to(SKILL).as_posix())
    results_path = ROOT / 'qa/verification.json'
    results = json.loads(results_path.read_text(encoding='utf-8')) if results_path.exists() else {'local_tests': 'NOT_RUN'}
    entries = []
    for p in files_under(ROOT):
        if p.name == 'DELIVERY_MANIFEST.json':
            continue
        blob = p.read_bytes()
        entries.append({'path': p.relative_to(ROOT).as_posix(), 'bytes': len(blob),
                        'sha256': hashlib.sha256(blob).hexdigest()})
    manifest = {'package': 'polymath-cartographer', 'version': VERSION, 'derived_from': '2.0.0',
                'date': '2026-12-05', 'runtime_dependencies': 'Python 3.11+ standard library only',
                'local_verification': results, 'live_host_trial': 'NOT_RUN',
                'file_count': len(entries), 'files': entries}
    (ROOT / 'DELIVERY_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    outer = ROOT.parent / (ROOT.name + '.zip')
    with zipfile.ZipFile(outer, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in files_under(ROOT):
            z.write(p, ROOT.name + '/' + p.relative_to(ROOT).as_posix())
    print(json.dumps({'runtime_files': len(files_under(SKILL)), 'changed_text_files': len(changed),
                      'delivery_files': len(entries) + 1, 'skill_zip': str(archive),
                      'delivery_zip': str(outer)}, ensure_ascii=True))


if __name__ == '__main__':
    build()
