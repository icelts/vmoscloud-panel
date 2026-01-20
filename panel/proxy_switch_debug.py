import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests

import vmos_cloud_client as vmos


IP_ENDPOINTS = (
    "https://api.ipify.org",
    "https://ip.sb/api/ip",
    "https://ifconfig.me/ip",
)

SENSITIVE_KEYS = {
    "token",
    "secret",
    "api_key",
    "access_token",
    "refresh_token",
    "password",
    "pwd",
    "pass",
}


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _ascii_safe(text: str) -> str:
    return text.encode("ascii", "backslashreplace").decode("ascii")


def _log(message: str) -> None:
    print(f"[{_now()}] {_ascii_safe(message)}", flush=True)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            key_str = str(key)
            if key_str.lower() in SENSITIVE_KEYS:
                cleaned[key] = "***"
            else:
                cleaned[key] = _redact(item)
        return cleaned
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _safe_dump(value: Any) -> str:
    if isinstance(value, str):
        return _ascii_safe(value)
    try:
        return _ascii_safe(json.dumps(_redact(value), ensure_ascii=True))
    except (TypeError, ValueError):
        return _ascii_safe(repr(value))


def _env(name: str, default: Optional[str] = None, required: bool = False) -> Optional[str]:
    value = os.getenv(name, default)
    if required and not value:
        raise SystemExit(f"Missing required env var: {name}")
    return value


def _default_env_path() -> Path:
    return Path(__file__).resolve().parent / "vmos.env"


def _parse_env_text(text: str) -> Dict[str, str]:
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    data: Dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        data[key] = value
    return data


def _load_env_file(path: Path) -> None:
    if not path.exists():
        return
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return
    for key, value in _parse_env_text(text).items():
        os.environ.setdefault(key, value)


def _env_int(name: str, default: int) -> int:
    value = _env(name, str(default))
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise SystemExit(f"Invalid int for {name}: {value}")


def _env_int_optional(name: str) -> Optional[int]:
    value = _env(name)
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise SystemExit(f"Invalid int for {name}: {value}")


def _env_bool(name: str, default: bool = False) -> bool:
    value = _env(name)
    if value is None:
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "y", "on")


def _ensure_response_ok(response: Any, context: str) -> None:
    if not isinstance(response, dict):
        raise RuntimeError(f"{context} returned non-dict response: {response}")
    code = response.get("code")
    if code not in (0, 200, "0", "200"):
        raise RuntimeError(f"{context} failed: {response}")


def _mask_secret(text: str, secret: Optional[str]) -> str:
    if not secret:
        return text
    return text.replace(secret, "***")


def _build_proxy_url(proxy: Dict[str, Any]) -> str:
    scheme = (proxy.get("scheme") or "http").strip()
    username = proxy.get("username") or ""
    password = proxy.get("password") or ""
    auth = ""
    if username or password:
        auth = f"{username}:{password}@"
    return f"{scheme}://{auth}{proxy.get('host')}:{proxy.get('port')}"


def _proxy_name_for(proxy: Dict[str, Any], fallback_type: str) -> str:
    scheme = (proxy.get("scheme") or "").strip().lower()
    if scheme:
        return scheme
    return (fallback_type or "http").strip().lower() or "http"


def _reset_proxy_ip(reset_url: Optional[str], timeout_s: int) -> None:
    if not reset_url:
        return
    _log("proxy reset: request")
    response = requests.get(reset_url, timeout=timeout_s)
    _log(f"proxy reset status: {response.status_code}")
    try:
        payload = response.json()
    except ValueError:
        payload = response.text.strip()
    _log(f"proxy reset response: {_safe_dump(payload)}")
    response.raise_for_status()


def _fetch_proxy_from_api(
    api_template: str,
    token: str,
    timeout_s: int,
    prefer_type: str,
) -> Dict[str, Any]:
    url = api_template.format(token=token)
    _log(f"proxy api url: {_mask_secret(url, token)}")
    response = requests.get(url, timeout=timeout_s)
    _log(f"proxy api status: {response.status_code}")
    try:
        payload = response.json()
    except ValueError:
        payload = response.text.strip()
    _log(f"proxy api payload: {_safe_dump(payload)}")
    proxy = vmos._select_proxy(payload, prefer_type)
    if not proxy:
        raise RuntimeError(f"proxy parse failed: {payload}")
    _log(f"proxy selected: {vmos._format_proxy_for_log(proxy)}")
    return proxy


def _load_proxy(
    proxy_host: Optional[str],
    proxy_port: Optional[int],
    proxy_type: str,
    proxy_account: Optional[str],
    proxy_password: Optional[str],
    api_template: Optional[str],
    token: Optional[str],
    timeout_s: int,
) -> Dict[str, Any]:
    if proxy_host and proxy_port:
        scheme = (proxy_type or "http").strip().lower()
        proxy = {
            "scheme": scheme,
            "host": proxy_host,
            "port": proxy_port,
            "username": proxy_account,
            "password": proxy_password,
        }
        _log(f"proxy source: static {vmos._format_proxy_for_log(proxy)}")
        return proxy
    if not api_template or not token:
        raise SystemExit("Missing VMOS_PROXY_API_TEMPLATE/VMOS_PROXY_TOKEN for proxy api")
    return _fetch_proxy_from_api(api_template, token, timeout_s, proxy_type)


def _proxy_egress_ip(proxy: Dict[str, Any], timeout_s: int) -> Optional[str]:
    proxy_url = _build_proxy_url(proxy)
    proxies = {"http": proxy_url, "https": proxy_url}
    _log(f"proxy egress check via: {proxy_url}")
    for endpoint in IP_ENDPOINTS:
        try:
            response = requests.get(endpoint, proxies=proxies, timeout=timeout_s)
        except requests.RequestException as exc:
            _log(f"proxy ip check failed ({endpoint}): {exc}")
            continue
        if response.status_code >= 400:
            _log(f"proxy ip check bad status ({endpoint}): {response.status_code}")
            continue
        ip_text = response.text.strip()
        if ip_text:
            _log(f"proxy egress ip ({endpoint}): {ip_text}")
            return ip_text
    return None


def _enable_adb(client: vmos.VMOSCloudClient, pad_code: str) -> None:
    _log("adb enable: request")
    response = client.set_adb_status(pad_code, open_status=1)
    _log(f"adb enable response: {_safe_dump(response)}")
    _ensure_response_ok(response, "adb enable")


def _extract_adb_output(response: Any) -> str:
    if not isinstance(response, dict):
        return ""
    for key in ("data", "result", "output", "msg", "message"):
        value = response.get(key)
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, dict):
            for sub_key in ("data", "result", "output", "msg", "message"):
                sub_value = value.get(sub_key)
                if isinstance(sub_value, str):
                    return sub_value.strip()
    return ""


def _device_ip_via_adb(client: vmos.VMOSCloudClient, pad_code: str) -> Optional[str]:
    cmd = (
        "for URL in https://api.ipify.org https://ip.sb/api/ip https://ifconfig.me/ip; "
        "do "
        "if command -v curl >/dev/null 2>&1; then "
        "IP=$(curl -fsS \"$URL\" 2>/dev/null | tr -d '\\r\\n'); "
        "elif command -v wget >/dev/null 2>&1; then "
        "IP=$(wget -qO- \"$URL\" 2>/dev/null | tr -d '\\r\\n'); "
        "elif command -v toybox >/dev/null 2>&1; then "
        "IP=$(toybox wget -qO- \"$URL\" 2>/dev/null | tr -d '\\r\\n'); "
        "else IP=''; fi; "
        "if [ -n \"$IP\" ]; then echo \"$IP\"; exit 0; fi; "
        "done; "
        "echo __NO_IP__; exit 0"
    )
    _log("adb ip check: request")
    response = client.sync_adb_command(pad_code, cmd)
    _log(f"adb ip response: {_safe_dump(response)}")
    _ensure_response_ok(response, "adb ip")
    output = _extract_adb_output(response).strip()
    if output in ("", "__NO_IP__"):
        return None
    return output


def _wait_ready(
    client: vmos.VMOSCloudClient, pad_code: str, timeout_s: int, interval_s: int
) -> None:
    if not vmos._wait_for_instance_ready(client, pad_code, timeout_s, interval_s):
        raise TimeoutError("instance not ready")


def _apply_language(
    client: vmos.VMOSCloudClient,
    pad_code: str,
    language: Optional[str],
    country: Optional[str],
    timeout_s: int,
    interval_s: int,
) -> None:
    if not language:
        return
    response = client.update_language([pad_code], language=language, country=country)
    _log(f"update language response: {_safe_dump(response)}")
    _ensure_response_ok(response, "update language")
    task_ids = vmos._extract_task_ids(response)
    if task_ids:
        if not vmos._wait_for_tasks(client, task_ids, timeout_s, interval_s):
            raise TimeoutError("update language timeout")
        detail = client.get_task_detail(task_ids)
        _log(f"update language task detail: {_safe_dump(detail)}")
    _wait_ready(client, pad_code, timeout_s, interval_s)


def _apply_set_proxy(
    client: vmos.VMOSCloudClient,
    pad_code: str,
    proxy: Dict[str, Any],
    proxy_type: str,
    proxy_name: Optional[str],
    proxy_account: Optional[str],
    proxy_password: Optional[str],
    ready_timeout_s: int,
    poll_interval_s: int,
    language: Optional[str],
    language_country: Optional[str],
    skip_language: bool,
) -> None:
    resolved_name = proxy_name or _proxy_name_for(proxy, proxy_type)
    account = proxy.get("username") or proxy_account
    password = proxy.get("password") or proxy_password
    response = client.set_instance_proxy(
        pad_codes=[pad_code],
        enable=True,
        ip=proxy.get("host"),
        port=proxy.get("port"),
        account=account,
        password=password,
        proxy_type="proxy",
        proxy_name=resolved_name,
    )
    _log(f"set_proxy response: {_safe_dump(response)}")
    _ensure_response_ok(response, "set_proxy")
    task_ids = vmos._extract_task_ids(response)
    if task_ids:
        if not vmos._wait_for_tasks(client, task_ids, ready_timeout_s, poll_interval_s):
            raise TimeoutError("set_proxy timeout")
        detail = client.get_task_detail(task_ids)
        _log(f"set_proxy task detail: {_safe_dump(detail)}")
    _wait_ready(client, pad_code, ready_timeout_s, poll_interval_s)
    if not skip_language:
        _apply_language(
            client,
            pad_code,
            language,
            language_country,
            ready_timeout_s,
            poll_interval_s,
        )


def _apply_smart_ip(
    client: vmos.VMOSCloudClient,
    pad_code: str,
    proxy: Dict[str, Any],
    proxy_type: str,
    proxy_mode: str,
    proxy_account: Optional[str],
    proxy_password: Optional[str],
    ready_timeout_s: int,
    poll_interval_s: int,
    smart_ip_wait_s: int,
    skip_smart_ip_check: bool,
    smart_ip_country: Optional[str],
    smart_ip_ip: Optional[str],
    smart_ip_loc: Optional[str],
    smart_ip_city: Optional[str],
    smart_ip_region: Optional[str],
    smart_ip_timezone: Optional[str],
    language: Optional[str],
    language_country: Optional[str],
    skip_language: bool,
) -> None:
    account = proxy.get("username") or proxy_account or ""
    password = proxy.get("password") or proxy_password or ""
    resolved_type = vmos._smart_ip_type_from_proxy(proxy, proxy_type)

    if skip_smart_ip_check:
        _log("smart ip check: skipped")
    else:
        response = client.check_smart_ip_proxy(
            host=proxy.get("host"),
            port=proxy.get("port"),
            account=account,
            password=password,
            proxy_type=resolved_type,
            country=smart_ip_country,
            ip=smart_ip_ip,
            loc=smart_ip_loc,
            city=smart_ip_city,
            region=smart_ip_region,
            timezone=smart_ip_timezone,
        )
        _log(f"smart ip check response: {_safe_dump(response)}")
        _ensure_response_ok(response, "smart ip check")
        data = vmos._extract_proxy_check_data(response)
        if not data or not vmos._is_proxy_working(data.get("proxyWorking")):
            raise RuntimeError(f"smart ip check failed: {response}")

    response = client.set_smart_ip(
        pad_codes=[pad_code],
        host=proxy.get("host"),
        port=proxy.get("port"),
        account=account,
        password=password,
        proxy_type=resolved_type,
        mode=proxy_mode or "proxy",
    )
    _log(f"smart ip response: {_safe_dump(response)}")
    _ensure_response_ok(response, "smart ip")
    task_ids = vmos._extract_task_ids(response)
    if task_ids:
        _log(f"smart ip task ids: {task_ids}")
    if smart_ip_wait_s > 0:
        _log(f"smart ip wait: {smart_ip_wait_s}s before status polling")
        time.sleep(smart_ip_wait_s)
    if task_ids:
        if not vmos._wait_for_task_status(client, task_ids, ready_timeout_s, poll_interval_s):
            raise TimeoutError("smart ip timeout")
        for task_id in task_ids:
            detail = client.get_task_status(task_id)
            _log(f"smart ip task detail: {_safe_dump(detail)}")
    _wait_ready(client, pad_code, ready_timeout_s, poll_interval_s)
    if not skip_language:
        _apply_language(
            client,
            pad_code,
            language,
            language_country,
            ready_timeout_s,
            poll_interval_s,
        )


def _run_method(
    method: str,
    client: vmos.VMOSCloudClient,
    pad_code: str,
    ready_timeout_s: int,
    poll_interval_s: int,
    proxy_timeout_s: int,
    proxy_type: str,
    proxy_mode: str,
    proxy_name: Optional[str],
    proxy_host: Optional[str],
    proxy_port: Optional[int],
    proxy_account: Optional[str],
    proxy_password: Optional[str],
    proxy_api_template: Optional[str],
    proxy_token: Optional[str],
    proxy_reset_url: Optional[str],
    skip_reset: bool,
    smart_ip_wait_s: int,
    skip_smart_ip_check: bool,
    smart_ip_country: Optional[str],
    smart_ip_ip: Optional[str],
    smart_ip_loc: Optional[str],
    smart_ip_city: Optional[str],
    smart_ip_region: Optional[str],
    smart_ip_timezone: Optional[str],
    language: Optional[str],
    language_country: Optional[str],
    skip_language: bool,
    skip_adb: bool,
) -> bool:
    _log(f"method start: {method}")
    try:
        _wait_ready(client, pad_code, ready_timeout_s, poll_interval_s)
        if not skip_reset:
            _reset_proxy_ip(proxy_reset_url, proxy_timeout_s)
        proxy = _load_proxy(
            proxy_host,
            proxy_port,
            proxy_type,
            proxy_account,
            proxy_password,
            proxy_api_template,
            proxy_token,
            proxy_timeout_s,
        )
        proxy_ip = _proxy_egress_ip(proxy, proxy_timeout_s)
        if method == "set_proxy":
            _apply_set_proxy(
                client,
                pad_code,
                proxy,
                proxy_type,
                proxy_name,
                proxy_account,
                proxy_password,
                ready_timeout_s,
                poll_interval_s,
                language,
                language_country,
                skip_language,
            )
        else:
            _apply_smart_ip(
                client,
                pad_code,
                proxy,
                proxy_type,
                proxy_mode,
                proxy_account,
                proxy_password,
                ready_timeout_s,
                poll_interval_s,
                smart_ip_wait_s,
                skip_smart_ip_check,
                smart_ip_country,
                smart_ip_ip,
                smart_ip_loc,
                smart_ip_city,
                smart_ip_region,
                smart_ip_timezone,
                language,
                language_country,
                skip_language,
            )

        if skip_adb:
            _log("adb check skipped")
            return True

        _wait_ready(client, pad_code, ready_timeout_s, poll_interval_s)
        _enable_adb(client, pad_code)
        _wait_ready(client, pad_code, ready_timeout_s, poll_interval_s)
        device_ip = _device_ip_via_adb(client, pad_code)
        _log(f"device egress ip: {device_ip}")
        if proxy_ip:
            if device_ip == proxy_ip:
                _log("result: device ip matches proxy egress ip")
            else:
                _log(f"result: mismatch (proxy={proxy_ip}, device={device_ip})")
        else:
            _log("result: proxy egress ip unavailable")
        return True
    except Exception as exc:
        _log(f"method failed ({method}): {exc}")
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="VMOS proxy switch debug script")
    parser.add_argument(
        "--mode",
        choices=("set_proxy", "smart_ip", "both"),
        default="both",
        help="Which method(s) to test",
    )
    parser.add_argument("--skip-reset", action="store_true", help="Skip proxy reset url")
    parser.add_argument("--skip-language", action="store_true", help="Skip language update")
    parser.add_argument("--skip-adb", action="store_true", help="Skip adb device ip check")
    args = parser.parse_args()
    _load_env_file(_default_env_path())

    access_key = _env("VMOS_ACCESS_KEY_ID", required=True)
    secret_key = _env("VMOS_SECRET_ACCESS_KEY", required=True)
    pad_code = _env("VMOS_PAD_CODE", required=True)
    host = _env("VMOS_HOST", "api.vmoscloud.com")
    timeout_s = _env_int("VMOS_TIMEOUT_S", 30)
    poll_interval_s = _env_int("VMOS_POLL_INTERVAL_S", 5)
    ready_timeout_s = _env_int("VMOS_READY_TIMEOUT_S", 600)
    proxy_timeout_s = _env_int("VMOS_PROXY_TIMEOUT_S", 15)
    smart_ip_wait_s = _env_int("VMOS_SMART_IP_WAIT_S", 60)

    proxy_type = _env("VMOS_PROXY_TYPE", "http") or "http"
    proxy_mode = _env("VMOS_PROXY_MODE", "proxy") or "proxy"
    proxy_name = _env("VMOS_PROXY_NAME")
    proxy_host = _env("VMOS_PROXY_HOST")
    proxy_port = _env_int_optional("VMOS_PROXY_PORT")
    proxy_account = _env("VMOS_PROXY_ACCOUNT")
    proxy_password = _env("VMOS_PROXY_PASSWORD")
    proxy_api_template = _env("VMOS_PROXY_API_TEMPLATE")
    proxy_token = _env("VMOS_PROXY_TOKEN")
    proxy_reset_url = _env("VMOS_PROXY_RESET_URL")

    language = _env("VMOS_LANGUAGE")
    language_country = _env("VMOS_LANGUAGE_COUNTRY")

    skip_smart_ip_check = _env_bool("VMOS_SKIP_SMART_IP_CHECK", False)
    smart_ip_country = _env("VMOS_SMART_IP_COUNTRY")
    smart_ip_ip = _env("VMOS_SMART_IP_IP")
    smart_ip_loc = _env("VMOS_SMART_IP_LOC")
    smart_ip_city = _env("VMOS_SMART_IP_CITY")
    smart_ip_region = _env("VMOS_SMART_IP_REGION")
    smart_ip_timezone = _env("VMOS_SMART_IP_TIMEZONE")

    client = vmos.VMOSCloudClient(
        access_key_id=access_key,
        secret_access_key=secret_key,
        host=host,
        timeout=timeout_s,
    )

    methods = []
    if args.mode == "both":
        methods = ["set_proxy", "smart_ip"]
    else:
        methods = [args.mode]

    all_ok = True
    for method in methods:
        ok = _run_method(
            method=method,
            client=client,
            pad_code=pad_code,
            ready_timeout_s=ready_timeout_s,
            poll_interval_s=poll_interval_s,
            proxy_timeout_s=proxy_timeout_s,
            proxy_type=proxy_type,
            proxy_mode=proxy_mode,
            proxy_name=proxy_name,
            proxy_host=proxy_host,
            proxy_port=proxy_port,
            proxy_account=proxy_account,
            proxy_password=proxy_password,
            proxy_api_template=proxy_api_template,
            proxy_token=proxy_token,
            proxy_reset_url=proxy_reset_url,
            skip_reset=args.skip_reset,
            smart_ip_wait_s=smart_ip_wait_s,
            skip_smart_ip_check=skip_smart_ip_check,
            smart_ip_country=smart_ip_country,
            smart_ip_ip=smart_ip_ip,
            smart_ip_loc=smart_ip_loc,
            smart_ip_city=smart_ip_city,
            smart_ip_region=smart_ip_region,
            smart_ip_timezone=smart_ip_timezone,
            language=language,
            language_country=language_country,
            skip_language=args.skip_language,
            skip_adb=args.skip_adb,
        )
        if not ok:
            all_ok = False
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
