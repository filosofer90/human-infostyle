"""Install a public filosofer90 Agent Skill release. Python 3.10+, standard library."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import shutil
import subprocess
import tempfile
from urllib.request import Request, urlopen
import zipfile

OWNER = 'filosofer90'
ROOT = Path.home() / '.agents'
LIMIT = 32 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def version(tag):
    require(re.fullmatch(r'v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', tag), 'Invalid release tag')
    return tuple(map(int, tag[1:].split('.')))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def linked(p):
    return p.is_symlink() or bool(getattr(p.lstat(), 'st_file_attributes', 0) & 1024)


def inventory(folder):
    files = {}
    def fail(error):
        raise error

    for base, dirs, names in os.walk(folder, onerror=fail):
        for name in dirs + names:
            p = Path(base) / name
            require(not linked(p), f'Link found: {p}')
            if name in names:
                if p.parent.name == '__pycache__' and p.suffix == '.pyc':
                    continue
                require(p.is_file(), f'Not a file: {p}')
                files[p.relative_to(folder).as_posix()] = digest(p.read_bytes())
    return files


def fetch(url):
    with urlopen(Request(url, headers={'User-Agent': 'agent-skill-updater'}), timeout=30) as r:
        data = r.read(LIMIT + 1)
    require(len(data) <= LIMIT, 'Download too large')
    return data


def latest(name):
    api = f'https://api.github.com/repos/{OWNER}/{name}/releases/latest'
    release = json.loads(fetch(api))
    tag = release['tag_name']
    version(tag)
    require(not release['draft'] and not release['prerelease'], 'Expected stable release')
    asset = next((a for a in release['assets'] if a['name'] == name + '.skill'), None)
    require(asset and (asset.get('digest') or '').startswith('sha256:'), 'Missing release asset or digest')
    url = f'https://github.com/{OWNER}/{name}/releases/download/{tag}/{name}.skill'
    require(asset['browser_download_url'] == url, 'Unexpected download address')
    return tag, url, asset['digest'][7:]


def unpack(name, data, target):
    seen = set()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        require(len(entries) <= 1000 and sum(x.file_size for x in entries) <= LIMIT, 'Archive too large')
        for entry in entries:
            parts = entry.filename.split('/')
            require(len(parts) > 1 and parts[0] == name, 'Wrong archive root')
            require(not stat.S_ISLNK(entry.external_attr >> 16), 'Links not supported')
            for part in parts:
                require(re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9_.-]*', part) and not part.endswith('.'), 'Unsafe path')
                require(not re.fullmatch(r'CON|NUL|AUX|PRN|COM\d|LPT\d', part.split('.')[0], re.I), 'Device name')
            key = entry.filename.casefold()
            require(key not in seen, 'Duplicate filename')
            seen.add(key)
            (target / Path(*parts[1:])).parent.mkdir(parents=True, exist_ok=True)
            with (target / Path(*parts[1:])).open('xb') as f:
                f.write(archive.read(entry))
    require((target / 'SKILL.md').is_file(), 'Missing SKILL.md')


def customize(folder, override):
    if not override:
        return
    require(len(override) <= 1024 and not any(c in override for c in '\n<>'), 'Expected a one-line description')
    doc = folder / 'SKILL.md'
    before = doc.read_text(encoding='utf8')
    require(before.startswith('---\n'), 'Invalid frontmatter')
    header, rest = before[4:].split('\n---\n', 1)
    header, count = re.subn(r'(?m)^description:[^\n]*(?:\n[ \t]+[^\n]*)*',
                            lambda _: 'description: ' + json.dumps(override, ensure_ascii=False), header)
    require(count == 1, 'Expected one description')
    doc.write_bytes(('---\n' + header + '\n---\n' + rest).encode('utf8'))


def install(name, check=False):
    require(re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', name), 'Invalid skill name')
    dest = ROOT / 'skills' / name
    state = ROOT / 'skill-updates' / name
    state.mkdir(parents=True, exist_ok=True)
    dest.parent.mkdir(exist_ok=True)
    meta = state / 'installed.json'
    lock = state / 'lock'
    with lock.open('x'):
        pass
    try:
        old = json.loads(meta.read_text(encoding='utf8')) if meta.exists() else None

        def unchanged():
            if not old:
                require(not os.path.lexists(dest), f'Existing unmanaged directory: {dest}')
                return
            require(dest.is_dir() and not linked(dest) and inventory(dest) == old['files'],
                    'Local changes detected. Update skipped. Back up and reconcile your files.')

        unchanged()
        tag, url, expected = latest(name)
        local = state / 'description.txt'
        override = local.read_text(encoding='utf-8-sig').strip() if local.exists() else ''
        setting = digest(override.encode())
        if old and (version(tag) < version(old['tag']) or
                    (tag == old['tag'] and old.get('setting') == setting)):
            print(name, old['tag'], 'up to date')
            return
        if check:
            print(name, tag, 'available')
            return
        blob = fetch(url)
        require(digest(blob) == expected, 'Checksum mismatch')
        with tempfile.TemporaryDirectory(dir=state) as work:
            tmp = Path(work)
            ready = tmp / 'prepared'
            unpack(name, blob, ready)
            customize(ready, override)
            manifest = {'tag': tag, 'setting': setting, 'files': inventory(ready)}
            (tmp / 'manifest').write_text(json.dumps(manifest, indent=2), encoding='utf8')
            unchanged()
            backup = state / ('backup-' + tmp.name) if old else None
            if backup:
                require(not backup.exists(), 'Backup already exists')
                dest.rename(backup)
            try:
                ready.rename(dest)
                (tmp / 'manifest').replace(meta)
            except Exception:
                if not ready.exists():
                    dest.rename(ready)
                if backup:
                    backup.rename(dest)
                raise
        print(name, tag, 'installed in', dest)
    finally:
        lock.unlink()


def schedule(name, remove):
    require(re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', name), 'Invalid skill name')
    require(os.name == 'nt', 'For macOS and Linux see the cron example in README.md')
    task = 'AgentSkill-' + name
    if remove:
        subprocess.run(['schtasks.exe', '/Delete', '/TN', task, '/F'], check=True)
        return
    state = ROOT / 'skill-updates' / name
    script = state / 'install.py'
    if Path(__file__).resolve() != script.resolve():
        shutil.copyfile(__file__, script)
    exe = Path(sys.executable).with_name('pythonw.exe')
    require(exe.exists(), 'pythonw.exe is required for scheduled updates')
    command = subprocess.list2cmdline([str(exe), '-I', str(script), name])
    subprocess.run(['schtasks.exe', '/Create', '/TN', task, '/TR', command, '/SC', 'DAILY',
                    '/ST', '12:30', '/IT', '/RL', 'LIMITED', '/F'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('skill', help='Public repository name')
    parser.add_argument('--check', action='store_true', help='Check for a release without installing it')
    parser.add_argument('--auto', action='store_true', help='Enable daily Windows updates')
    parser.add_argument('--disable-auto', action='store_true', help='Remove daily Windows task')
    args = parser.parse_args()
    if sum([args.auto, args.disable_auto, args.check]) > 1:
        parser.error('Choose only one mode')
    try:
        if not args.disable_auto:
            install(args.skill, args.check)
        if args.auto or args.disable_auto:
            schedule(args.skill, args.disable_auto)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        sys.exit(f'{args.skill}: {exc}')
