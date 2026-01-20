import argparse
import json
import os
import sys
import time

import requests

from vmos_cloud_client import (
    VMOSCloudClient,
    _extract_proxy_check_data,
    _extract_task_ids,
    _fetch_proxy,
    _is_proxy_working,
    _smart_ip_type_from_proxy,
    _wait_for_instance_ready,
    _wait_for_task_status,
    _wait_for_tasks,
)


def _env(name, default=None, required=False):
    value = os.getenv(name, default)
    if required and not value:
        raise SystemExit(f"Missing required env var: {name}")
    return value


def _env_int(name, default):
    value = _env(name, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        raise SystemExit(f"Invalid int for {name}: {value}")


def _env_int_optional(name):
    value = _env(name)
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise SystemExit(f"Invalid int for {name}: {value}")


def _env_bool(name, default=False):
    value = _env(name)
    if value is None:
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "y", "on")


def _ensure_response_ok(response, context):
    if not isinstance(response, dict):
        return
    code = response.get("code")
    if code is None:
        return
    if code not in (0, 200, "0", "200"):
        raise RuntimeError(f"{context} failed: {response}")


def _print_header(title):
    line = "=" * 72
    print(f"\n{line}\n{title}\n{line}")


def _print_payload(label, payload):
    print(f"\n{label}:")
    try:
        print(json.dumps(payload, ensure_ascii=True, indent=2))
    except (TypeError, ValueError):
        print(repr(payload))


def _format_proxy_url(template, token):
    if not template or not token:
        return None
    try:
        return template.format(token=token)
    except (KeyError, IndexError, ValueError):
        return template.replace("{token}", token)


def _reset_proxy_if_needed(reset_url, timeout_s):
    if not reset_url:
        print("reset_url: <not set>")
        return False
    print(f"reset_url: {reset_url}")
    try:
        response = requests.get(reset_url, timeout=timeout_s)
        response.raise_for_status()
        try:
            payload = response.json()
        except ValueError:
            payload = response.text.strip()
        _print_payload("reset_proxy_response", payload)
        return True
    except Exception as exc:
        print(f"reset_proxy_error: {exc}")
        return False


def _resolve_proxy(cfg):
    host = cfg.get("proxy_host")
    port = cfg.get("proxy_port")
    if host and port:
        scheme = (cfg.get("proxy_type") or "").strip().lower() or None
        return {
            "scheme": scheme,
            "host": host,
            "port": port,
            "username": cfg.get("proxy_account"),
            "password": cfg.get("proxy_password"),
            "source": "static",
        }

    proxy_url = _format_proxy_url(cfg.get("proxy_api_template"), cfg.get("proxy_token"))
    if proxy_url:
        proxy = _fetch_proxy(proxy_url, cfg.get("proxy_timeout_s"), cfg.get("proxy_type"))
        if proxy:
            proxy["source"] = "api"
        return proxy

    raise RuntimeError("proxy source not configured")


def _resolve_proxy_name(proxy, cfg):
    if cfg.get("proxy_name"):
        return cfg.get("proxy_name")
    scheme = (proxy.get("scheme") or "").strip().lower()
    if scheme:
        return scheme
    fallback = (cfg.get("proxy_type") or "").strip().lower()
    return fallback or "http"


def _print_proxy_summary(proxy):
    if not proxy:
        print("proxy: <none>")
        return
    source = proxy.get("source") or "unknown"
    scheme = proxy.get("scheme") or "unknown"
    host = proxy.get("host") or "?"
    port = proxy.get("port") or "?"
    auth = "auth" if proxy.get("username") or proxy.get("password") else "no-auth"
    print(f"proxy: {scheme}://{host}:{port} ({auth}, source={source})")


def _post_switch_checks(client, pad_code, cfg):
    try:
        info = client.get_cloud_phone_info(pad_code)
        _print_payload("cloud_phone_info", info)
    except Exception as exc:
        print(f"cloud_phone_info_error: {exc}")
    try:
        props = client.get_instance_properties(pad_code)
        _print_payload("instance_properties", props)
    except Exception as exc:
        print(f"instance_properties_error: {exc}")


def _run_set_proxy(client, cfg, skip_reset):
    _print_header("set_proxy flow")
    if not skip_reset:
        _reset_proxy_if_needed(cfg.get("proxy_reset_url"), cfg.get("proxy_timeout_s"))

    proxy = _resolve_proxy(cfg)
    _print_proxy_summary(proxy)

    proxy_name = _resolve_proxy_name(proxy, cfg)
    account = proxy.get("username") or cfg.get("proxy_account")
    password = proxy.get("password") or cfg.get("proxy_password")

    response = client.set_instance_proxy(
        pad_codes=[cfg["pad_code"]],
        enable=True,
        ip=proxy.get("host"),
        port=proxy.get("port"),
        account=account,
        password=password,
        proxy_type="proxy",
        proxy_name=proxy_name,
    )
    _print_payload("set_proxy_response", response)
    _ensure_response_ok(response, "set_proxy")

    task_ids = _extract_task_ids(response)
    _print_payload("set_proxy_task_ids", task_ids)
    if task_ids:
        ok = _wait_for_tasks(
            client,
            task_ids,
            cfg.get("ready_timeout_s"),
            cfg.get("poll_interval_s"),
        )
        print(f"set_proxy_wait_tasks_ok: {ok}")
        detail = client.get_task_detail(task_ids)
        _print_payload("set_proxy_task_detail", detail)

    ok = _wait_for_instance_ready(
        client,
        cfg["pad_code"],
        cfg.get("ready_timeout_s"),
        cfg.get("poll_interval_s"),
    )
    print(f"instance_ready_after_set_proxy: {ok}")
    _post_switch_checks(client, cfg["pad_code"], cfg)


def _run_smart_ip(client, cfg, skip_reset):
    _print_header("smart_ip flow")
    if not skip_reset:
        _reset_proxy_if_needed(cfg.get("proxy_reset_url"), cfg.get("proxy_timeout_s"))

    proxy = _resolve_proxy(cfg)
    _print_proxy_summary(proxy)

    account = proxy.get("username") or cfg.get("proxy_account") or ""
    password = proxy.get("password") or cfg.get("proxy_password") or ""
    proxy_type = _smart_ip_type_from_proxy(proxy, cfg.get("proxy_type"))

    if cfg.get("skip_smart_ip_check"):
        print("smart_ip_check: skipped by VMOS_SKIP_SMART_IP_CHECK")
    else:
        check_response = client.check_smart_ip_proxy(
            host=proxy.get("host"),
            port=proxy.get("port"),
            account=account,
            password=password,
            proxy_type=proxy_type,
            country=cfg.get("smart_ip_country"),
            ip=cfg.get("smart_ip_ip"),
            loc=cfg.get("smart_ip_loc"),
            city=cfg.get("smart_ip_city"),
            region=cfg.get("smart_ip_region"),
            timezone=cfg.get("smart_ip_timezone"),
        )
        _print_payload("smart_ip_check_response", check_response)
        _ensure_response_ok(check_response, "smart_ip_check")
        check_data = _extract_proxy_check_data(check_response)
        _print_payload("smart_ip_check_data", check_data)
        if not check_data or not _is_proxy_working(check_data.get("proxyWorking")):
            raise RuntimeError(f"smart_ip_check_not_working: {check_response}")

    response = client.set_smart_ip(
        pad_codes=[cfg["pad_code"]],
        host=proxy.get("host"),
        port=proxy.get("port"),
        account=account,
        password=password,
        proxy_type=proxy_type,
        mode=cfg.get("proxy_mode") or "proxy",
    )
    _print_payload("smart_ip_response", response)
    _ensure_response_ok(response, "smart_ip")

    task_ids = _extract_task_ids(response)
    _print_payload("smart_ip_task_ids", task_ids)
    wait_s = int(cfg.get("smart_ip_wait_s") or 0)
    if wait_s > 0:
        print(f"smart_ip_wait_before_status: {wait_s}s")
        time.sleep(wait_s)

    if task_ids:
        ok = _wait_for_task_status(
            client,
            task_ids,
            cfg.get("ready_timeout_s"),
            cfg.get("poll_interval_s"),
        )
        print(f"smart_ip_wait_status_ok: {ok}")
        for task_id in task_ids:
            detail = client.get_task_status(task_id)
            _print_payload(f"smart_ip_task_status_{task_id}", detail)

    ok = _wait_for_instance_ready(
        client,
        cfg["pad_code"],
        cfg.get("ready_timeout_s"),
        cfg.get("poll_interval_s"),
    )
    print(f"instance_ready_after_smart_ip: {ok}")
    _post_switch_checks(client, cfg["pad_code"], cfg)


def _load_cfg():
    return {
        "access_key": _env("VMOS_ACCESS_KEY_ID", required=True),
        "secret_key": _env("VMOS_SECRET_ACCESS_KEY", required=True),
        "host": _env("VMOS_HOST", "api.vmoscloud.com"),
        "timeout_s": _env_int("VMOS_TIMEOUT_S", 30),
        "pad_code": _env("VMOS_PAD_CODE", required=True),
        "poll_interval_s": _env_int("VMOS_POLL_INTERVAL_S", 5),
        "ready_timeout_s": _env_int("VMOS_READY_TIMEOUT_S", 600),
        "smart_ip_wait_s": _env_int("VMOS_SMART_IP_WAIT_S", 60),
        "skip_smart_ip_check": _env_bool("VMOS_SKIP_SMART_IP_CHECK", False),
        "proxy_api_template": _env("VMOS_PROXY_API_TEMPLATE"),
        "proxy_token": _env("VMOS_PROXY_TOKEN"),
        "proxy_type": _env("VMOS_PROXY_TYPE", "http"),
        "proxy_mode": _env("VMOS_PROXY_MODE", "proxy"),
        "proxy_name": _env("VMOS_PROXY_NAME"),
        "proxy_host": _env("VMOS_PROXY_HOST"),
        "proxy_port": _env_int_optional("VMOS_PROXY_PORT"),
        "proxy_account": _env("VMOS_PROXY_ACCOUNT"),
        "proxy_password": _env("VMOS_PROXY_PASSWORD"),
        "proxy_timeout_s": _env_int("VMOS_PROXY_TIMEOUT_S", 15),
        "proxy_reset_url": _env("VMOS_PROXY_RESET_URL"),
        "smart_ip_country": _env("VMOS_SMART_IP_COUNTRY"),
        "smart_ip_ip": _env("VMOS_SMART_IP_IP"),
        "smart_ip_loc": _env("VMOS_SMART_IP_LOC"),
        "smart_ip_city": _env("VMOS_SMART_IP_CITY"),
        "smart_ip_region": _env("VMOS_SMART_IP_REGION"),
        "smart_ip_timezone": _env("VMOS_SMART_IP_TIMEZONE"),
    }


def main():
    parser = argparse.ArgumentParser(description="Debug proxy switching for VMOS.")
    parser.add_argument(
        "--method",
        choices=("set_proxy", "smart_ip", "both"),
        default="both",
        help="Which method to run.",
    )
    parser.add_argument(
        "--skip-reset",
        action="store_true",
        help="Skip VMOS_PROXY_RESET_URL even if set.",
    )
    args = parser.parse_args()

    cfg = _load_cfg()
    client = VMOSCloudClient(
        access_key_id=cfg["access_key"],
        secret_access_key=cfg["secret_key"],
        host=cfg["host"],
        timeout=cfg["timeout_s"],
    )

    failures = 0
    if args.method in ("set_proxy", "both"):
        try:
            _run_set_proxy(client, cfg, args.skip_reset)
        except Exception as exc:
            failures += 1
            print(f"set_proxy_error: {exc}")
    if args.method in ("smart_ip", "both"):
        try:
            _run_smart_ip(client, cfg, args.skip_reset)
        except Exception as exc:
            failures += 1
            print(f"smart_ip_error: {exc}")

    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
