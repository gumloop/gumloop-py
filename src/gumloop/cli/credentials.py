"""Keychain-backed credential storage. No file fallback - ``save_credentials``
raises if the OS keychain is unavailable."""

from __future__ import annotations

import base64
import ctypes
import ctypes.util
import json
import sys
from dataclasses import dataclass
from dataclasses import fields

import keyring
import keyring.backends.fail
import keyring.errors

from gumloop import GumloopError

KEYRING_SERVICE = "gumloop-cli"
DEFAULT_PROFILE = "default"
_BUNDLE_SUFFIX = "credentials"
_ERR_SEC_SUCCESS = 0
_ERR_SEC_USER_CANCELED = -128
_ERR_SEC_ITEM_NOT_FOUND = -25300
_CF_STRING_ENCODING_UTF8 = 0x08000100


@dataclass
class Credentials:
    access_token: str | None = None
    refresh_token: str | None = None
    api_key: str | None = None
    # Required for API key auth; sent as the ``x-auth-key`` header.
    user_id: str | None = None
    # Backend the credentials were issued against. ``None`` = SDK default.
    base_url: str | None = None

    @property
    def bearer_token(self) -> str | None:
        return self.access_token or self.api_key

    @property
    def has_any(self) -> bool:
        return bool(self.bearer_token)

    @property
    def auth_method(self) -> str | None:
        """``access_token`` wins over a residual ``api_key``."""
        if self.access_token:
            return "oauth"
        if self.api_key:
            return "api_key"
        return None

    def login_user_id(self) -> str | None:
        """Unverified account identifier used only to tell local logins apart."""
        if self.auth_method == "api_key":
            return self.user_id
        if not self.access_token:
            return None
        try:
            payload = self.access_token.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        except (IndexError, ValueError):
            return None
        subject = claims.get("sub") if isinstance(claims, dict) else None
        return subject if isinstance(subject, str) and subject else None


_FIELDS: tuple[str, ...] = tuple(f.name for f in fields(Credentials))


def _bundle_account(profile: str) -> str:
    return f"{profile}:{_BUNDLE_SUFFIX}"


def _legacy_account(profile: str, field: str) -> str:
    return f"{profile}:{field}"


def _serialize_credentials(creds: Credentials) -> str | None:
    payload = {field: value for field in _FIELDS if (value := getattr(creds, field))}
    if not payload:
        return None
    return json.dumps(payload, separators=(",", ":"))


def _deserialize_credentials(raw: str) -> Credentials:
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return Credentials()
    if not isinstance(data, dict):
        return Credentials()
    values: dict[str, str | None] = {}
    for field in _FIELDS:
        value = data.get(field)
        values[field] = value if isinstance(value, str) and value else None
    return Credentials(**values)


def _is_macos_keyring(backend: object) -> bool:
    if sys.platform != "darwin":
        return False
    try:
        import keyring.backends.macOS
    except Exception:
        return False
    return isinstance(backend, keyring.backends.macOS.Keyring)


def _update_macos_keychain_item(service: str, account: str, value: str) -> bool:
    """Update an existing macOS Keychain item in place; returns False when the item does not exist yet."""
    security_path = ctypes.util.find_library("Security")
    cf_path = ctypes.util.find_library("CoreFoundation")
    if not security_path or not cf_path:
        return False

    security = ctypes.CDLL(security_path)
    cf = ctypes.CDLL(cf_path)

    cf_string_create = cf.CFStringCreateWithCString
    cf_string_create.restype = ctypes.c_void_p
    cf_string_create.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32)

    cf_data_create = cf.CFDataCreate
    cf_data_create.restype = ctypes.c_void_p
    cf_data_create.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long)

    cf_dict_create = cf.CFDictionaryCreate
    cf_dict_create.restype = ctypes.c_void_p
    cf_dict_create.argtypes = (
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_long,
        ctypes.c_void_p,
        ctypes.c_void_p,
    )

    cf_release = cf.CFRelease
    cf_release.restype = None
    cf_release.argtypes = (ctypes.c_void_p,)

    sec_item_update = security.SecItemUpdate
    sec_item_update.restype = ctypes.c_int32
    sec_item_update.argtypes = (ctypes.c_void_p, ctypes.c_void_p)

    def sec_key(name: str) -> ctypes.c_void_p:
        return ctypes.c_void_p.in_dll(security, name)

    owned: list[int] = []
    try:
        service_cf = cf_string_create(None, service.encode("utf-8"), _CF_STRING_ENCODING_UTF8)
        if service_cf:
            owned.append(service_cf)
        account_cf = cf_string_create(None, account.encode("utf-8"), _CF_STRING_ENCODING_UTF8)
        if account_cf:
            owned.append(account_cf)
        encoded = value.encode("utf-8")
        data_cf = cf_data_create(None, encoded, len(encoded))
        if data_cf:
            owned.append(data_cf)
        if not (service_cf and account_cf and data_cf):
            return False

        query_keys = (ctypes.c_void_p * 3)(
            sec_key("kSecClass"),
            sec_key("kSecAttrService"),
            sec_key("kSecAttrAccount"),
        )
        query_vals = (ctypes.c_void_p * 3)(
            sec_key("kSecClassGenericPassword"),
            ctypes.c_void_p(service_cf),
            ctypes.c_void_p(account_cf),
        )
        query_dict = cf_dict_create(
            None,
            query_keys,
            query_vals,
            3,
            cf.kCFTypeDictionaryKeyCallBacks,
            cf.kCFTypeDictionaryValueCallBacks,
        )
        if query_dict:
            owned.append(query_dict)

        attr_keys = (ctypes.c_void_p * 1)(sec_key("kSecValueData"))
        attr_vals = (ctypes.c_void_p * 1)(ctypes.c_void_p(data_cf))
        attr_dict = cf_dict_create(
            None,
            attr_keys,
            attr_vals,
            1,
            cf.kCFTypeDictionaryKeyCallBacks,
            cf.kCFTypeDictionaryValueCallBacks,
        )
        if attr_dict:
            owned.append(attr_dict)
        if not (query_dict and attr_dict):
            return False

        status = int(sec_item_update(query_dict, attr_dict))
    finally:
        for ref in reversed(owned):
            cf_release(ref)

    if status == _ERR_SEC_SUCCESS:
        return True
    if status == _ERR_SEC_ITEM_NOT_FOUND:
        return False
    if status == _ERR_SEC_USER_CANCELED:
        raise keyring.errors.KeyringLocked(f"Can't store password on keychain: ({status}, 'Keychain Access Denied')")
    raise keyring.errors.PasswordSetError(f"Can't store password on keychain: ({status}, 'SecItemUpdate failed')")


def _set_entry(account: str, value: str) -> None:
    # keyring's macOS backend deletes and re-adds on set_password, resetting item ACLs on every token refresh.
    if _is_macos_keyring(keyring.get_keyring()) and _update_macos_keychain_item(KEYRING_SERVICE, account, value):
        return
    keyring.set_password(KEYRING_SERVICE, account, value)


def _delete_entry(account: str) -> None:
    try:
        keyring.delete_password(KEYRING_SERVICE, account)
    except keyring.errors.PasswordDeleteError:
        pass


def _delete_legacy_entries(profile: str) -> None:
    for field in _FIELDS:
        _delete_entry(_legacy_account(profile, field))


def _load_legacy_credentials(profile: str) -> Credentials | None:
    values: dict[str, str | None] = {
        field: keyring.get_password(KEYRING_SERVICE, _legacy_account(profile, field)) for field in _FIELDS
    }
    if not any(values.values()):
        return None
    return Credentials(**values)


def keyring_backend_name() -> str:
    backend = keyring.get_keyring()
    return getattr(backend, "name", backend.__class__.__name__)


def is_keyring_available() -> bool:
    return not isinstance(keyring.get_keyring(), keyring.backends.fail.Keyring)


def require_keyring() -> None:
    if is_keyring_available():
        return
    raise GumloopError(
        "No OS keychain backend is available on this machine. The Gumloop "
        "CLI refuses to store credentials in a plaintext file.\n"
        "\n"
        "  macOS:    the system Keychain should always be available.\n"
        "  Linux:    install one of:\n"
        "              apt install gnome-keyring libsecret-1-0\n"
        "              apt install kwalletmanager\n"
        "  Headless: pass credentials per-invocation via\n"
        "            GUMLOOP_ACCESS_TOKEN / GUMLOOP_API_KEY (+ GUMLOOP_USER_ID)\n"
        "            instead of running `gumloop login`."
    )


def _save_legacy_credentials(creds: Credentials, profile: str) -> None:
    for field in _FIELDS:
        value = getattr(creds, field)
        account = _legacy_account(profile, field)
        if value:
            _set_entry(account, value)
        else:
            _delete_entry(account)


def _plan_legacy_proxy_handoff(creds: Credentials):
    from urllib.parse import urlsplit

    from gumloop._client import DEFAULT_BASE_URL
    from gumloop._version import __version__
    from gumloop.cli.custom_proxy_service import plan_legacy_proxy_handoff

    host = urlsplit(creds.base_url or DEFAULT_BASE_URL).netloc
    return plan_legacy_proxy_handoff(host, expected_version=__version__)


def _migrate_legacy_credentials(profile: str, legacy: Credentials) -> None:
    serialized = _serialize_credentials(legacy)
    if serialized is None:
        return
    if profile != DEFAULT_PROFILE:
        try:
            _set_entry(_bundle_account(profile), serialized)
            _delete_legacy_entries(profile)
        except keyring.errors.KeyringError:
            pass
        return

    plan = _plan_legacy_proxy_handoff(legacy)
    if plan is None:
        return
    try:
        _set_entry(_bundle_account(profile), serialized)
    except keyring.errors.KeyringError:
        return
    if not plan.complete():
        try:
            _delete_entry(_bundle_account(profile))
        except keyring.errors.KeyringError:
            pass
        return
    try:
        _delete_legacy_entries(profile)
    except keyring.errors.KeyringError:
        pass


def load_credentials(profile: str = DEFAULT_PROFILE) -> Credentials:
    """Best-effort load. Returns an empty ``Credentials`` when no keychain so
    the env-var-only path and ``gumloop --help`` still work on bare boxes."""
    if not is_keyring_available():
        return Credentials()
    raw = keyring.get_password(KEYRING_SERVICE, _bundle_account(profile))
    if raw is not None:
        return _deserialize_credentials(raw)
    legacy = _load_legacy_credentials(profile)
    if legacy is None:
        return Credentials()
    _migrate_legacy_credentials(profile, legacy)
    return legacy


def save_credentials(creds: Credentials, profile: str = DEFAULT_PROFILE) -> None:
    """Persist ``creds`` in a single keychain item; empty credentials clear the profile."""
    require_keyring()
    serialized = _serialize_credentials(creds)
    if serialized is None:
        _delete_entry(_bundle_account(profile))
        _delete_legacy_entries(profile)
        return

    if profile == DEFAULT_PROFILE and keyring.get_password(KEYRING_SERVICE, _bundle_account(profile)) is None:
        plan = _plan_legacy_proxy_handoff(creds)
        if plan is None:
            _save_legacy_credentials(creds, profile)
            return
        _set_entry(_bundle_account(profile), serialized)
        if not plan.complete():
            _delete_entry(_bundle_account(profile))
            _save_legacy_credentials(creds, profile)
            return
        _delete_legacy_entries(profile)
        return

    _set_entry(_bundle_account(profile), serialized)
    _delete_legacy_entries(profile)


def clear_credentials(profile: str = DEFAULT_PROFILE) -> None:
    """Delete stored credentials for ``profile``. Best-effort; never raises."""
    if not is_keyring_available():
        return
    _delete_entry(_bundle_account(profile))
    _delete_legacy_entries(profile)
