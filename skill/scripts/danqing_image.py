#!/usr/bin/env python3
"""丹青 / Orca Danqing reusable image-generation helper.

Preferred route (Nano Banana):
    Local Antigravity CLI -> built-in `image-generator` subagent -> generate_image.
    Requires a signed-in Antigravity CLI (`agy --version` and `agy models` work).

Fallback route (OpenAI-compatible gpt-image relay):
    Local imagegen CLI -> OPENAI_BASE_URL / OPENAI_API_KEY -> gpt-image-2.6/2.5/2.
    `cli_run.py` (next to this script) lets 2.5/2.6 relay models use the same
    flexible size validation as gpt-image-2.

Supported sizes (final, ordered):
    auto, 1:1, 3:4, 4:3, 16:9, 9:16
    (pixel aliases: 1024x1024, 960x1280, 1280x960, 1536x864, 864x1536)

No API keys, cookies, or personal absolute paths are stored in this file.
Everything is configurable through CLI arguments and environment variables:
    DANQING_PROVIDER, DANQING_MODEL, DANQING_AGY_BIN / AGY_BIN,
    DANQING_IMAGEGEN_CLI, CODEX_HOME, DANQING_OUT_DIR,
    OPENAI_BASE_URL, OPENAI_API_KEY.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

MODEL_ID = "google-nano-banana"
PROMPT_PREFIX = (
    "Use the image-generator subagent for this and wait for it to finish. "
    "Do not copy, move or save the image yourself."
)

UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.I,
)
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}

SIZE_ORDER = ("auto", "1:1", "3:4", "4:3", "16:9", "9:16")
RATIO_TO_PIXEL = {
    "1:1": "1024x1024",
    "3:4": "960x1280",
    "4:3": "1280x960",
    "16:9": "1536x864",
    "9:16": "864x1536",
}
PIXEL_TO_RATIO = {pixel: ratio for ratio, pixel in RATIO_TO_PIXEL.items()}

QUOTA_RE = re.compile(
    r"usage limit|rate limit|quota|too many requests|\b429\b|RESOURCE_EXHAUSTED|"
    r"exhausted (?:your )?capacity|out of credits|credits? (exhausted|remaining)",
    re.I,
)
AUTH_RE = re.compile(
    r"not logged in|not signed in|log ?in again|sign ?in again|please (log|sign) ?in|"
    r"unauthori[sz]ed|\b401\b|authentication (failed|required)|invalid api key|"
    r"token (expired|revoked)|API_KEY_INVALID|unauthenticated",
    re.I,
)

# Discovery order used when the relay's /models endpoint is unavailable or
# returns no usable catalog. Only models actually listed are offered by Danqing.
AUTO_PRIORITY = (
    "gpt-image-2.6-sunburst",
    "gpt-image-2.5-sunburst",
    "gpt-image-2.6-flare",
    "gpt-image-2.5-flare",
    "gpt-image-2.5",
    "gpt-image-2",
)
MODEL_RE = re.compile(r"^gpt-image-[a-z0-9][a-z0-9._-]{0,63}$")

MESSAGES = {
    "empty-prompt": "提示词不能为空。",
    "invalid-size": (
        "不支持的尺寸；支持 自动、1:1、3:4、4:3、16:9、9:16"
        "（或 1024x1024、960x1280、1280x960、1536x864、864x1536）。"
    ),
    "bad-ref": "参考图不存在或不是文件：{path}",
    "too-many-refs": "Nano Banana 最多使用 3 张参考图；请移除多余图片或换用 OpenAI 中转。",
    "too-many-refs-openai": "参考图最多 16 张。",
    "too-long": "Nano Banana 提示词过长；请缩短后重试。",
    "unavailable": (
        "未找到或无法使用本机 Antigravity CLI。请确认 agy 已安装并登录，"
        "或用 DANQING_AGY_BIN / AGY_BIN 指定路径；也可改用 --provider openai。"
    ),
    "signed-out": "Antigravity 尚未登录；请先在 Orca 的 Antigravity 账户中登录后重试。",
    "usage-limit": "Nano Banana 额度或频率受限（429 / RESOURCE_EXHAUSTED），请稍后重试。",
    "timed-out": "Nano Banana 生成超时，请稍后重试。",
    "refused": "Nano Banana 没有生成图片（可能被安全策略拒绝），请调整提示词后重试。",
    "no-image": "Nano Banana 没有返回可保存的图片。",
    "failed": "Nano Banana 生成失败，请稍后重试。",
    "openai-config": (
        "当前接口配置不完整（缺少 OPENAI_BASE_URL 或 OPENAI_API_KEY）；"
        "请检查本机环境变量，脚本不会打印密钥。"
    ),
    "cli-missing": (
        "未找到已安装的 imagegen CLI；可用 DANQING_IMAGEGEN_CLI 或 CODEX_HOME 指定，"
        "或改用 Antigravity 路线。"
    ),
    "bad-model": "不支持的模型或路线组合；gpt-image-* 走 OpenAI 中转，google-nano-banana 走 Antigravity。",
    "all-rejected": "所有候选模型均被上游拒绝。",
    "service-unavailable": "图像接口暂时不可用（中转暂无可用账号），请检查配置或稍后重试。",
    "openai-timeout": "图像接口超时，未自动切换模型。",
    "openai-failed": "图像接口调用失败，请检查配置或稍后重试。",
    "openai-no-image": "接口没有返回可保存的 PNG。",
    "output-exists": "输出文件已存在：{path}；请换一个路径或加 --force。",
    "write-failed": "写入输出文件失败：{path}",
    "invalid-provider": "不支持的 provider；可选 auto、antigravity、openai。",
}


class GenError(Exception):
    def __init__(self, code, message=None):
        self.code = code
        self.message = message if message is not None else MESSAGES.get(code, code)
        super().__init__(self.message)


def _creationflags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _decode(value):
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    return str(value)


def normalize_size(value):
    """Return one of SIZE_ORDER or raise ValueError for unsupported values."""
    raw = re.sub(r"\s+", "", str(value if value is not None else "auto")).lower()
    raw = raw.replace("×", "x").replace("＊", "x").replace("*", "x").replace("：", ":")
    if raw == "auto":
        return "auto"
    if raw in RATIO_TO_PIXEL:
        return raw
    if raw in PIXEL_TO_RATIO:
        return PIXEL_TO_RATIO[raw]
    raise ValueError(MESSAGES["invalid-size"])


def size_to_pixel(size):
    """Map a canonical ratio option to the OpenAI CLI pixel argument."""
    return RATIO_TO_PIXEL.get(size, "auto")


def compose_antigravity_prompt(prompt, refs, size):
    """Build the exact prompt text passed to `agy -p`."""
    parts = [PROMPT_PREFIX]
    refs = list(refs or [])
    if refs:
        quoted = ", ".join('"' + str(Path(p).expanduser()) + '"' for p in refs)
        parts.append(f"Use these reference image files as input: {quoted}.")
    if size and size != "auto":
        parts.append(f"Use a {size} aspect ratio.")
    parts.append(prompt.strip())
    return " ".join(parts)


def find_agy(explicit=None):
    candidates = []
    if explicit:
        candidates.append(explicit)
    for key in ("DANQING_AGY_BIN", "AGY_BIN"):
        value = os.environ.get(key)
        if value:
            candidates.append(value)
    which = shutil.which("agy")
    if which:
        candidates.append(which)
    home = Path.home()
    for name in ("agy.exe", "agy"):
        candidates.append(str(home / ".gemini" / "bin" / name))
    if os.name != "nt":
        candidates.extend([
            "/opt/homebrew/bin/agy",
            "/usr/local/bin/agy",
            str(home / ".local" / "bin" / "agy"),
        ])
    for candidate in candidates:
        path = Path(candidate).expanduser()
        if path.is_file():
            return str(path)
    return None


def _run_quiet(args, timeout):
    try:
        return subprocess.run(
            args,
            capture_output=True,
            timeout=timeout,
            creationflags=_creationflags(),
        )
    except Exception:
        return None


def check_antigravity_availability(exe=None):
    """Probe that the local Antigravity CLI runs and can fetch its signed-in models."""
    exe = exe or find_agy()
    if not exe:
        return {"available": False, "reason": "cli-missing"}
    config_home = Path.home() / ".gemini" / "antigravity-cli"
    if not config_home.is_dir():
        return {"available": False, "reason": "not-configured"}
    version = _run_quiet([exe, "--version"], 5)
    if version is None or version.returncode != 0:
        return {"available": False, "reason": "cli-error"}
    models = _run_quiet([exe, "models"], 10)
    if models is None or models.returncode != 0 or not models.stdout.strip():
        return {"available": False, "reason": "not-signed-in"}
    return {"available": True, "reason": None}


def _availability_error(reason):
    if reason in ("not-configured", "not-signed-in"):
        return GenError("signed-out")
    return GenError("unavailable")


def parse_ids(stdout):
    """Extract conversation / subagent ids from Antigravity's NDJSON output."""
    ids = []

    def add(value):
        if isinstance(value, str) and UUID_RE.fullmatch(value) and value not in ids:
            ids.append(value)

    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except Exception:
            continue
        if not isinstance(event, dict):
            continue
        add(event.get("conversation_id"))
        result = event.get("result")
        if isinstance(result, dict):
            add(result.get("conversation_id"))
        update = event.get("step_update")
        if isinstance(update, dict):
            info = update.get("subagent_info")
            if isinstance(info, dict):
                for sub in info.get("subagents") or []:
                    if isinstance(sub, dict):
                        add(sub.get("conversation_id"))
    return ids


def collect_error_text(stdout, stderr):
    """Collect error-bearing text; nested subagent errors may sit inside a SUCCESS result."""
    parts = []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except Exception:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("event") == "error" or event.get("type") == "error":
            parts.append(json.dumps(event, ensure_ascii=False))
        result = event.get("result")
        if isinstance(result, dict):
            if result.get("status") not in (None, "SUCCESS"):
                parts.append(json.dumps(result, ensure_ascii=False))
            elif isinstance(result.get("response"), str):
                parts.append(result["response"])
    parts.append(stderr or "")
    return " ".join(parts)


def pick_image(brain_root, ids, started_ms):
    """Return the newest image created for these sessions after started_ms."""
    candidates = []
    for cid in ids:
        folder = brain_root / cid
        if not folder.is_dir():
            continue
        for path in folder.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXT:
                continue
            rel = path.relative_to(folder)
            if any(part.startswith(".") for part in rel.parts[:-1]):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            if stat.st_size <= 0 or stat.st_size > 10 * 1024 * 1024:
                continue
            if stat.st_mtime < started_ms / 1000 - 3:
                continue
            candidates.append((stat.st_mtime, path))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def _run_agy(exe, text, timeout, print_timeout, cwd):
    cmd = [
        exe,
        "-p",
        text,
        "--output-format",
        "stream-json",
        "--print-timeout",
        f"{print_timeout:g}s",
    ]
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        timeout=timeout,
        creationflags=_creationflags(),
    )


def _error_from_agy_text(out, err):
    text_err = collect_error_text(out, err)
    if QUOTA_RE.search(text_err):
        return GenError("usage-limit")
    if AUTH_RE.search(text_err):
        return GenError("signed-out")
    return GenError("failed")


def generate_antigravity(prompt, refs, size, agy=None, timeout=250, print_timeout=230,
                         keep_conversation=False):
    """Generate one image through the Antigravity CLI image-generator subagent."""
    prompt = (prompt or "").strip()
    if not prompt:
        raise GenError("empty-prompt")
    if len(prompt) > 15000:
        raise GenError("too-long")
    refs = list(refs or [])
    if len(refs) > 3:
        raise GenError("too-many-refs")
    resolved_refs = []
    for ref in refs:
        path = Path(ref).expanduser()
        if not path.is_file():
            raise GenError("bad-ref", MESSAGES["bad-ref"].format(path=path))
        resolved_refs.append(str(path.resolve()))
    refs = resolved_refs
    text = compose_antigravity_prompt(prompt, refs, size)
    if len(text) > 16000:
        raise GenError("too-long")

    exe = find_agy(agy)
    if not exe:
        raise GenError("unavailable")

    home = Path.home()
    brain_root = home / ".gemini" / "antigravity-cli" / "brain"
    conv_root = home / ".gemini" / "antigravity-cli" / "conversations"
    before_brain = {p.name for p in brain_root.iterdir()} if brain_root.is_dir() else set()
    before_conv = {p.name for p in conv_root.iterdir()} if conv_root.is_dir() else set()
    started_ms = int(time.time() * 1000)
    tmp = Path(tempfile.mkdtemp(prefix="danqing-agy-"))
    created_ids = []
    proc = None
    timed_out = False
    out = err = ""
    try:
        try:
            proc = _run_agy(exe, text, timeout, print_timeout, tmp)
            out = _decode(proc.stdout)
            err = _decode(proc.stderr)
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            out = _decode(getattr(exc, "stdout", ""))
            err = _decode(getattr(exc, "stderr", ""))
        except OSError:
            raise GenError("unavailable")
        created_ids = parse_ids(out)
        if timed_out:
            raise GenError("timed-out")
        if proc is None or proc.returncode != 0:
            raise _error_from_agy_text(out, err)
        image_path = pick_image(brain_root, created_ids, started_ms)
        if image_path is None:
            text_err = collect_error_text(out, err)
            if QUOTA_RE.search(text_err):
                raise GenError("usage-limit")
            if AUTH_RE.search(text_err):
                raise GenError("signed-out")
            if re.search(r"\bREFUSED\b", out):
                raise GenError("refused")
            raise GenError("no-image")
        try:
            data = image_path.read_bytes()
        except OSError:
            raise GenError("no-image")
        if not data or len(data) > 10 * 1024 * 1024:
            raise GenError("no-image")
        cid = created_ids[0] if created_ids else None
        return {"image": data, "ext": image_path.suffix.lower(), "conversation_id": cid}
    finally:
        if not keep_conversation:
            ids_to_clean = [cid for cid in created_ids if UUID_RE.fullmatch(cid)]
            for cid in ids_to_clean:
                if cid not in before_brain:
                    shutil.rmtree(brain_root / cid, ignore_errors=True)
                for suffix in (".db", ".db-wal", ".db-shm", ".db-journal"):
                    name = cid + suffix
                    if name not in before_conv:
                        try:
                            (conv_root / name).unlink()
                        except OSError:
                            pass
        shutil.rmtree(tmp, ignore_errors=True)


def _get_config(name):
    value = os.environ.get(name)
    if value:
        return value
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                return str(winreg.QueryValueEx(key, name)[0])
        except OSError:
            return ""
    return ""


def find_imagegen_cli(explicit=None):
    candidates = []
    if explicit:
        candidates.append(explicit)
    env_cli = os.environ.get("DANQING_IMAGEGEN_CLI")
    if env_cli:
        candidates.append(env_cli)
    codex_home = os.environ.get("CODEX_HOME") or str(Path.home() / ".codex")
    candidates.append(str(Path(codex_home) / "skills" / ".system" / "imagegen" / "scripts" / "image_gen.py"))
    for candidate in candidates:
        path = Path(candidate).expanduser()
        if path.is_file():
            return str(path)
    return None


def _openai_config():
    base = _get_config("OPENAI_BASE_URL").strip().rstrip("/")
    key = _get_config("OPENAI_API_KEY").strip()
    if not base or not key:
        raise GenError("openai-config")
    return base, key


def _same_endpoint_only():
    class SameEndpoint(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    return SameEndpoint()


def discover_openai_models(base, key):
    """Return sorted gpt-image model ids from /models, or None when unavailable."""
    try:
        url = urlsplit(base)
        if (
            (url.scheme != "https" and not (url.scheme == "http" and url.hostname in ("127.0.0.1", "::1", "localhost")))
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            return None
        request = Request(
            base + "/models",
            headers={"Authorization": "Bearer " + key, "Accept": "application/json"},
        )
        with build_opener(_same_endpoint_only()).open(request, timeout=12) as response:
            data = response.read(2_000_001)
        if len(data) > 2_000_000:
            return None
        obj = json.loads(data)
        if not isinstance(obj, dict) or not isinstance(obj.get("data"), list):
            return None
        ids = {
            row.get("id")
            for row in obj["data"]
            if isinstance(row, dict) and isinstance(row.get("id"), str)
        }
        return sorted(x for x in ids if MODEL_RE.match(x))
    except Exception:
        return None


def candidate_openai_models(model, base, key):
    """Return candidate model ids; a manual model never falls back."""
    if model and model != "auto":
        if not MODEL_RE.match(model):
            raise GenError("bad-model")
        return [model]
    listed = discover_openai_models(base, key) or []
    ordered = [x for x in AUTO_PRIORITY if x in listed]
    ordered += [x for x in listed if x not in ordered]
    if not ordered:
        ordered = list(AUTO_PRIORITY)
    return ordered


def model_rejected(message, model):
    """True only when the upstream explicitly rejects the model itself."""
    lines = [
        line
        for line in (message or "").splitlines()
        if re.match(
            r"^openai\.(?:BadRequestError|NotFoundError|PermissionDeniedError): Error code: (400|403|404|422)\b",
            line,
        )
    ]
    if not lines:
        return False
    line = lines[-1].lower()
    return bool(
        re.search(
            r"""['"]code['"]:\s*['"](?:model_not_found|unsupported_model|model_not_supported|invalid_model|model_access_denied)['"]""",
            line,
        )
        or (
            model.lower() in line
            and re.search(
                r"(?:model.{0,120}(?:does not exist|not (?:found|supported|available)|unknown model)|unsupported model|unknown model)",
                line,
            )
        )
    )


def service_unavailable(message):
    return bool(
        re.search(r"^openai\.\w+: Error code: 503\b", message or "", re.M)
        and "no available compatible accounts" in (message or "").lower()
    )


def map_openai_error(message):
    codes = re.findall(r"^openai\.\w+: Error code: (\d{3})\b", message or "", re.M)
    code = codes[-1] if codes else ""
    labels = {
        "401": "接口认证失败",
        "403": "接口拒绝了请求",
        "429": "接口限流或额度不足",
        "400": "接口未接受本次请求或所选参数",
        "422": "接口未接受本次请求或所选参数",
        "404": "接口未找到请求的资源",
        "503": "图像接口暂时不可用（中转暂无可用账号）",
    }
    reason = labels.get(code, "图像接口调用失败")
    if code == "503" and not service_unavailable(message):
        return GenError("openai-failed", "图像接口暂时不可用，请检查配置或稍后重试。")
    return GenError("openai-failed", reason + "，请检查配置或稍后重试。")


def _run_openai_cli(cli, wrapper, model, subcmd, prompt_path, pixel_size, refs, out_file,
                    timeout, base, key):
    entry = [sys.executable, str(wrapper), str(cli)] if wrapper else [sys.executable, str(cli)]
    cmd = [
        *entry,
        subcmd,
        "--model",
        model,
        "--no-augment",
        "--prompt-file",
        str(prompt_path),
        "--size",
        pixel_size,
        "--quality",
        "auto",
        "--background",
        "auto",
        "--n",
        "1",
        "--output-format",
        "png",
        "--out",
        str(out_file),
    ]
    for ref in refs:
        cmd += ["--image", str(Path(ref).expanduser())]
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["OPENAI_LOG"] = "error"
    env["OPENAI_BASE_URL"] = base
    env["OPENAI_API_KEY"] = key
    return subprocess.run(
        cmd,
        cwd=str(prompt_path.parent),
        env=env,
        capture_output=True,
        timeout=timeout,
        creationflags=_creationflags(),
    )


def generate_openai(prompt, refs, size, model="auto", cli=None, timeout=600):
    """Generate one image through the installed imagegen CLI and OpenAI-compatible relay."""
    prompt = (prompt or "").strip()
    if not prompt:
        raise GenError("empty-prompt")
    refs = list(refs or [])
    if len(refs) > 16:
        raise GenError("too-many-refs-openai")
    resolved_refs = []
    for ref in refs:
        path = Path(ref).expanduser()
        if not path.is_file():
            raise GenError("bad-ref", MESSAGES["bad-ref"].format(path=path))
        resolved_refs.append(str(path.resolve()))
    refs = resolved_refs
    if model == MODEL_ID:
        raise GenError("bad-model")

    base, key = _openai_config()
    cli_path = find_imagegen_cli(cli)
    if not cli_path:
        raise GenError("cli-missing")
    wrapper_path = Path(__file__).with_name("cli_run.py")
    wrapper = wrapper_path if wrapper_path.is_file() else None

    manual = bool(model and model != "auto")
    candidates = candidate_openai_models(model, base, key)
    pixel_size = size_to_pixel(size)
    subcmd = "edit" if refs else "generate"

    tmp = Path(tempfile.mkdtemp(prefix="danqing-openai-"))
    try:
        prompt_path = tmp / "prompt.txt"
        prompt_path.write_text(prompt, encoding="utf-8")
        out_file = tmp / "image.png"
        last_rejected = None
        for idx, candidate in enumerate(candidates):
            try:
                proc = _run_openai_cli(
                    cli_path,
                    wrapper,
                    candidate,
                    subcmd,
                    prompt_path,
                    pixel_size,
                    refs,
                    out_file,
                    timeout,
                    base,
                    key,
                )
            except subprocess.TimeoutExpired:
                raise GenError("openai-timeout")
            except OSError:
                raise GenError("openai-failed")
            if proc.returncode == 0:
                if not out_file.is_file():
                    raise GenError("openai-no-image")
                data = out_file.read_bytes()
                if not data:
                    raise GenError("openai-no-image")
                notice = None
                if not manual and idx > 0:
                    notice = f"已自动改用 {candidate} 生成。"
                return {
                    "image": data,
                    "ext": ".png",
                    "model": candidate,
                    "notice": notice,
                    "fallback": (not manual and idx > 0),
                }
            message = _decode(proc.stderr) + "\n" + _decode(proc.stdout)
            if not manual and model_rejected(message, candidate):
                last_rejected = candidate
                continue
            if service_unavailable(message):
                raise GenError("service-unavailable")
            raise map_openai_error(message)
        if last_rejected:
            raise GenError("all-rejected")
        raise GenError("openai-failed")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _png_info(data):
    if (
        len(data) >= 24
        and data[:8] == b"\x89PNG\r\n\x1a\n"
        and data[12:16] == b"IHDR"
    ):
        return "png", int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    return None


def _jpeg_info(data):
    if not data.startswith(b"\xff\xd8"):
        return None
    i = 2
    n = len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if i + 4 > n:
            break
        seg_len = int.from_bytes(data[i + 2:i + 4], "big")
        if seg_len < 2:
            break
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 9 <= n:
                height = int.from_bytes(data[i + 5:i + 7], "big")
                width = int.from_bytes(data[i + 7:i + 9], "big")
                return "jpeg", width, height
            break
        i += 2 + seg_len
    return "jpeg", None, None


def image_info(data):
    """Return (format, width, height) using only the standard library."""
    png = _png_info(data)
    if png:
        return png
    jpeg = _jpeg_info(data)
    if jpeg:
        return jpeg
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", None, None
    return None, None, None


def _auto_filename(ext):
    return f"danqing-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}{ext}"


def write_output(data, out_arg=None, force=False, ext_hint=None):
    """Write bytes to the requested file/directory and return (path, (fmt, w, h))."""
    fmt, width, height = image_info(data)
    ext = "." + fmt if fmt else (ext_hint or ".png")
    if out_arg:
        raw = str(out_arg)
        target = Path(raw).expanduser()
        is_dir = raw.endswith(("/", "\\")) or target.is_dir() or (not target.suffix)
        if is_dir:
            target.mkdir(parents=True, exist_ok=True)
            target = target / _auto_filename(ext)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
    else:
        out_dir = Path(os.environ.get("DANQING_OUT_DIR") or "danqing-output").expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / _auto_filename(ext)
    if target.exists() and not force:
        raise GenError("output-exists", MESSAGES["output-exists"].format(path=target))
    try:
        mode = "wb" if force else "xb"
        with target.open(mode) as handle:
            handle.write(data)
    except FileExistsError:
        raise GenError("output-exists", MESSAGES["output-exists"].format(path=target))
    except OSError:
        raise GenError("write-failed", MESSAGES["write-failed"].format(path=target))
    return target, (fmt, width, height)


def _read_prompt(args):
    if args.prompt is not None and args.prompt_file is not None:
        raise ValueError("--prompt 与 --prompt-file 只能二选一。")
    if args.prompt is not None:
        return args.prompt
    if args.prompt_file is not None:
        if args.prompt_file == "-":
            return sys.stdin.read()
        try:
            return Path(args.prompt_file).expanduser().read_text(encoding="utf-8")
        except OSError as exc:
            raise ValueError(f"无法读取提示词文件：{exc}")
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise ValueError("请提供 --prompt 或 --prompt-file（或通过标准输入传入提示词）。")


def _build_parser():
    parser = argparse.ArgumentParser(
        prog="danqing_image.py",
        description=(
            "丹青 / Orca Danqing 通用生图脚本：优先 Antigravity image-generator（Nano Banana），"
            "失败时可回退 OpenAI gpt-image 兼容中转。"
        ),
        epilog=(
            "尺寸：auto、1:1、3:4、4:3、16:9、9:16；也接受 1024x1024、960x1280、1280x960、"
            "1536x864、864x1536。凭据只从环境变量读取，不会被打印。"
        ),
    )
    parser.add_argument("--prompt", help="提示词正文")
    parser.add_argument("--prompt-file", help="从 UTF-8 文件读取提示词；用 - 读取标准输入")
    parser.add_argument("--ref", action="append", default=[], metavar="PATH", help="参考图路径，可重复")
    parser.add_argument("--size", default="auto", help="auto、1:1、3:4、4:3、16:9、9:16（或等价像素）")
    parser.add_argument(
        "--provider",
        choices=("auto", "antigravity", "openai"),
        default=os.environ.get("DANQING_PROVIDER", "auto"),
        help="路由；默认 auto：先 Antigravity，失败时若已配置则回退 OpenAI 中转",
    )
    parser.add_argument("--model", default=os.environ.get("DANQING_MODEL", ""), help="OpenAI 中转型号；auto 表示按目录自动选择")
    parser.add_argument("--out", help="输出文件或目录；默认 $DANQING_OUT_DIR 或 ./danqing-output")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的输出文件")
    parser.add_argument("--dry-run", action="store_true", help="只显示计划，不发起生成")
    parser.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    parser.add_argument("--timeout", type=float, default=None, help="单次生成超时秒数（默认 Antigravity 250 / OpenAI 600）")
    parser.add_argument("--print-timeout", type=float, default=230.0, help="Antigravity --print-timeout 秒数（默认 230）")
    parser.add_argument("--agy", help="agy 可执行文件路径")
    parser.add_argument("--imagegen-cli", help="已安装的 imagegen image_gen.py 路径")
    parser.add_argument("--keep-conversation", action="store_true", help="保留 Antigravity 本次新建的会话记录（默认清理）")
    return parser


def _plan(args, prompt, refs, size, provider, model):
    ratio = None if size == "auto" else size
    plan = {
        "ok": True,
        "dry_run": True,
        "provider": provider,
        "size": size,
        "pixel_size": size_to_pixel(size),
        "refs": [str(Path(r).expanduser()) for r in refs],
        "prompt": prompt,
    }
    routes = []
    if provider == "antigravity" or model == MODEL_ID:
        exe = find_agy(args.agy)
        routes.append(
            {
                "provider": "antigravity",
                "model": MODEL_ID,
                "agy": exe or "<agy not found>",
                "prompt_text": compose_antigravity_prompt(prompt, refs, size),
                "timeout": args.timeout or 250,
                "print_timeout": args.print_timeout,
            }
        )
    elif provider == "openai" or (model and model != "auto"):
        cli = find_imagegen_cli(args.imagegen_cli)
        candidates = [model] if (model and model != "auto") else list(AUTO_PRIORITY)
        routes.append(
            {
                "provider": "openai",
                "model": candidates[0] if len(candidates) == 1 else "auto",
                "candidates": candidates,
                "imagegen_cli": cli or "<imagegen CLI not found>",
                "pixel_size": size_to_pixel(size),
                "timeout": args.timeout or 600,
            }
        )
    else:
        exe = find_agy(args.agy)
        routes.append(
            {
                "provider": "antigravity",
                "model": MODEL_ID,
                "agy": exe or "<agy not found>",
                "prompt_text": compose_antigravity_prompt(prompt, refs, ratio),
                "timeout": args.timeout or 250,
                "print_timeout": args.print_timeout,
            }
        )
        routes.append(
            {
                "provider": "openai",
                "model": "auto",
                "candidates": list(AUTO_PRIORITY),
                "imagegen_cli": find_imagegen_cli(args.imagegen_cli) or "<imagegen CLI not found>",
                "pixel_size": size_to_pixel(size),
                "timeout": args.timeout or 600,
                "note": "仅当 Antigravity 不可用或失败、且本机已配置 OPENAI_BASE_URL / OPENAI_API_KEY 时回退。",
            }
        )
    plan["routes"] = routes
    return plan


def _ensure_utf8_stdio():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv=None):
    _ensure_utf8_stdio()
    parser = _build_parser()
    args = parser.parse_args(argv)

    def fail(code, message, exit_code=1, attempts=None):
        payload = {"ok": False, "error": code, "message": message}
        if attempts:
            payload["attempts"] = attempts
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            print(f"错误：{message}", file=sys.stderr)
        return exit_code

    try:
        size = normalize_size(args.size)
    except ValueError as exc:
        return fail("invalid-size", str(exc), 2)

    try:
        prompt = _read_prompt(args).strip()
    except ValueError as exc:
        return fail("invalid-prompt", str(exc), 2)
    if not prompt:
        return fail("empty-prompt", MESSAGES["empty-prompt"], 2)

    refs = []
    for raw_ref in args.ref:
        path = Path(raw_ref).expanduser()
        if not path.is_file():
            return fail("bad-ref", MESSAGES["bad-ref"].format(path=path), 2)
        refs.append(str(path.resolve()))

    provider = (args.provider or "auto").strip().lower()
    if provider not in ("auto", "antigravity", "openai"):
        return fail("invalid-provider", MESSAGES["invalid-provider"], 2)
    model = (args.model or "").strip()
    if model == "auto":
        model = ""
    if provider == "antigravity" and model.startswith("gpt-image-"):
        return fail("bad-model", MESSAGES["bad-model"], 2)
    if provider == "openai" and model == MODEL_ID:
        return fail("bad-model", MESSAGES["bad-model"], 2)

    if args.dry_run:
        plan = _plan(args, prompt, refs, size, provider, model)
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0

    attempts = []
    started = time.time()

    def run_antigravity():
        exe = find_agy(args.agy)
        availability = check_antigravity_availability(exe)
        if not availability.get("available"):
            raise _availability_error(availability.get("reason"))
        result = generate_antigravity(
            prompt,
            refs,
            size,
            agy=exe,
            timeout=args.timeout or 250,
            print_timeout=args.print_timeout,
            keep_conversation=args.keep_conversation,
        )
        result.update({"provider": "antigravity", "model": MODEL_ID})
        return result

    def run_openai(model_name):
        result = generate_openai(
            prompt,
            refs,
            size,
            model=model_name or "auto",
            cli=args.imagegen_cli,
            timeout=args.timeout or 600,
        )
        result.update({"provider": "openai"})
        return result

    try:
        if provider == "antigravity":
            if model.startswith("gpt-image-"):
                raise GenError("bad-model")
            result = run_antigravity()
        elif provider == "openai":
            if model == MODEL_ID:
                raise GenError("bad-model")
            result = run_openai(model)
        else:
            if model.startswith("gpt-image-"):
                result = run_openai(model)
            elif model == MODEL_ID:
                result = run_antigravity()
            else:
                try:
                    result = run_antigravity()
                except GenError as antigravity_error:
                    attempts.append(
                        {
                            "provider": "antigravity",
                            "ok": False,
                            "error": antigravity_error.code,
                            "message": antigravity_error.message,
                        }
                    )
                    try:
                        _openai_config()
                        openai_ready = find_imagegen_cli(args.imagegen_cli) is not None
                    except GenError:
                        openai_ready = False
                    if not openai_ready:
                        raise antigravity_error
                    try:
                        result = run_openai("")
                    except GenError as openai_error:
                        attempts.append(
                            {
                                "provider": "openai",
                                "ok": False,
                                "error": openai_error.code,
                                "message": openai_error.message,
                            }
                        )
                        raise GenError(
                            "all-failed",
                            "Antigravity 与 OpenAI 中转均失败："
                            f"Antigravity：{antigravity_error.message}；"
                            f"OpenAI 中转：{openai_error.message}",
                        ) from openai_error
                    result["notice"] = (
                        f"Antigravity 生成失败（{antigravity_error.message}），"
                        "已自动改用 OpenAI gpt-image 中转。"
                    )
                    result["attempts"] = attempts + [
                        {"provider": "openai", "ok": True, "model": result.get("model")}
                    ]

        target, (fmt, width, height) = write_output(
            result["image"], args.out, force=args.force, ext_hint=result.get("ext")
        )
        elapsed = round(time.time() - started, 2)
        payload = {
            "ok": True,
            "provider": result.get("provider"),
            "model": result.get("model") or MODEL_ID,
            "size": size,
            "pixel_size": size_to_pixel(size) if result.get("provider") == "openai" else None,
            "path": str(target),
            "format": fmt or "unknown",
            "width": width,
            "height": height,
            "bytes": target.stat().st_size,
            "elapsed_seconds": elapsed,
            "refs": len(refs),
            "notice": result.get("notice"),
            "attempts": result.get("attempts", attempts),
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            if payload["notice"]:
                print(payload["notice"], file=sys.stderr)
            print(f"已生成：{target}")
            dims = f"{width}x{height}" if width and height else "未知像素"
            print(
                f"路由：{payload['provider']} · 模型：{payload['model']} · "
                f"请求尺寸：{size} · 实际：{dims} · 耗时：{elapsed}s"
            )
            if result.get("provider") == "openai":
                print(f"OpenAI 中转传参尺寸：{size_to_pixel(size)}")
        return 0
    except GenError as exc:
        return fail(exc.code, exc.message, 1, attempts)


if __name__ == "__main__":
    raise SystemExit(main())
