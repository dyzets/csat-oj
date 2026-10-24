"""Validate a Windows-written sidecar using the Linux sha256sum contract."""
import hashlib
import runpy
import shutil
import subprocess
import tempfile
from pathlib import Path


def main():
    write_checksum = runpy.run_path(str(Path(__file__).with_name('build-portal-v2-upload.py')))['write_checksum']
    workspace = Path(__file__).resolve().parents[1]
    scratch = workspace / '.review'
    scratch.mkdir(exist_ok=True)
    assert scratch.resolve().is_relative_to(workspace)
    with tempfile.TemporaryDirectory(prefix='csat-checksum-', dir=scratch) as directory:
        archive = Path(directory) / 'csatoj-fixture.tar.gz'
        archive.write_bytes(b'Windows to Linux checksum fixture\r\n\x00\xff')
        write_checksum(archive)
        sidecar = archive.with_suffix('.gz.sha256')
        raw = sidecar.read_bytes()
        assert b'\r' not in raw and raw.endswith(b'\n')
        digest, filename = raw[:-1].decode('ascii').split('  ', 1)
        assert filename == archive.name
        assert digest == hashlib.sha256((Path(directory) / filename).read_bytes()).hexdigest()
        executable = shutil.which('sha256sum')
        if executable:
            subprocess.run([executable, '--check', sidecar.name], cwd=directory, check=True)
        else:
            print('LF and exact filename/hash verified; GNU sha256sum check runs on Linux CI.')


if __name__ == '__main__':
    main()
