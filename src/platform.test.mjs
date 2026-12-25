import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import {
  resolveJobsRoot,
  macosClipboardArgs,
  pythonCandidates,
  resolvePython,
} from './platform.mjs';

test('resolveJobsRoot uses LOCALAPPDATA on Windows with tmpdir fallback', () => {
  const localAppData = path.win32.join('D:', 'Demo', 'AppData', 'Local');
  const tmpDir = path.win32.join('D:', 'Demo', 'Temp');
  assert.equal(
    resolveJobsRoot({platform: 'win32', env: {LOCALAPPDATA: localAppData}, tmpdir: tmpDir}),
    path.win32.join(localAppData, 'OrcaImageStudio', 'jobs-v2'),
  );
  assert.equal(
    resolveJobsRoot({platform: 'win32', env: {}, tmpdir: tmpDir}),
    path.win32.join(tmpDir, 'OrcaImageStudio', 'jobs-v2'),
  );
});

test('resolveJobsRoot uses Application Support on macOS', () => {
  assert.equal(
    resolveJobsRoot({platform: 'darwin', env: {}, homedir: '/Users/example', tmpdir: '/tmp'}),
    '/Users/example/Library/Application Support/OrcaImageStudio/jobs-v2',
  );
});

test('resolveJobsRoot uses XDG_DATA_HOME or ~/.local/share on Linux', () => {
  assert.equal(
    resolveJobsRoot({
      platform: 'linux',
      env: {XDG_DATA_HOME: '/home/example/custom-share'},
      homedir: '/home/example',
      tmpdir: '/tmp',
    }),
    '/home/example/custom-share/OrcaImageStudio/jobs-v2',
  );
  assert.equal(
    resolveJobsRoot({
      platform: 'linux',
      env: {},
      homedir: '/home/example',
      tmpdir: '/tmp',
    }),
    '/home/example/.local/share/OrcaImageStudio/jobs-v2',
  );
});

test('macosClipboardArgs passes file path safely as argv without quoting bugs', () => {
  const sample = '/Users/example/Pictures/My "Quotes" & 绘图-00000000-0000-0000-0000-000000000000-1.png';
  const args = macosClipboardArgs(sample);
  assert.deepEqual(args.slice(0, 7), [
    '-e', 'on run argv',
    '-e', 'set the clipboard to (read (POSIX file (item 1 of argv)) as «class PNGf»)',
    '-e', 'end run',
    '--',
  ]);
  assert.equal(args[7], sample);
  assert.equal(args.length, 8);
});

test('macosClipboardArgs rejects invalid or non-PNG paths', () => {
  for (const bad of ['', 'relative/a.png', '/tmp/a.jpg', '/tmp/a.png\nrm -rf /', '/tmp/a\0.png']) {
    assert.throws(() => macosClipboardArgs(bad));
  }
});

test('resolvePython honors STUDIO_PYTHON first', () => {
  const probed = [];
  const py = resolvePython({
    platform: 'darwin',
    env: {STUDIO_PYTHON: '/custom/venv/bin/python3', PATH: '/usr/bin'},
    isFile: () => true,
    hasPillow: (p) => { probed.push(p); return true; },
  });
  assert.equal(py, '/custom/venv/bin/python3');
  assert.equal(probed.length, 0);
});

test('resolvePython on macOS probes Homebrew candidates and prefers one with Pillow', () => {
  const existing = new Set([
    '/usr/bin/python3',
    '/opt/homebrew/bin/python3',
    '/opt/homebrew/bin/python3.12',
    '/usr/local/bin/python3',
  ]);
  const candidates = pythonCandidates({
    platform: 'darwin',
    env: {PATH: '/usr/bin:/bin'},
    isFile: (p) => existing.has(p),
  });
  assert.deepEqual(candidates, [
    '/opt/homebrew/bin/python3',
    '/opt/homebrew/bin/python3.12',
    '/usr/local/bin/python3',
    '/usr/bin/python3',
  ]);

  const picked = resolvePython({
    platform: 'darwin',
    env: {PATH: '/usr/bin:/bin'},
    isFile: (p) => existing.has(p),
    hasPillow: (p) => p === '/opt/homebrew/bin/python3.12',
  });
  assert.equal(picked, '/opt/homebrew/bin/python3.12');

  const fallback = resolvePython({
    platform: 'darwin',
    env: {PATH: '/usr/bin:/bin'},
    isFile: (p) => existing.has(p),
    hasPillow: () => false,
  });
  assert.equal(fallback, '/opt/homebrew/bin/python3');
});

test('resolvePython on Windows preserves LOCALAPPDATA discovery and Pillow preference', () => {
  const localAppData = path.win32.join('D:', 'Demo', 'AppData', 'Local');
  const py314 = path.win32.join(localAppData, 'Python', 'pythoncore-3.14-64', 'python.exe');
  const py312 = path.win32.join(localAppData, 'Programs', 'Python', 'Python312', 'python.exe');
  const existing = new Set([py314, py312]);
  const dirs = new Map([
    [path.win32.join(localAppData, 'Python'), ['pythoncore-3.14-64']],
    [path.win32.join(localAppData, 'Programs', 'Python'), ['Python312']],
  ]);
  const picked = resolvePython({
    platform: 'win32',
    env: {LOCALAPPDATA: localAppData, PATH: ''},
    isFile: (p) => existing.has(p),
    readDir: (d) => dirs.get(d) || [],
    hasPillow: (p) => p === py312,
  });
  assert.equal(picked, py312);
});
