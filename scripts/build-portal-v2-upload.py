"""Package only reviewed Portal v2 files; never include local settings or credentials."""
import gzip
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FILES = (
    'dmoj/settings.py', 'dmoj/urls.py', 'judge/models/__init__.py',
    'judge/models/portal.py', 'judge/migrations/0247_portal_links.py',
    'judge/csat_portal/urls_v2.py', 'judge/csat_portal/v2.py',
    'judge/tests/test_portal_v2.py', 'judge/tests/test_portal_v2_access.py',
    'scripts/test-portal-access.py', 'docs/PORTAL_API_V2.md', 'docs/PORTAL_OJ_LINKING_PLAN.md',
)
PREREQUISITES = (
    'judge/csat_portal/__init__.py', 'judge/csat_portal/api.py', 'judge/csat_portal/urls.py',
    'judge/models/contest.py', 'judge/models/profile.py', 'judge/models/problem.py',
    'judge/models/submission.py',
    'judge/models/tests/util.py', 'judge/tests/test_portal_api.py',
    'judge/migrations/0246_remove_exam_province.py',
)


def canonical(data):
    return data.replace(b'\r\n', b'\n')


def digest(data):
    return hashlib.sha256(canonical(data)).hexdigest()


def write_checksum(destination):
    sha256 = hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix(destination.suffix + '.sha256').write_bytes(
        (sha256 + '  ' + destination.name + '\n').encode('ascii'),
    )
    return sha256


def build():
    if 'csat_onboarding' in (ROOT / 'dmoj/settings.py').read_text(encoding='utf-8'):
        raise RuntimeError('Portal-only overlay cannot package this combined UI/onboarding update. '
                           'Prepare a complete reviewed release after design approval and tests.')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    manifest = {'kind': 'portal-v2-working-tree-overlay', 'base_commit': commit,
                'committed_release': False, 'files': {}, 'prerequisites': {}}
    payload = {}
    for name in FILES:
        data = canonical((ROOT / name).read_bytes())
        old = subprocess.run(['git', 'show', commit + ':' + name], cwd=ROOT, capture_output=True, check=False)
        manifest['files'][name] = {
            'sha256': digest(data), 'base_sha256': digest(old.stdout) if old.returncode == 0 else None,
            'deploy': not name.startswith('docs/'),
        }
        payload['files/' + name] = data
    for name in PREREQUISITES:
        base = subprocess.check_output(['git', 'show', commit + ':' + name], cwd=ROOT)
        if digest((ROOT / name).read_bytes()) != digest(base):
            raise RuntimeError('Unreviewed dependency change: ' + name)
        manifest['prerequisites'][name] = digest(base)
    payload['check-upload.py'] = canonical((ROOT / 'scripts/check-portal-v2-upload.py').read_bytes())
    manifest['snapshot'] = hashlib.sha256(json.dumps(
        {'manifest': manifest, 'checker_sha256': digest(payload['check-upload.py'])}, sort_keys=True,
    ).encode()).hexdigest()[:12]
    payload['manifest.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    name = 'csatoj-portal-v2-' + manifest['snapshot']
    destination = ROOT / '.review/releases' / (name + '.tar.gz')
    destination.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=buffer, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w') as archive:
            for relative, data in sorted(payload.items()):
                info = tarfile.TarInfo(name + '/' + relative)
                info.size, info.mode = len(data), 0o644
                archive.addfile(info, io.BytesIO(data))
    data = buffer.getvalue()
    if destination.exists() and destination.read_bytes() != data:
        raise RuntimeError('Existing archive differs')
    destination.write_bytes(data)
    sha256 = write_checksum(destination)
    print(json.dumps({'archive': str(destination), 'directory': name, 'sha256': sha256,
                      'bytes': len(data), 'files': len(payload), 'committed_release': False}, indent=2))


if __name__ == '__main__':
    build()
