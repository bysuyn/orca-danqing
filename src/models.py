"""Read only the configured OpenAI-compatible model catalogue; never follow redirects."""
import json
import os
import re
import sys
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit

import nano_banana

PRIMARY = 'gpt-image-2.6-sunburst'
FALLBACK = 'gpt-image-2.5-sunburst'
KNOWN = (PRIMARY, 'gpt-image-2.6-flare', FALLBACK, 'gpt-image-2.5-flare')
EXTRA_KNOWN = ('gpt-image-2.5', 'gpt-image-2')
CATALOG_IDS = KNOWN + EXTRA_KNOWN
AUTO_PRIORITY = (PRIMARY, FALLBACK, 'gpt-image-2.6-flare', 'gpt-image-2.5-flare', 'gpt-image-2.5', 'gpt-image-2')
GOOGLE_MODEL_ID = nano_banana.MODEL_ID
# Default model marked as tested; other catalog models are offered but untested.
TESTED = (PRIMARY,)
MODEL_RE = re.compile(r'^gpt-image-[a-z0-9][a-z0-9._-]{0,63}$')
GOOGLE_RE = re.compile(r'(?:^|[/._-])(?:gemini|imagen|google|nano|banana)', re.I)
IMAGEISH_RE = re.compile(r'(?:image|imagen|banana|dall|flux|seedream|kolors)', re.I)


def config():
    env = os.environ.copy()
    for key in ('OPENAI_BASE_URL', 'OPENAI_API_KEY'):
        if not env.get(key) and sys.platform == 'win32':
            import winreg
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
                    env[key] = winreg.QueryValueEx(k, key)[0]
            except OSError:
                pass
        if not env.get(key):
            raise ValueError('missing config')
    return env


def _flag(name):
    if os.environ.get(name):
        return True
    if sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
                return bool(winreg.QueryValueEx(k, name)[0])
        except OSError:
            return False
    return False


def google_credentials_configured():
    return any(_flag(k) for k in ('GEMINI_API_KEY', 'GOOGLE_API_KEY', 'GOOGLE_APPLICATION_CREDENTIALS'))


class SameEndpoint(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _empty(error, google_status):
    return {
        'available': False, 'error': error, 'ids': [], 'known': list(KNOWN),
        'primary': False, 'fallback': False, 'autoOrder': [], 'tested': [],
        'otherImageIds': [], 'googleImageIds': [], 'googleChatIds': [],
        'minimaxImageListed': False, 'googleCredentialConfigured': google_credentials_configured(),
        'cliSupportsGoogleImage': False,
        'googleNanoBanana': google_status,
    }


def discover():
    gcred = google_credentials_configured()
    google_status = {**nano_banana.availability(), 'id': GOOGLE_MODEL_ID}
    try:
        env = config()
    except ValueError:
        return _empty('config', google_status)
    base = env.get('OPENAI_BASE_URL', '').rstrip('/')
    key = env.get('OPENAI_API_KEY', '')
    if not base or not key:
        return _empty('config', google_status)
    try:
        url = urlsplit(base)
        if (url.scheme != 'https' and not (url.scheme == 'http' and url.hostname in ('127.0.0.1', '::1', 'localhost'))) or url.username or url.password or url.query or url.fragment:
            raise ValueError()
        # A model ID is not proof of image generation or editing support.
        req = Request(base + '/models', headers={'Authorization': 'Bearer ' + key, 'Accept': 'application/json'})
        with build_opener(SameEndpoint).open(req, timeout=12) as resp:
            data = resp.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError()
        obj = json.loads(data)
        if not isinstance(obj.get('data'), list):
            raise ValueError()
        ids = {row.get('id') for row in obj['data'] if isinstance(row, dict) and isinstance(row.get('id'), str)}
        supported = sorted(x for x in ids if MODEL_RE.match(x))
        ordered = []
        for x in CATALOG_IDS:
            if x in ids and x not in ordered:
                ordered.append(x)
        for x in supported:
            if x not in ordered:
                ordered.append(x)
        auto = []
        for x in AUTO_PRIORITY:
            if x in ordered and x not in auto:
                auto.append(x)
        for x in ordered:
            if x not in auto:
                auto.append(x)
        google_image = sorted(x for x in ids if GOOGLE_RE.search(x) and IMAGEISH_RE.search(x))
        google_chat = sorted(x for x in ids if GOOGLE_RE.search(x) and x not in google_image and not x.startswith('gpt-image-'))
        minimax = any(('image-01' in x.lower()) or ('minimax' in x.lower() and 'image' in x.lower()) for x in ids)
        other = sorted(x for x in ids if x not in supported and (
            IMAGEISH_RE.search(x) or x in google_image or (('image-01' in x.lower()) or ('minimax' in x.lower() and 'image' in x.lower()))))
        return {
            'available': True, 'error': None, 'ids': ordered, 'known': list(KNOWN),
            'primary': PRIMARY in ordered, 'fallback': FALLBACK in ordered,
            'autoOrder': auto, 'tested': [x for x in TESTED if x in ordered],
            'otherImageIds': other, 'googleImageIds': google_image, 'googleChatIds': google_chat[:12],
            'minimaxImageListed': minimax, 'googleCredentialConfigured': gcred,
            'cliSupportsGoogleImage': False,
            'googleNanoBanana': google_status,
        }
    except Exception:
        return _empty('network', google_status)


if __name__ == '__main__':
    print(json.dumps(discover()))
