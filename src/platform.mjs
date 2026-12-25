import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {spawnSync} from 'node:child_process';

export const MACOS_CLIPBOARD_SCRIPT = [
  'on run argv',
  'set the clipboard to (read (POSIX file (item 1 of argv)) as «class PNGf»)',
  'end run',
];

export function resolveJobsRoot({
  platform = process.platform,
  env = process.env,
  homedir = os.homedir(),
  tmpdir = os.tmpdir(),
} = {}) {
  const pathApi = platform === 'win32' ? path.win32 : path.posix;
  if (platform === 'win32') {
    return pathApi.join(env.LOCALAPPDATA || tmpdir, 'OrcaImageStudio', 'jobs-v2');
  }
  if (platform === 'darwin') {
    const base = homedir ? pathApi.join(homedir, 'Library', 'Application Support') : tmpdir;
    return pathApi.join(base, 'OrcaImageStudio', 'jobs-v2');
  }
  const xdg = typeof env.XDG_DATA_HOME === 'string' ? env.XDG_DATA_HOME.trim() : '';
  const base = xdg || (homedir ? pathApi.join(homedir, '.local', 'share') : tmpdir);
  return pathApi.join(base, 'OrcaImageStudio', 'jobs-v2');
}

export function macosClipboardArgs(filePath) {
  if (
    typeof filePath !== 'string' ||
    !filePath ||
    !path.posix.isAbsolute(filePath) ||
    !filePath.toLowerCase().endsWith('.png') ||
    /[\0\r\n]/.test(filePath)
  ) {
    throw new Error('无效的 PNG 文件路径');
  }
  return [
    '-e', MACOS_CLIPBOARD_SCRIPT[0],
    '-e', MACOS_CLIPBOARD_SCRIPT[1],
    '-e', MACOS_CLIPBOARD_SCRIPT[2],
    '--',
    filePath,
  ];
}

function defaultIsFile(p) {
  try {
    return fs.statSync(p).isFile();
  } catch {
    return false;
  }
}

function defaultReadDir(p) {
  try {
    return fs.readdirSync(p);
  } catch {
    return [];
  }
}

function defaultHasPillow(exe) {
  try {
    const res = spawnSync(exe, ['-B', '-c', 'import PIL'], {
      windowsHide: true,
      timeout: 4000,
      stdio: 'ignore',
    });
    return res.status === 0;
  } catch {
    return false;
  }
}

export function pythonCandidates({
  platform = process.platform,
  env = process.env,
  isFile = defaultIsFile,
  readDir = defaultReadDir,
} = {}) {
  const pathApi = platform === 'win32' ? path.win32 : path.posix;
  const delim = platform === 'win32' ? ';' : ':';
  const seen = new Set();
  const out = [];
  const add = (candidate) => {
    if (!candidate) return;
    const key = platform === 'win32' ? candidate.toLowerCase() : candidate;
    if (seen.has(key)) return;
    if (isFile(candidate)) {
      seen.add(key);
      out.push(candidate);
    }
  };
  const addFromPath = (names, filterDir = null) => {
    for (const dir of (env.PATH || '').split(delim)) {
      if (!dir) continue;
      if (filterDir && !filterDir(dir)) continue;
      for (const name of names) {
        add(pathApi.join(dir, name));
      }
    }
  };

  if (platform === 'win32') {
    const local = env.LOCALAPPDATA;
    if (local) {
      for (const base of [pathApi.join(local, 'Python'), pathApi.join(local, 'Programs', 'Python')]) {
        const dirs = [...readDir(base)].sort().reverse();
        for (const dir of dirs) {
          add(pathApi.join(base, dir, 'python.exe'));
        }
      }
    }
    addFromPath(['python.exe', 'py.exe']);
    return out;
  }

  if (platform === 'darwin') {
    addFromPath(['python3', 'python'], (dir) => dir !== '/usr/bin');
    for (const candidate of [
      '/opt/homebrew/bin/python3',
      '/opt/homebrew/bin/python3.13',
      '/opt/homebrew/bin/python3.12',
      '/opt/homebrew/bin/python3.11',
      '/opt/homebrew/bin/python3.10',
      '/usr/local/bin/python3',
      '/usr/local/bin/python3.13',
      '/usr/local/bin/python3.12',
      '/usr/local/bin/python3.11',
      '/Library/Frameworks/Python.framework/Versions/Current/bin/python3',
    ]) {
      add(candidate);
    }
    addFromPath(['python3', 'python'], (dir) => dir === '/usr/bin');
    add('/usr/bin/python3');
    return out;
  }

  addFromPath(['python3', 'python']);
  for (const candidate of ['/usr/local/bin/python3', '/usr/bin/python3']) {
    add(candidate);
  }
  return out;
}

export function resolvePython({
  platform = process.platform,
  env = process.env,
  isFile = defaultIsFile,
  readDir = defaultReadDir,
  hasPillow = defaultHasPillow,
} = {}) {
  const explicit = env.STUDIO_PYTHON || env.PYTHON;
  if (explicit) return explicit;
  const candidates = pythonCandidates({platform, env, isFile, readDir});
  if (candidates.length === 0) {
    return platform === 'win32' ? 'py' : 'python3';
  }
  if (candidates.length === 1) {
    return candidates[0];
  }
  for (const candidate of candidates) {
    if (hasPillow(candidate)) {
      return candidate;
    }
  }
  return candidates[0];
}
