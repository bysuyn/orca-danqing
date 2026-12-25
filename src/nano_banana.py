"""Google Nano Banana through the local Antigravity CLI image-generator subagent."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

MODEL_ID = 'google-nano-banana'
PREFIX = "Use the image-generator subagent for this and wait for it to finish. Do not copy, move or save the image yourself."
UUID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)
IMAGE_EXT = {'.png', '.jpg', '.jpeg', '.webp'}
SIZE_RATIO = {
    '1024x1024': '1:1', '1536x1024': '3:2', '1024x1536': '2:3',
    '1280x960': '4:3', '960x1280': '3:4', '1536x864': '16:9', '864x1536': '9:16',
    '2048x2048': '1:1', '3840x2160': '16:9',
}
QUOTA_RE = re.compile(r'usage limit|rate limit|quota|too many requests|\b429\b|RESOURCE_EXHAUSTED|exhausted (?:your )?capacity|out of credits|credits? (exhausted|remaining)', re.I)
AUTH_RE = re.compile(r'not logged in|not signed in|log ?in again|sign ?in again|please (log|sign) ?in|unauthori[sz]ed|\b401\b|authentication (failed|required)|invalid api key|token (expired|revoked)|API_KEY_INVALID|unauthenticated', re.I)


class NanoBananaError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def agy_binary():
    override = os.environ.get('STUDIO_AGY_BIN')
    if override:
        p = Path(override).expanduser()
        if p.is_file():
            return str(p)
    exe = shutil.which('agy')
    if exe:
        return exe
    home = Path.home() / '.gemini' / 'bin'
    candidates = [home / 'agy.exe', home / 'agy']
    if os.name != 'nt':
        # GUI-launched Orca on macOS/Linux may omit Homebrew or local bin directories from PATH.
        candidates.extend([
            Path('/opt/homebrew/bin/agy'),
            Path('/usr/local/bin/agy'),
            Path.home() / '.local' / 'bin' / 'agy',
        ])
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def antigravity_home():
    """Antigravity CLI state directory (override with STUDIO_AGY_HOME)."""
    override = os.environ.get('STUDIO_AGY_HOME')
    return Path(override).expanduser() if override else Path.home() / '.gemini' / 'antigravity-cli'


def _creationflags():
    return getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0


def _subprocess_env(exe=None):
    if os.name == 'nt':
        return None
    env = os.environ.copy()
    parts = [p for p in env.get('PATH', '').split(os.pathsep) if p]
    extras = []
    if exe:
        extras.append(str(Path(exe).parent))
    extras.extend(['/opt/homebrew/bin', '/usr/local/bin'])
    for d in extras:
        if d and d not in parts and Path(d).is_dir():
            parts.append(d)
    env['PATH'] = os.pathsep.join(parts)
    return env


def _run_quiet(args, timeout):
    try:
        return subprocess.run(
            args,
            capture_output=True,
            timeout=timeout,
            env=_subprocess_env(args[0] if args else None),
            creationflags=_creationflags(),
        )
    except Exception:
        return None


def availability():
    """Probe that the local Antigravity CLI runs and can fetch its signed-in models."""
    exe = agy_binary()
    if not exe:
        return {'available': False, 'reason': 'cli-missing'}
    config_home = antigravity_home()
    if not config_home.is_dir():
        return {'available': False, 'reason': 'not-configured'}
    version = _run_quiet([exe, '--version'], 5)
    if version is None or version.returncode != 0:
        return {'available': False, 'reason': 'cli-error'}
    models = _run_quiet([exe, 'models'], 10)
    if models is None or models.returncode != 0 or not models.stdout.strip():
        return {'available': False, 'reason': 'not-signed-in'}
    return {'available': True, 'reason': None}


def _ids_from_stdout(out):
    ids = []

    def add(x):
        if isinstance(x, str) and UUID_RE.fullmatch(x) and x not in ids:
            ids.append(x)

    for line in out.splitlines():
        line = line.strip()
        if not line.startswith('{'):
            continue
        try:
            event = json.loads(line)
        except Exception:
            continue
        if not isinstance(event, dict):
            continue
        add(event.get('conversation_id'))
        result = event.get('result')
        if isinstance(result, dict):
            add(result.get('conversation_id'))
        update = event.get('step_update')
        if isinstance(update, dict):
            info = update.get('subagent_info')
            if isinstance(info, dict):
                for sub in info.get('subagents') or []:
                    if isinstance(sub, dict):
                        add(sub.get('conversation_id'))
    return ids


def _error_text(out, stderr):
    parts = []
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith('{'):
            continue
        try:
            event = json.loads(line)
        except Exception:
            continue
        if not isinstance(event, dict):
            continue
        if event.get('event') == 'error' or event.get('type') == 'error':
            parts.append(json.dumps(event, ensure_ascii=False))
        result = event.get('result')
        if isinstance(result, dict):
            if result.get('status') not in (None, 'SUCCESS'):
                parts.append(json.dumps(result, ensure_ascii=False))
            elif isinstance(result.get('response'), str):
                # The image-generator subagent can report a nested quota/auth error while the outer result is SUCCESS.
                parts.append(result['response'])
    parts.append(stderr or '')
    return ' '.join(parts)


def _pick_image(brain_root, ids, started_ms):
    candidates = []
    for cid in ids:
        folder = brain_root / cid
        if not folder.is_dir():
            continue
        for p in folder.rglob('*'):
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXT:
                continue
            rel = p.relative_to(folder)
            if any(part.startswith('.') for part in rel.parts[:-1]):
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_size <= 0 or st.st_size > 10 * 1024 * 1024 or st.st_mtime < started_ms / 1000 - 3:
                continue
            candidates.append((st.st_mtime, p))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def generate(prompt, refs, size, timeout=250):
    """Return {'ok': True, 'image': bytes} or {'ok': False, 'error': code}."""
    exe = agy_binary()
    if not exe:
        return {'ok': False, 'error': 'unavailable'}
    refs = list(refs or [])
    if len(refs) > 3:
        return {'ok': False, 'error': 'too-many-refs'}
    parts = [PREFIX]
    if refs:
        parts.append('Use these reference image files as input: ' + ', '.join('"' + str(p) + '"' for p in refs) + '.')
    ratio = SIZE_RATIO.get(size)
    if ratio:
        parts.append(f'Use a {ratio} aspect ratio.')
    parts.append(prompt)
    text = ' '.join(parts)
    if len(text) > 16000:
        return {'ok': False, 'error': 'too-long'}

    agy_home = antigravity_home()
    brain_root = agy_home / 'brain'
    conv_root = agy_home / 'conversations'
    before_brain = {p.name for p in brain_root.iterdir()} if brain_root.is_dir() else set()
    before_conv = {p.name for p in conv_root.iterdir()} if conv_root.is_dir() else set()
    started_ms = int(time.time() * 1000)
    tmp = Path(tempfile.mkdtemp(prefix='image-studio-agy-'))
    created_ids = []
    proc = None
    timed_out = False
    out = err = ''
    try:
        cmd = [exe, '-p', text, '--output-format', 'stream-json', '--print-timeout', '230s']
        try:
            proc = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=timeout, env=_subprocess_env(exe), creationflags=_creationflags())
            out = proc.stdout.decode('utf-8', errors='replace')
            err = proc.stderr.decode('utf-8', errors='replace')
        except subprocess.TimeoutExpired as e:
            timed_out = True
            out = (e.stdout or b'').decode('utf-8', errors='replace') if isinstance(e.stdout, (bytes, bytearray)) else (e.stdout or '')
            err = (e.stderr or b'').decode('utf-8', errors='replace') if isinstance(e.stderr, (bytes, bytearray)) else (e.stderr or '')
        created_ids = _ids_from_stdout(out)
        if timed_out:
            return {'ok': False, 'error': 'timed-out'}
        if proc is None or proc.returncode != 0:
            text_err = _error_text(out, err)
            if QUOTA_RE.search(text_err):
                return {'ok': False, 'error': 'usage-limit'}
            if AUTH_RE.search(text_err):
                return {'ok': False, 'error': 'signed-out'}
            return {'ok': False, 'error': 'failed'}
        image_path = _pick_image(brain_root, created_ids, started_ms)
        if image_path is None:
            text_err = _error_text(out, err)
            if QUOTA_RE.search(text_err):
                return {'ok': False, 'error': 'usage-limit'}
            if AUTH_RE.search(text_err):
                return {'ok': False, 'error': 'signed-out'}
            if re.search(r'\bREFUSED\b', out):
                return {'ok': False, 'error': 'refused'}
            return {'ok': False, 'error': 'no-image'}
        try:
            data = image_path.read_bytes()
        except OSError:
            return {'ok': False, 'error': 'no-image'}
        if not data or len(data) > 10 * 1024 * 1024:
            return {'ok': False, 'error': 'no-image'}
        return {'ok': True, 'image': data}
    except OSError:
        return {'ok': False, 'error': 'unavailable'}
    finally:
        # Remove only the Antigravity conversation records created by this run.
        ids_to_clean = [i for i in created_ids if UUID_RE.fullmatch(i)]
        for cid in ids_to_clean:
            if cid not in before_brain:
                shutil.rmtree(brain_root / cid, ignore_errors=True)
            for ext in ('.db', '.db-wal', '.db-shm', '.db-journal'):
                name = cid + ext
                if name not in before_conv:
                    try:
                        (conv_root / name).unlink()
                    except OSError:
                        pass
        shutil.rmtree(tmp, ignore_errors=True)
