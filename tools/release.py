"""Validate both manifests, test the installer and build a GitHub release."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

import yaml
import install

root = Path(__file__).resolve().parents[1]


def read(path):
    return (root / path).read_text(encoding='utf8')


def check(condition, message):
    if not condition:
        raise ValueError(message)


plugin = json.loads(read('.claude-plugin/plugin.json'))
market = json.loads(read('.claude-plugin/marketplace.json'))
name = plugin['name']
tag = 'v' + plugin['version']
install.version(tag)
check(re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', name), 'Invalid name')
check(market['name'] == name and market['plugins'][0]['name'] == name, 'Wrong marketplace')
check(plugin['version'] == market['plugins'][0]['version'], 'Manifest versions differ')
check(plugin['skills'] == f'./skills/{name}/', 'Wrong skill path')
if len(sys.argv) > 1:
    check(sys.argv[1] == tag, 'Tag does not match version')
skill = root / 'skills' / name
doc = (skill / 'SKILL.md').read_text(encoding='utf8')
header = yaml.safe_load(doc.split('---', 2)[1])
check(header['name'] == name and 0 < len(header['description'].strip()) <= 1024, 'Invalid skill metadata')
check(header.get('metadata', {}).get('version', plugin['version']) == plugin['version'], 'Skill version mismatch')
for ref in re.findall(r'references/[\w.-]+\.md', doc):
    check((skill / ref).is_file(), f'Missing {ref}')
notes = read('CHANGELOG.md').split('\n## ')[1]
check(notes.splitlines()[0].split()[0] == plugin['version'], 'Update CHANGELOG.md first')
notes = notes.split('\n', 1)[1].strip()
check(notes, 'Missing release notes')
if (root / 'tests/smoke.py').exists():
    subprocess.run([sys.executable, '-B', '-X', 'utf8', 'tests/smoke.py'], cwd=root, check=True)

# Only tracked files from the skill itself and the license notices may enter the archive.
paths = subprocess.check_output(['git', 'ls-files', '-z', '--', f'skills/{name}/'], cwd=root)
files = {}
for path in paths.decode().strip('\0').split('\0'):
    src = root / path
    rel = src.relative_to(skill)
    if rel.parts[0] == 'evals':
        continue
    check(not any(p.startswith('.') or p == '__pycache__' for p in rel.parts), path)
    check(not install.linked(src) and skill in src.resolve().parents, path)
    check(not src.name.endswith(('.pyc', '.log', '.skill')) and '.local.' not in src.name, path)
    files[rel.as_posix()] = src
if 'LICENSE.txt' not in files:
    files.setdefault('LICENSE', root / 'LICENSE')
files.setdefault('NOTICE', root / 'NOTICE')
out = root / 'dist'
out.mkdir(exist_ok=True)
archive = out / (name + '.skill')
with zipfile.ZipFile(archive, 'w') as z:
    for rel, src in sorted(files.items()):
        info = zipfile.ZipInfo(f'{name}/{rel}')
        info.external_attr = 0o100644 << 16
        z.writestr(info, src.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
blob = archive.read_bytes()
checksum = hashlib.sha256(blob).hexdigest()
(out / 'SHA256SUMS').write_text(f'{checksum}  {archive.name}\n', encoding='utf8')
(out / 'notes.md').write_text(notes + '\n', encoding='utf8')

# Exercise a complete offline install, update, and refusal to overwrite local edits.
with tempfile.TemporaryDirectory() as tmp:
    install.ROOT = Path(tmp)
    install.fetch = lambda url: blob
    def simulate(release, expected=checksum):
        install.latest = lambda n: (release, 'offline', expected)
        install.install(name)
    simulate('v0.0.1')
    simulate('v0.0.2')
    simulate('v0.0.2')
    entry = Path(tmp) / 'skills' / name / 'SKILL.md'
    check(entry.read_bytes() == (skill / 'SKILL.md').read_bytes(), 'Install failed')
    override = install.ROOT / 'skill-updates' / name / 'description.txt'
    override.write_text('Private description', encoding='utf8')
    simulate('v0.0.3')
    simulate('v0.0.4')
    assert yaml.safe_load(entry.read_text(encoding='utf8').split('---', 2)[1])['description'] == 'Private description'
    for message in ('Checksum mismatch', 'Local changes'):
        if message == 'Local changes':
            entry.write_text('edited', encoding='utf8')
        try:
            simulate('v0.0.5', 'invalid')
        except ValueError as exc:
            check(message in str(exc), str(exc))
        else:
            raise AssertionError(message)
    check(entry.read_bytes() == b'edited', 'Overwrote a local edit')
print(name, tag, checksum)
