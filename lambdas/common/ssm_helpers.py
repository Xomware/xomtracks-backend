"""
XOMTRACKS SSM Helpers
=====================
Lazy-loaded, cached SSM parameter access. Ported from xomify-backend's
lambdas/common/ssm_helpers.py pattern.
"""

import boto3
from lambdas.common.constants import PRODUCT
from lambdas.common.logger import get_logger

log = get_logger(__file__)

__SPOTIFY_ROOT = f'/{PRODUCT}/spotify/'
# xomify owns the Spotify app; reading its params directly means a secret
# rotation there needs no apply here (#40).
__XOMIFY_SPOTIFY_ROOT = '/xomify/spotify/'
__API_ROOT = f'/{PRODUCT}/api/'
__INGEST_ROOT = f'/{PRODUCT}/ingest/'
__SOUNDCLOUD_ROOT = f'/{PRODUCT}/soundcloud/'
__SES_ROOT = f'/{PRODUCT}/ses/'

# Lazy-initialized SSM parameters
_ssm_cache: dict[str, str] = {}


def _get_ssm_param(name: str) -> str:
    """Fetch an SSM parameter with lazy initialization and caching."""
    if name not in _ssm_cache:
        try:
            ssm = boto3.client("ssm")
            _ssm_cache[name] = ssm.get_parameter(
                Name=name, WithDecryption=True
            )['Parameter']['Value']
        except Exception as err:
            log.error(f"Failed to fetch SSM parameter '{name}': {err}")
            raise RuntimeError(f"SSM parameter '{name}' could not be loaded: {err}") from err
    return _ssm_cache[name]


def get_ssm_param(name: str) -> str:
    """
    Fetch an arbitrary SSM parameter (decrypted, cached) by full name.

    Used for runtime-managed, non-fixed parameters -- e.g. the rolling
    playlist ids the rolling-playlists cron reads/writes, whose names aren't
    in the fixed __getattr__ map.
    """
    return _get_ssm_param(name)


def put_ssm_param(name: str, value: str, secure: bool = True) -> None:
    """
    Write an SSM parameter (SecureString by default), overwriting in place,
    and refresh the local cache so a subsequent get in the same process
    returns the new value.

    The cron IAM role scopes ssm:PutParameter to exactly the two rolling
    playlist-id params (see xomtracks-infrastructure iam_lambda.tf).
    """
    try:
        ssm = boto3.client("ssm")
        ssm.put_parameter(
            Name=name,
            Value=value,
            Type="SecureString" if secure else "String",
            Overwrite=True,
        )
        _ssm_cache[name] = value
    except Exception as err:
        log.error(f"Failed to put SSM parameter '{name}': {err}")
        raise RuntimeError(f"SSM parameter '{name}' could not be written: {err}") from err


def __getattr__(name: str) -> str:
    """Module-level __getattr__ for lazy SSM parameter access."""
    param_map = {
        'SPOTIFY_CLIENT_ID': f'{__XOMIFY_SPOTIFY_ROOT}CLIENT_ID',
        'SPOTIFY_CLIENT_SECRET': f'{__XOMIFY_SPOTIFY_ROOT}CLIENT_SECRET',
        # Per-user OAuth redirect URI (Phase 2) -- the frontend callback route
        # Spotify redirects back to after consent. Read server-side so the
        # authorize URL (auth_spotify_login) and the code exchange
        # (auth_spotify_callback) always use the SAME value Spotify has
        # registered (Spotify requires an exact match on both calls).
        'SPOTIFY_REDIRECT_URI': f'{__SPOTIFY_ROOT}REDIRECT_URI',
        # HS256 signing key for auth_login's per-user JWT (xomtracks' OWN,
        # legacy -- see auth_login/handler.py).
        'API_SECRET_KEY': f'{__API_ROOT}API_SECRET_KEY',
        # XOMIFY's HS256 signing key -- the CROSS-NAMESPACE secret xomify signs
        # its user JWTs with (claims `email` + `userId`). WS-AUTH re-bases
        # xomtracks' identity onto xomify's token: verify_xomify_token
        # (lambdas/common/xomify_auth.py) decodes the caller's Bearer JWT with
        # THIS key. Absolute /xomify/* path (not under __API_ROOT) -- the lambda
        # role grants cross-namespace ssm:GetParameter on it (see
        # xomtracks-infrastructure iam_lambda.tf). Rotation of xomify's key now
        # couples both apps -- documented, accepted (PLAN.md WS-AUTH).
        'XOMIFY_API_SECRET_KEY': '/xomify/api/API_SECRET_KEY',
        # Scoped bearer key the extractor sends to POST /shares/ingest.
        'INGEST_BEARER_KEY': f'{__INGEST_ROOT}BEARER_KEY',
        # Scraped SoundCloud client_id (xomcloud pattern) -- used to
        # resolve SoundCloud metadata for cross-platform matching.
        'SOUNDCLOUD_CLIENT_ID': f'{__SOUNDCLOUD_ROOT}CLIENT_ID',
        # SES sender identity + configuration set for admin notification
        # emails (phone-link approval requests). Published to SSM by
        # xomtracks-infrastructure/terraform/ses.tf.
        'SES_FROM_ADDRESS': f'{__SES_ROOT}FROM_ADDRESS',
        'SES_CONFIGURATION_SET': f'{__SES_ROOT}CONFIGURATION_SET',
    }
    if name in param_map:
        return _get_ssm_param(param_map[name])
    raise AttributeError(f"module 'ssm_helpers' has no attribute {name!r}")
