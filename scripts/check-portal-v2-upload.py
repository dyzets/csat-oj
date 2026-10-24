"""Read-only preflight for the explicitly packaged Portal v2 working-tree snapshot."""
import argparse
import hashlib
import json
import sys
from pathlib import Path, PurePosixPath


def digest(data):
    return hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest()


def child(root, name):
    parts = PurePosixPath(name).parts
    if not parts or PurePosixPath(name).is_absolute() or '..' in parts or '\\' in name:
        raise ValueError('Invalid manifest path')
    candidate = root.joinpath(*parts)
    if not candidate.resolve().is_relative_to(root.resolve()):
        raise ValueError('Path outside expected directory: ' + name)
    return candidate


def check(bundle, site):
    manifest = json.loads((bundle / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['kind'] != 'portal-v2-working-tree-overlay':
        raise ValueError('Unsupported bundle')
    problems = []
    for name, entry in manifest['files'].items():
        source = child(bundle / 'files', name)
        if not source.is_file() or digest(source.read_bytes()) != entry['sha256']:
            problems.append('PACKAGE_MISMATCH ' + name)
            continue
        target = child(site, name)
        if entry['deploy']:
            if target.is_file():
                if digest(target.read_bytes()) not in (entry['sha256'], entry['base_sha256']):
                    problems.append('SERVER_MODIFIED ' + name)
            elif target.exists() or entry['base_sha256'] is not None:
                problems.append('SERVER_MISSING_OR_INVALID ' + name)
    for name, expected in manifest['prerequisites'].items():
        target = child(site, name)
        if not target.is_file() or digest(target.read_bytes()) != expected:
            problems.append('PREREQUISITE_MISMATCH ' + name)
    for name in ('manage.py', 'dmoj/local_settings.py'):
        if not child(site, name).is_file():
            problems.append('SERVER_MISSING ' + name)
    print('BASE_COMMIT ' + manifest['base_commit'])
    print('SNAPSHOT ' + manifest['snapshot'])
    for problem in problems:
        print(problem)
    print('UPLOAD_CHECK_FAILED' if problems else 'UPLOAD_CHECK_OK')
    print('Read-only check: no files installed, migrations applied, or services restarted.')
    return bool(problems)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, default=Path('/home/csat/site-vnoj'))
    args = parser.parse_args()
    try:
        sys.exit(check(Path(__file__).resolve().parent, args.site))
    except (OSError, ValueError, KeyError) as error:
        sys.exit('UPLOAD_CHECK_FAILED: ' + str(error))
