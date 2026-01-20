import hashlib
import html
import json
import os
import queue
import re
import secrets
import string
import sqlite3
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from fastapi import Body, FastAPI, HTTPException, Query, Request, Security
from fastapi import Path as ApiPath
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.sessions import SessionMiddleware
from starlette.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = DATA_DIR / "logs"
CONFIG_PATH = DATA_DIR / "config.json"
DEVICES_PATH = DATA_DIR / "devices.json"
EMAIL_DB_PATH = DATA_DIR / "email.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

CONFIG_LOCK = threading.Lock()
DEVICES_LOCK = threading.RLock()
RUNTIME_LOCK = threading.Lock()
EMAIL_DB_LOCK = threading.Lock()

REQUIRED_ENV_KEYS = {"VMOS_ACCESS_KEY_ID", "VMOS_SECRET_ACCESS_KEY", "VMOS_PAD_CODE"}


@dataclass
class DeviceRuntime:
    device_id: str
    log_max_lines: int
    log_buffer: deque = field(default_factory=deque)
    log_index: int = 0
    process: Optional[subprocess.Popen] = None
    thread: Optional[threading.Thread] = None
    status: str = "stopped"
    last_exit_code: Optional[int] = None
    last_started_at: Optional[float] = None
    last_stopped_at: Optional[float] = None
    lock: threading.Lock = field(default_factory=threading.Lock)

    def append_log(self, line: str) -> int:
        with self.lock:
            self.log_index += 1
            self.log_buffer.append((self.log_index, line))
            if len(self.log_buffer) > self.log_max_lines:
                self.log_buffer.popleft()
            return self.log_index

    def get_logs_after(self, after: int, limit: int) -> List[dict]:
        items = []
        with self.lock:
            for idx, line in self.log_buffer:
                if idx > after:
                    items.append({"idx": idx, "text": line})
                    if len(items) >= limit:
                        break
        return items


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)


class TriggerPayload(ApiModel):
    pad_code: Optional[str] = Field(None, alias="padCode", description="设备ID (padCode)")
    padcode: Optional[str] = Field(None, description="设备ID (padcode)")
    device_id: Optional[str] = Field(None, alias="deviceId", description="设备ID (deviceId)")
    token: Optional[str] = Field(None, description="回调鉴权 token")
    event: Optional[str] = Field(None, description="事件名")
    status: Optional[str] = Field(None, description="状态")


class DeviceCreateRequest(ApiModel):
    id: Optional[str] = Field(None, description="设备ID/实例编号")
    pad_code: Optional[str] = Field(None, alias="padCode", description="设备ID别名")
    name: Optional[str] = Field(None, description="设备显示名称")
    enabled: bool = Field(True, description="是否启用")
    env: Dict[str, Any] = Field(default_factory=dict, description="环境变量覆盖 (键值对)")


class DeviceUpdateRequest(ApiModel):
    name: Optional[str] = Field(None, description="设备显示名称")
    enabled: Optional[bool] = Field(None, description="是否启用")
    env: Optional[Dict[str, Any]] = Field(None, description="环境变量覆盖 (键值对)")


class LogsClearRequest(ApiModel):
    device_id: str = Field(..., description="设备ID")


class EmailNextRequest(ApiModel):
    provider: Optional[str] = Field(
        None, description="指定供应商: auto/anymessage/hotmail007/lution"
    )
    include_raw: bool = Field(False, description="是否在响应中包含原始供应商数据")


class EmailActivateRequest(ApiModel):
    email: Optional[str] = Field(None, description="邮箱地址")
    account_id: Optional[int] = Field(None, description="email_accounts 表的账号ID")
    password: Optional[str] = Field(None, description="邮箱密码")
    pwd: Optional[str] = Field(None, description="password 别名")
    phone: Optional[str] = Field(None, description="手机号")
    username: Optional[str] = Field(None, description="用户名 (默认邮箱前缀)")
    link_index: Optional[int] = Field(None, description="激活链接索引 (从1开始)")
    timeout_s: Optional[int] = Field(None, description="轮询超时秒数")
    poll_interval_s: Optional[int] = Field(None, description="轮询间隔秒数")
    include_links: bool = Field(False, description="是否返回所有解析到的链接")


class EmailMarkRequest(ApiModel):
    email: Optional[str] = Field(None, description="邮箱地址")
    account_id: Optional[int] = Field(None, description="email_accounts 表的账号ID")
    status: str = Field(..., description="邮箱状态标记")


class AccountStatusRequest(ApiModel):
    email: str = Field(..., description="邮箱地址")
    status: str = Field(..., description="账号状态")


class AccountActivateDoneRequest(ApiModel):
    email: str = Field(..., description="邮箱地址")


class AccountTokenRequest(ApiModel):
    email: str = Field(..., description="邮箱地址")
    token: str = Field(..., description="账号 token")


class AccountTwoFARequest(ApiModel):
    email: str = Field(..., description="邮箱地址")
    twofa_secret: Optional[str] = Field(None, description="2FA 密钥")
    twofa: Optional[str] = Field(None, description="twofa_secret 别名")


class AccountPhoneRequest(ApiModel):
    email: str = Field(..., description="邮箱地址")
    phone: str = Field(..., description="手机号")


class AccountUsernameRequest(ApiModel):
    email: str = Field(..., description="邮箱地址")
    username: str = Field(..., description="用户名")


class AdbScreenshotRequest(ApiModel):
    save_path: Optional[str] = Field(
        "/sdcard/screenshot.png",
        description="截图保存路径"
    )
    return_base64: bool = Field(
        False,
        description="是否返回截图的base64编码"
    )
    timeout_s: int = Field(
        30,
        description="ADB命令执行超时时间（秒）"
    )


class AdbPadcodeRequest(ApiModel):
    config_path: Optional[str] = Field(
        None,
        description="AutoO配置路径"
    )
    include_raw: bool = Field(
        False,
        description="是否返回原始配置内容"
    )


class PreviewRequest(ApiModel):
    rotation: int = Field(
        0,
        description="预览图旋转角度"
    )
    broadcast: bool = Field(
        False,
        description="是否广播"
    )
    timeout_s: Optional[int] = Field(
        None,
        description="请求超时秒数"
    )


class HcaptchaSolveRequest(ApiModel):
    image_base64: Optional[str] = Field(
        None,
        description="图片的base64编码（与image_url二选一，优先使用此字段）"
    )
    image_url: Optional[str] = Field(
        None,
        description="图片的URL地址（与image_base64二选一，当image_base64为空时使用）"
    )
    text_instructions: str = Field(
        ...,
        description="验证码谜题文本"
    )
    click_type: Optional[str] = Field(
        "hcap2",
        description="验证码类型：hcap2, hcap等"
    )
    action: Optional[str] = Field(
        "swipe",
        description="动作类型：swipe（拖拽）或 click（点击）"
    )
    use_json: Optional[bool] = Field(
        True,
        description="是否使用JSON格式"
    )
    max_attempts: Optional[int] = Field(
        8,
        description="最大尝试次数"
    )
    interval_ms: Optional[int] = Field(
        2000,
        description="轮询间隔毫秒数"
    )


class DoubaoCaptchaRequest(ApiModel):
    image_base64: Optional[str] = Field(
        None,
        description="图片的base64编码（与image_url二选一，优先使用此字段）"
    )
    image_url: Optional[str] = Field(
        None,
        description="图片的URL地址（与image_base64二选一，当image_base64为空时使用）"
    )
    question: str = Field(
        ...,
        description="验证码问题，例如：'你看见了什么？'"
    )
    model: Optional[str] = Field(
        "doubao-seed-1-8-251228",
        description="豆包模型名称"
    )


RUNTIMES: Dict[str, DeviceRuntime] = {}
CALLBACK_QUEUES: Dict[str, queue.Queue] = {}
CALLBACK_LOCK = threading.Lock()

email_api_key_header = APIKeyHeader(name="X-Api-Token", auto_error=False)
webhook_api_key_header = APIKeyHeader(name="X-Webhook-Token", auto_error=False)


def _hash_password(password: str, salt: str) -> str:
    raw = (salt + password).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _default_config() -> dict:
    salt = secrets.token_hex(8)
    return {
        "auth": {
            "username": "admin",
            "password_salt": salt,
            "password_hash": _hash_password("admin", salt),
            "session_secret": secrets.token_hex(32),
        },
        "runtime": {
            "python_path": "",
            "working_dir": "",
            "script_path": "",
        },
        "defaults": {
            "VMOS_ACCESS_KEY_ID": "",
            "VMOS_SECRET_ACCESS_KEY": "",
            "VMOS_HOST": "api.vmoscloud.com",
            "VMOS_TIMEOUT_S": "30",
            "VMOS_CALLBACK_PATH": "/api/trigger",
            "VMOS_CALLBACK_EVENT": "",
            "VMOS_PANEL_URL": "",
            "VMOS_SWITCH_PROXY": "true",
            "VMOS_POLL_INTERVAL_S": "5",
            "VMOS_READY_TIMEOUT_S": "600",
            "VMOS_NEW_PHONE_TIMEOUT_S": "600",
            "VMOS_NEW_PHONE_WAIT_S": "60",
            "VMOS_INSTALL_TIMEOUT_S": "600",
            "VMOS_LOOP_DELAY_S": "0",
            "VMOS_MAX_CYCLES": "0",
            "VMOS_SKIP_AUTOO_WAIT": "false",
            "VMOS_REPLACEMENT_REAL_ADI_FLAG": "true",
            "VMOS_EXCLUDE_REAL_PHONE_TEMPLATE_IDS": "",
        },
        "panel": {
            "port": 5050,
            "log_max_lines": 5000,
            "log_tail_lines": 300,
            "poll_interval_ms": 1200,
        },
        "email": {
            "api_token": secrets.token_hex(24),
            "default_provider": "auto",
            "provider_order": ["anymessage", "hotmail007", "lution"],
            "activation_link_index": 3,
            "poll_interval_s": 5,
            "poll_timeout_s": 180,
            "providers": {
                "anymessage": {
                    "token": "",
                    "site": "discord.com",
                    "domain": "gmx.com",
                    "regex": "",
                    "subject": "",
                },
                "hotmail007": {
                    "client_key": "",
                    "mail_type": "hotmail",
                    "quantity": 1,
                    "folder": "inbox",
                },
                "lution": {
                    "api_key": "",
                    "category": "outlook",
                    "quantity": 1,
                    "folder": "inbox",
                },
            },
        },
        "email_db": {
            "engine": "sqlite",
            "mysql": {
                "host": "",
                "port": 3306,
                "user": "",
                "password": "",
                "database": "",
                "charset": "utf8mb4",
            },
        },
    }


def _default_devices() -> dict:
    return {"devices": []}


def _get_callback_queue(pad_code: str) -> queue.Queue:
    key = str(pad_code)
    with CALLBACK_LOCK:
        queue_obj = CALLBACK_QUEUES.get(key)
        if queue_obj is None:
            queue_obj = queue.Queue()
            CALLBACK_QUEUES[key] = queue_obj
    return queue_obj


def _read_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return default


def _write_json(path: Path, payload: dict) -> None:
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def _load_config() -> dict:
    with CONFIG_LOCK:
        config = _read_json(CONFIG_PATH, _default_config())
        if "auth" not in config:
            config["auth"] = _default_config()["auth"]
        panel_defaults = _default_config()["panel"]
        panel_cfg = config.get("panel") or {}
        for key, value in panel_defaults.items():
            panel_cfg.setdefault(key, value)
        config["panel"] = panel_cfg
        if "runtime" not in config:
            config["runtime"] = _default_config()["runtime"]
        if "defaults" not in config:
            config["defaults"] = _default_config()["defaults"]
        if "email" not in config:
            config["email"] = _default_config()["email"]
        if "email_db" not in config:
            config["email_db"] = _default_config()["email_db"]
        _write_json(CONFIG_PATH, config)
        return config


def _save_config(config: dict) -> None:
    with CONFIG_LOCK:
        _write_json(CONFIG_PATH, config)


def _load_devices() -> dict:
    with DEVICES_LOCK:
        data = _read_json(DEVICES_PATH, _default_devices())
        if "devices" not in data:
            data["devices"] = []
        _write_json(DEVICES_PATH, data)
        return data


def _save_devices(data: dict) -> None:
    with DEVICES_LOCK:
        _write_json(DEVICES_PATH, data)


def _db_connect():
    engine = _email_db_engine()
    if engine == "mysql":
        try:
            import pymysql
        except ImportError as exc:
            raise RuntimeError("pymysql not installed") from exc
        cfg = _email_db_config().get("mysql", {})
        host = cfg.get("host")
        user = cfg.get("user")
        password = cfg.get("password")
        database = cfg.get("database")
        port = int(cfg.get("port") or 3306)
        charset = cfg.get("charset") or "utf8mb4"
        if not host or not user or not database:
            raise RuntimeError("mysql config missing host/user/database")
        return pymysql.connect(
            host=host,
            user=user,
            password=password,
            database=database,
            port=port,
            charset=charset,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
            connect_timeout=10,
        )
    conn = sqlite3.connect(EMAIL_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _init_email_db():
    with EMAIL_DB_LOCK:
        engine = _email_db_engine()
        with _db_connect() as conn:
            if engine == "mysql":
                cursor = conn.cursor()
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS email_accounts (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        email VARCHAR(255) NOT NULL,
                        provider VARCHAR(64) NOT NULL,
                        provider_id VARCHAR(128),
                        provider_data LONGTEXT,
                        status VARCHAR(32),
                        activation_link TEXT,
                        created_at BIGINT,
                        updated_at BIGINT,
                        last_error TEXT,
                        UNIQUE KEY idx_email_accounts_email (email)
                    ) CHARACTER SET utf8mb4
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS registered_accounts (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        email VARCHAR(255) NOT NULL,
                        password TEXT,
                        username VARCHAR(255),
                        phone VARCHAR(64),
                        activation_link TEXT,
                        token TEXT,
                        twofa_secret TEXT,
                        status VARCHAR(64),
                        provider VARCHAR(64),
                        created_at BIGINT,
                        updated_at BIGINT,
                        last_error TEXT,
                        UNIQUE KEY idx_registered_accounts_email (email)
                    ) CHARACTER SET utf8mb4
                    """
                )
            else:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS email_accounts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        email TEXT NOT NULL,
                        provider TEXT NOT NULL,
                        provider_id TEXT,
                        provider_data TEXT,
                        status TEXT,
                        activation_link TEXT,
                        created_at INTEGER,
                        updated_at INTEGER,
                        last_error TEXT
                    )
                    """
                )
                conn.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_email_accounts_email ON email_accounts(email)"
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS registered_accounts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        email TEXT NOT NULL,
                        password TEXT,
                        username TEXT,
                        phone TEXT,
                        activation_link TEXT,
                        token TEXT,
                        twofa_secret TEXT,
                        status TEXT,
                        provider TEXT,
                        created_at INTEGER,
                        updated_at INTEGER,
                        last_error TEXT
                    )
                    """
                )
                conn.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_registered_accounts_email ON registered_accounts(email)"
                )


def _db_insert_account(
    email: str,
    provider: str,
    provider_id: Optional[str],
    provider_data: dict,
    status: str = "new",
) -> int:
    now = int(time.time())
    payload = json.dumps(provider_data, ensure_ascii=False)
    with EMAIL_DB_LOCK:
        with _db_connect() as conn:
            engine = _email_db_engine()
            if engine == "mysql":
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO email_accounts
                    (email, provider, provider_id, provider_data, status, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        provider = VALUES(provider),
                        provider_id = VALUES(provider_id),
                        provider_data = VALUES(provider_data),
                        status = VALUES(status),
                        updated_at = VALUES(updated_at)
                    """,
                    (email, provider, provider_id, payload, status, now, now),
                )
                cursor.execute(
                    "SELECT id FROM email_accounts WHERE email = %s",
                    (email,),
                )
                row = cursor.fetchone()
                return int(row["id"]) if row else 0
            try:
                cursor = conn.execute(
                    """
                    INSERT INTO email_accounts
                    (email, provider, provider_id, provider_data, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (email, provider, provider_id, payload, status, now, now),
                )
                return int(cursor.lastrowid)
            except sqlite3.IntegrityError:
                conn.execute(
                    """
                    UPDATE email_accounts
                    SET provider = ?, provider_id = ?, provider_data = ?, status = ?, updated_at = ?
                    WHERE email = ?
                    """,
                    (provider, provider_id, payload, status, now, email),
                )
                cursor = conn.execute(
                    "SELECT id FROM email_accounts WHERE email = ?",
                    (email,),
                )
                row = cursor.fetchone()
                return int(row["id"]) if row else 0


def _db_get_account_by_email(email: str):
    with EMAIL_DB_LOCK:
        with _db_connect() as conn:
            engine = _email_db_engine()
            if engine == "mysql":
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT * FROM email_accounts WHERE email = %s ORDER BY id DESC LIMIT 1",
                    (email,),
                )
                return _row_to_dict(cursor.fetchone())
            cursor = conn.execute(
                "SELECT * FROM email_accounts WHERE email = ? ORDER BY id DESC LIMIT 1",
                (email,),
            )
            return _row_to_dict(cursor.fetchone())


def _db_get_account_by_id(account_id: int):
    with EMAIL_DB_LOCK:
        with _db_connect() as conn:
            engine = _email_db_engine()
            if engine == "mysql":
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT * FROM email_accounts WHERE id = %s",
                    (account_id,),
                )
                return _row_to_dict(cursor.fetchone())
            cursor = conn.execute(
                "SELECT * FROM email_accounts WHERE id = ?",
                (account_id,),
            )
            return _row_to_dict(cursor.fetchone())


def _db_update_account(account_id: int, **fields) -> None:
    if not fields:
        return
    allowed = {
        "status",
        "activation_link",
        "provider_id",
        "provider_data",
        "last_error",
        "updated_at",
    }
    updates = []
    values = []
    for key, value in fields.items():
        if key not in allowed:
            continue
        if key == "provider_data" and isinstance(value, dict):
            value = json.dumps(value, ensure_ascii=False)
        updates.append(key)
        values.append(value)
    if not updates:
        return
    with EMAIL_DB_LOCK:
        with _db_connect() as conn:
            engine = _email_db_engine()
            now = int(time.time())
            if engine == "mysql":
                assignments = ", ".join([f"{key} = %s" for key in updates])
                values.append(now)
                values.append(account_id)
                cursor = conn.cursor()
                cursor.execute(
                    f"UPDATE email_accounts SET {assignments}, updated_at = %s WHERE id = %s",
                    values,
                )
                return
            assignments = ", ".join([f"{key} = ?" for key in updates])
            values.append(now)
            values.append(account_id)
            conn.execute(
                f"UPDATE email_accounts SET {assignments}, updated_at = ? WHERE id = ?",
                values,
            )


def _db_upsert_registered_account(
    email: str,
    password: Optional[str] = None,
    username: Optional[str] = None,
    phone: Optional[str] = None,
    activation_link: Optional[str] = None,
    token: Optional[str] = None,
    twofa_secret: Optional[str] = None,
    status: Optional[str] = None,
    provider: Optional[str] = None,
    last_error: Optional[str] = None,
) -> int:
    now = int(time.time())
    with EMAIL_DB_LOCK:
        with _db_connect() as conn:
            engine = _email_db_engine()
            if engine == "mysql":
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO registered_accounts
                    (email, password, username, phone, activation_link, token, twofa_secret, status, provider, created_at, updated_at, last_error)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        password = VALUES(password),
                        username = VALUES(username),
                        phone = VALUES(phone),
                        activation_link = VALUES(activation_link),
                        token = VALUES(token),
                        twofa_secret = VALUES(twofa_secret),
                        status = VALUES(status),
                        provider = VALUES(provider),
                        updated_at = VALUES(updated_at),
                        last_error = VALUES(last_error)
                    """,
                    (
                        email,
                        password,
                        username,
                        phone,
                        activation_link,
                        token,
                        twofa_secret,
                        status,
                        provider,
                        now,
                        now,
                        last_error,
                    ),
                )
                cursor.execute(
                    "SELECT id FROM registered_accounts WHERE email = %s",
                    (email,),
                )
                row = cursor.fetchone()
                return int(row["id"]) if row else 0
            try:
                cursor = conn.execute(
                    """
                    INSERT INTO registered_accounts
                    (email, password, username, phone, activation_link, token, twofa_secret, status, provider, created_at, updated_at, last_error)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        email,
                        password,
                        username,
                        phone,
                        activation_link,
                        token,
                        twofa_secret,
                        status,
                        provider,
                        now,
                        now,
                        last_error,
                    ),
                )
                return int(cursor.lastrowid)
            except sqlite3.IntegrityError:
                conn.execute(
                    """
                    UPDATE registered_accounts
                    SET password = ?, username = ?, phone = ?, activation_link = ?,
                        token = ?, twofa_secret = ?, status = ?, provider = ?,
                        updated_at = ?, last_error = ?
                    WHERE email = ?
                    """,
                    (
                        password,
                        username,
                        phone,
                        activation_link,
                        token,
                        twofa_secret,
                        status,
                        provider,
                        now,
                        last_error,
                        email,
                    ),
                )
                cursor = conn.execute(
                    "SELECT id FROM registered_accounts WHERE email = ?",
                    (email,),
                )
                row = cursor.fetchone()
                return int(row["id"]) if row else 0


def _db_get_registered_account_by_email(email: str):
    with EMAIL_DB_LOCK:
        with _db_connect() as conn:
            engine = _email_db_engine()
            if engine == "mysql":
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT * FROM registered_accounts WHERE email = %s LIMIT 1",
                    (email,),
                )
                return _row_to_dict(cursor.fetchone())
            cursor = conn.execute(
                "SELECT * FROM registered_accounts WHERE email = ? LIMIT 1",
                (email,),
            )
            return _row_to_dict(cursor.fetchone())


def _db_update_registered_account(email: str, **fields) -> None:
    if not fields:
        return
    allowed = {
        "password",
        "username",
        "phone",
        "activation_link",
        "token",
        "twofa_secret",
        "status",
        "provider",
        "last_error",
    }
    updates = []
    values = []
    for key, value in fields.items():
        if key not in allowed:
            continue
        updates.append(key)
        values.append(value)
    if not updates:
        return
    now = int(time.time())
    with EMAIL_DB_LOCK:
        with _db_connect() as conn:
            engine = _email_db_engine()
            if engine == "mysql":
                assignments = ", ".join([f"{key} = %s" for key in updates])
                values.append(now)
                values.append(email)
                cursor = conn.cursor()
                cursor.execute(
                    f"UPDATE registered_accounts SET {assignments}, updated_at = %s WHERE email = %s",
                    values,
                )
                return
            assignments = ", ".join([f"{key} = ?" for key in updates])
            values.append(now)
            values.append(email)
            conn.execute(
                f"UPDATE registered_accounts SET {assignments}, updated_at = ? WHERE email = ?",
                values,
            )


def _db_list_registered_accounts(limit: int = 200, offset: int = 0, status: Optional[str] = None):
    with EMAIL_DB_LOCK:
        with _db_connect() as conn:
            engine = _email_db_engine()
            if engine == "mysql":
                cursor = conn.cursor()
                if status:
                    cursor.execute(
                        """
                        SELECT * FROM registered_accounts
                        WHERE status = %s
                        ORDER BY updated_at DESC
                        LIMIT %s OFFSET %s
                        """,
                        (status, limit, offset),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT * FROM registered_accounts
                        ORDER BY updated_at DESC
                        LIMIT %s OFFSET %s
                        """,
                        (limit, offset),
                    )
                return [dict(row) for row in cursor.fetchall()]
            if status:
                cursor = conn.execute(
                    """
                    SELECT * FROM registered_accounts
                    WHERE status = ?
                    ORDER BY updated_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (status, limit, offset),
                )
            else:
                cursor = conn.execute(
                    """
                    SELECT * FROM registered_accounts
                    ORDER BY updated_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (limit, offset),
                )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
def _sanitize_device_id(value: str) -> str:
    safe = []
    for ch in value:
        if ch.isalnum() or ch in ("-", "_", "."):
            safe.append(ch)
        else:
            safe.append("_")
    return "".join(safe)


def _log_path_for(device_id: str) -> Path:
    return LOG_DIR / f"{_sanitize_device_id(device_id)}.log"


def _ensure_runtime(device_id: str, log_max_lines: int) -> DeviceRuntime:
    with RUNTIME_LOCK:
        runtime = RUNTIMES.get(device_id)
        if runtime is None:
            runtime = DeviceRuntime(device_id=device_id, log_max_lines=log_max_lines)
            _load_log_tail(runtime)
            RUNTIMES[device_id] = runtime
        return runtime


def _load_log_tail(runtime: DeviceRuntime) -> None:
    path = _log_path_for(runtime.device_id)
    if not path.exists():
        return
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return
    tail = lines[-runtime.log_max_lines :]
    for line in tail:
        runtime.append_log(line)


def _format_ts(value: Optional[float]) -> str:
    if not value:
        return ""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(value))


def _env_items(env: dict) -> List[dict]:
    items = []
    if isinstance(env, dict):
        for key in sorted(env.keys()):
            value = env.get(key)
            items.append({"key": key, "value": "" if value is None else str(value)})
    return items


def _email_config() -> dict:
    config = _load_config()
    email_cfg = config.get("email") or {}
    defaults = _default_config()["email"]
    merged = dict(defaults)
    merged.update(email_cfg)
    default_providers = defaults.get("providers", {})
    merged_providers = {}
    current_providers = merged.get("providers") or {}
    for name, default_cfg in default_providers.items():
        current_cfg = current_providers.get(name) or {}
        merged_providers[name] = {**default_cfg, **current_cfg}
    for name, current_cfg in current_providers.items():
        if name not in merged_providers:
            merged_providers[name] = current_cfg
    merged["providers"] = merged_providers
    config["email"] = merged
    _save_config(config)
    return merged


def _email_db_config() -> dict:
    config = _load_config()
    db_cfg = config.get("email_db") or {}
    defaults = _default_config()["email_db"]
    merged = dict(defaults)
    merged.update(db_cfg)
    mysql_cfg = dict(defaults.get("mysql", {}))
    mysql_cfg.update(merged.get("mysql") or {})
    merged["mysql"] = mysql_cfg
    config["email_db"] = merged
    _save_config(config)
    return merged


def _email_db_engine() -> str:
    cfg = _email_db_config()
    return (cfg.get("engine") or "sqlite").strip().lower()


def _row_to_dict(row):
    if row is None:
        return None
    if isinstance(row, dict):
        return row
    return dict(row)


def _provider_data_from_account(account) -> dict:
    if not account:
        return {}
    data = account.get("provider_data")
    if isinstance(data, dict):
        return data
    if not data:
        return {}
    try:
        return json.loads(data)
    except (TypeError, ValueError):
        return {}


def _extract_html_payload(payload):
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        for key in ("html", "message", "content", "body"):
            value = payload.get(key)
            if isinstance(value, str):
                return value
        data = payload.get("data")
        if isinstance(data, str):
            return data
        if isinstance(data, dict):
            for key in ("html", "message", "content", "body"):
                value = data.get(key)
                if isinstance(value, str):
                    return value
        if isinstance(data, list):
            for item in data:
                if isinstance(item, str):
                    return item
                if isinstance(item, dict):
                    for key in ("html", "message", "content", "body"):
                        value = item.get(key)
                        if isinstance(value, str):
                            return value
    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, str):
                return item
            if isinstance(item, dict):
                for key in ("html", "message", "content", "body"):
                    value = item.get(key)
                    if isinstance(value, str):
                        return value
    return ""


def _extract_links(html_text: str) -> List[str]:
    if not html_text:
        return []
    text = html.unescape(html_text)
    return re.findall(r"https?://[^\\s'\"<>]+", text)


def _pick_activation_link(html_text: str, index: int) -> Optional[str]:
    links = _extract_links(html_text)
    if index < 1:
        index = 1
    if len(links) >= index:
        return links[index - 1]
    return None


def _provider_order(email_cfg: dict) -> List[str]:
    order = email_cfg.get("provider_order") or []
    if isinstance(order, str):
        return [item.strip() for item in order.split(",") if item.strip()]
    if isinstance(order, list):
        return [str(item).strip() for item in order if str(item).strip()]
    return ["anymessage", "hotmail007", "lution"]


def _generate_email_password(length: int = 12) -> str:
    try:
        length = int(length)
    except (TypeError, ValueError):
        length = 12
    length = max(12, length)
    lower = string.ascii_lowercase
    upper = string.ascii_uppercase
    digits = string.digits
    symbols = "!@#$%^&*()-_=+"
    pool = lower + upper + digits + symbols
    chars = [
        secrets.choice(lower),
        secrets.choice(upper),
        secrets.choice(digits),
        secrets.choice(symbols),
    ]
    for _ in range(length - len(chars)):
        chars.append(secrets.choice(pool))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _order_anymessage(email_cfg: dict) -> dict:
    provider_cfg = email_cfg.get("providers", {}).get("anymessage", {})
    token = provider_cfg.get("token")
    if not token:
        raise RuntimeError("anymessage token missing")
    params = {
        "token": token,
        "site": provider_cfg.get("site") or "discord.com",
        "domain": provider_cfg.get("domain") or "gmx.com",
    }
    if provider_cfg.get("regex"):
        params["regex"] = provider_cfg.get("regex")
    if provider_cfg.get("subject"):
        params["subject"] = provider_cfg.get("subject")
    resp = requests.get(
        "https://api.anymessage.shop/email/order",
        params=params,
        timeout=15,
    )
    payload = resp.json()
    if payload.get("status") != "success":
        raise RuntimeError(f"anymessage error: {payload}")
    email = payload.get("email")
    provider_id = payload.get("id")
    if not email or not provider_id:
        raise RuntimeError(f"anymessage invalid response: {payload}")
    password = payload.get("password") or payload.get("pwd")
    if not password:
        password = _generate_email_password()
    return {
        "email": email,
        "provider_id": provider_id,
        "provider_data": {
            "token": token,
            "site": params["site"],
            "domain": params["domain"],
            "password": password,
        },
    }


def _order_hotmail(email_cfg: dict) -> dict:
    provider_cfg = email_cfg.get("providers", {}).get("hotmail007", {})
    client_key = provider_cfg.get("client_key")
    if not client_key:
        raise RuntimeError("hotmail007 client_key missing")
    mail_type = provider_cfg.get("mail_type") or "hotmail"
    quantity = int(provider_cfg.get("quantity") or 1)
    resp = requests.get(
        "https://gapi.hotmail007.com/api/mail/getMail",
        params={
            "clientKey": client_key,
            "mailType": mail_type,
            "quantity": quantity,
        },
        timeout=15,
    )
    payload = resp.json()
    if payload.get("code") != 0 or not payload.get("success"):
        raise RuntimeError(f"hotmail007 error: {payload}")
    data = payload.get("data") or []
    if not data:
        raise RuntimeError("hotmail007 empty data")
    account_str = str(data[0])
    parts = account_str.split(":", 3)
    if len(parts) != 4:
        raise RuntimeError(f"hotmail007 invalid account: {account_str}")
    email = parts[0].strip()
    return {
        "email": email,
        "provider_id": None,
        "provider_data": {
            "client_key": client_key,
            "account": account_str,
            "password": parts[1].strip(),
            "refresh_token": parts[2].strip(),
            "client_id": parts[3].strip(),
        },
    }


def _order_lution(email_cfg: dict) -> dict:
    provider_cfg = email_cfg.get("providers", {}).get("lution", {})
    api_key = provider_cfg.get("api_key")
    if not api_key:
        raise RuntimeError("lution api_key missing")
    category = provider_cfg.get("category") or "outlook"
    quantity = int(provider_cfg.get("quantity") or 1)
    resp = requests.post(
        "https://api.lution.ee/v2/email/buy",
        params={"apikey": api_key},
        json={"category": category, "quantity": quantity},
        timeout=20,
    )
    payload = resp.json()
    if not payload.get("success") or payload.get("error"):
        raise RuntimeError(f"lution error: {payload}")
    emails = payload.get("data", {}).get("emails") or []
    if not emails:
        raise RuntimeError("lution empty emails")
    item = emails[0]
    email = item.get("email")
    if not email:
        raise RuntimeError(f"lution invalid response: {payload}")
    return {
        "email": email,
        "provider_id": str(payload.get("data", {}).get("purchase", {}).get("id") or ""),
        "provider_data": {
            "api_key": api_key,
            "password": item.get("password", ""),
            "access_token": item.get("access_token", ""),
            "refresh_token": item.get("refresh_token", ""),
        },
    }


def _fetch_anymessage_message(account: sqlite3.Row, email_cfg: dict) -> Optional[str]:
    provider_cfg = email_cfg.get("providers", {}).get("anymessage", {})
    data = _provider_data_from_account(account)
    token = provider_cfg.get("token") or data.get("token")
    provider_id = account["provider_id"]
    if not token or not provider_id:
        raise RuntimeError("anymessage missing token or id")
    resp = requests.get(
        "https://api.anymessage.shop/email/getmessage",
        params={"token": token, "id": provider_id},
        timeout=15,
    )
    payload = resp.json()
    if payload.get("status") == "error":
        if payload.get("value") == "wait message":
            return None
        raise RuntimeError(f"anymessage error: {payload}")
    return _extract_html_payload(payload)


def _fetch_hotmail_message(account: sqlite3.Row, email_cfg: dict) -> Optional[str]:
    provider_cfg = email_cfg.get("providers", {}).get("hotmail007", {})
    data = _provider_data_from_account(account)
    client_key = provider_cfg.get("client_key") or data.get("client_key")
    account_str = data.get("account")
    if not client_key or not account_str:
        raise RuntimeError("hotmail007 missing client_key or account")
    folder = provider_cfg.get("folder") or "inbox"
    resp = requests.get(
        "https://gapi.hotmail007.com/v1/mail/getFirstMail",
        params={
            "clientKey": client_key,
            "account": account_str,
            "folder": folder,
        },
        timeout=20,
    )
    payload = resp.json()
    if payload.get("code") != 0 or not payload.get("success", True):
        if payload.get("msg") == "wait message":
            return None
        raise RuntimeError(f"hotmail007 error: {payload}")
    html_text = _extract_html_payload(payload)
    return html_text if html_text else None


def _fetch_lution_message(account: sqlite3.Row, email_cfg: dict) -> Optional[str]:
    provider_cfg = email_cfg.get("providers", {}).get("lution", {})
    data = _provider_data_from_account(account)
    password = data.get("password")
    if not password:
        raise RuntimeError("lution missing password")
    folder = provider_cfg.get("folder") or "inbox"
    resp = requests.get(
        "https://mail.lution.ee/get_messages",
        params={"username": account["email"], "password": password, "folder": folder},
        timeout=20,
    )
    payload = resp.json()
    if payload.get("message") != "Success":
        raise RuntimeError(f"lution error: {payload}")
    html_text = _extract_html_payload(payload)
    return html_text if html_text else None


def _order_email_account(provider: str, email_cfg: dict) -> dict:
    if provider == "anymessage":
        return _order_anymessage(email_cfg)
    if provider == "hotmail007":
        return _order_hotmail(email_cfg)
    if provider == "lution":
        return _order_lution(email_cfg)
    raise RuntimeError(f"unknown provider: {provider}")


def _fetch_email_message(provider: str, account: sqlite3.Row, email_cfg: dict) -> Optional[str]:
    if provider == "anymessage":
        return _fetch_anymessage_message(account, email_cfg)
    if provider == "hotmail007":
        return _fetch_hotmail_message(account, email_cfg)
    if provider == "lution":
        return _fetch_lution_message(account, email_cfg)
    raise RuntimeError(f"unknown provider: {provider}")


def _device_env(device: dict, defaults: dict) -> dict:
    env = os.environ.copy()
    merged = _normalize_device_env(device, defaults)
    for key, value in merged.items():
        if value is None:
            continue
        env[str(key)] = str(value)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _parse_env_text(text: str) -> dict:
    defaults = {}
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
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
        defaults[key] = value
    return defaults


def _load_vmos_env_defaults() -> dict:
    env_path = BASE_DIR / "vmos.env"
    if not env_path.exists():
        raise FileNotFoundError("vmos.env not found")
    text = env_path.read_text(encoding="utf-8", errors="ignore")
    return _parse_env_text(text)

def _resolve_defaults(config: Optional[dict] = None) -> dict:
    if config is None:
        config = _load_config()
    defaults = config.get("defaults") or {}
    if not isinstance(defaults, dict):
        defaults = {}
    try:
        fallback = _load_vmos_env_defaults()
    except (FileNotFoundError, OSError):
        fallback = {}
    merged = {}
    for key, value in fallback.items():
        if key is None:
            continue
        merged[str(key)] = value
    for key, value in defaults.items():
        if key is None:
            continue
        if isinstance(value, str) and not value.strip():
            if merged.get(str(key)):
                continue
        merged[str(key)] = value
    panel_cfg = config.get("panel", {})
    panel_port = panel_cfg.get("port", 5050)
    panel_url = merged.get("VMOS_PANEL_URL") or ""
    if not str(panel_url).strip():
        merged["VMOS_PANEL_URL"] = f"http://127.0.0.1:{panel_port}"
    return merged


def _merge_device_env(defaults: dict, overrides: dict) -> dict:
    merged = {}
    if isinstance(defaults, dict):
        for key, value in defaults.items():
            if key is None:
                continue
            merged[str(key)] = value
    if isinstance(overrides, dict):
        for key, value in overrides.items():
            if key is None:
                continue
            key_str = str(key)
            if value is None:
                continue
            if key_str in REQUIRED_ENV_KEYS and isinstance(value, str) and not value.strip():
                continue
            merged[key_str] = value
    return merged


def _normalize_device_env(device: dict, defaults: dict) -> dict:
    merged = _merge_device_env(defaults, device.get("env", {}))
    pad_code = device.get("pad_code") or device.get("id")
    if pad_code:
        merged["VMOS_PAD_CODE"] = str(pad_code)
    return merged


def _collect_callback_tokens(config: Optional[dict] = None) -> set:
    defaults = _resolve_defaults(config)
    tokens = set()
    default_token = defaults.get("VMOS_CALLBACK_TOKEN")
    if default_token:
        tokens.add(str(default_token))
    devices = _load_devices().get("devices", [])
    for device in devices:
        env = _normalize_device_env(device, defaults)
        token = env.get("VMOS_CALLBACK_TOKEN")
        if token:
            tokens.add(str(token))
    return tokens


def _resolve_runtime_paths(config: dict) -> tuple:
    runtime = config.get("runtime", {})
    python_path = runtime.get("python_path") or sys.executable
    working_dir = runtime.get("working_dir") or str(BASE_DIR)
    script_path = runtime.get("script_path")
    if script_path and Path(script_path).exists():
        resolved_script = script_path
    else:
        panel_script = BASE_DIR / "vmos_cloud_client.py"
        if panel_script.exists():
            resolved_script = str(panel_script)
        else:
            raise FileNotFoundError("vmos_cloud_client.py not found in panel")
    script_path = resolved_script
    return python_path, working_dir, script_path


def _append_runtime_log(runtime: DeviceRuntime, line: str, handle=None) -> None:
    idx = runtime.append_log(line)
    log_path = _log_path_for(runtime.device_id)
    if handle is None:
        try:
            with log_path.open("a", encoding="utf-8") as log_handle:
                log_handle.write(line + "\n")
        except OSError:
            return
    else:
        try:
            handle.write(line + "\n")
        except OSError:
            pass


def _stream_process(device_id: str, process: subprocess.Popen) -> None:
    config = _load_config()
    panel_cfg = config.get("panel", {})
    runtime = _ensure_runtime(device_id, panel_cfg.get("log_max_lines", 5000))
    runtime.status = "running"
    log_path = _log_path_for(device_id)
    try:
        with log_path.open("a", encoding="utf-8") as log_handle:
            _append_runtime_log(runtime, "[panel] process started", log_handle)
            for raw in iter(process.stdout.readline, ""):
                line = raw.rstrip("\n")
                if line:
                    _append_runtime_log(runtime, line, log_handle)
            process.stdout.close()
            exit_code = process.wait()
            runtime.last_exit_code = exit_code
            runtime.status = "stopped"
            runtime.last_stopped_at = time.time()
            _append_runtime_log(
                runtime, f"[panel] process exited with code {exit_code}", log_handle
            )
    except Exception as exc:
        runtime.status = "stopped"
        runtime.last_exit_code = None
        runtime.last_stopped_at = time.time()
        _append_runtime_log(runtime, f"[panel] log reader error: {exc}")


def _start_device(device: dict) -> dict:
    config = _load_config()
    panel_cfg = config.get("panel", {})
    runtime = _ensure_runtime(device["id"], panel_cfg.get("log_max_lines", 5000))
    if runtime.process and runtime.process.poll() is None:
        return {"ok": False, "error": "already running"}

    python_path, working_dir, script_path = _resolve_runtime_paths(config)
    env = _device_env(device, _resolve_defaults(config))

    try:
        process = subprocess.Popen(
            [python_path, script_path],
            cwd=working_dir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="ignore",
            text=True,
            bufsize=1,
        )
    except OSError as exc:
        _append_runtime_log(runtime, f"[panel] failed to start: {exc}")
        return {"ok": False, "error": str(exc)}

    runtime.process = process
    runtime.last_started_at = time.time()
    runtime.status = "running"

    thread = threading.Thread(
        target=_stream_process, args=(device["id"], process), daemon=True
    )
    runtime.thread = thread
    thread.start()
    return {"ok": True}


def _stop_device(device_id: str, timeout_s: int = 8) -> dict:
    config = _load_config()
    panel_cfg = config.get("panel", {})
    runtime = _ensure_runtime(device_id, panel_cfg.get("log_max_lines", 5000))
    process = runtime.process
    if not process or process.poll() is not None:
        runtime.status = "stopped"
        return {"ok": False, "error": "not running"}

    process.terminate()
    waited = 0
    while waited < timeout_s:
        if process.poll() is not None:
            runtime.status = "stopped"
            runtime.last_exit_code = process.returncode
            runtime.last_stopped_at = time.time()
            _append_runtime_log(runtime, "[panel] process terminated")
            return {"ok": True}
        time.sleep(0.5)
        waited += 0.5

    process.kill()
    runtime.status = "stopped"
    runtime.last_exit_code = process.returncode
    runtime.last_stopped_at = time.time()
    _append_runtime_log(runtime, "[panel] process killed")
    return {"ok": True}


def _restart_device(device: dict) -> dict:
    _stop_device(device["id"])
    return _start_device(device)


def _device_status(device: dict) -> dict:
    config = _load_config()
    panel_cfg = config.get("panel", {})
    runtime = _ensure_runtime(device["id"], panel_cfg.get("log_max_lines", 5000))
    running = runtime.process is not None and runtime.process.poll() is None
    if running:
        runtime.status = "running"
    return {
        "id": device["id"],
        "name": device.get("name", device["id"]),
        "status": runtime.status,
        "last_exit_code": runtime.last_exit_code,
        "last_started_at": _format_ts(runtime.last_started_at),
        "last_stopped_at": _format_ts(runtime.last_stopped_at),
    }


app = FastAPI()
config = _load_config()
app.add_middleware(
    SessionMiddleware,
    secret_key=config.get("auth", {}).get("session_secret", secrets.token_hex(32)),
)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _url_for(name: str, **params):
    if name == "static" and "filename" in params and "path" not in params:
        params["path"] = params.pop("filename")
    return app.url_path_for(name, **params)


templates.env.globals["url_for"] = _url_for
_init_email_db()


def _render(request: Request, template: str, **context):
    context["request"] = request
    return templates.TemplateResponse(template, context)


def _is_logged_in(request: Request) -> bool:
    return bool(request.session.get("user"))


def _require_login_json(request: Request):
    if not _is_logged_in(request):
        return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)
    return None


def _require_login_page(request: Request):
    if not _is_logged_in(request):
        return RedirectResponse(url="/login", status_code=302)
    return None


def _require_email_token(request: Request, payload: Optional[dict] = None):
    email_cfg = _email_config()
    expected = email_cfg.get("api_token")
    token = request.headers.get("X-Api-Token") or request.query_params.get("token")
    if not token and payload:
        token = payload.get("token")
    if not expected or token != expected:
        return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)
    return None


@app.api_route("/login", methods=["GET", "POST"])
async def login(request: Request):
    if request.method == "GET":
        if _is_logged_in(request):
            return RedirectResponse(url="/", status_code=302)
        return _render(request, "login.html")

    form = await request.form()
    config = _load_config()
    auth = config.get("auth", {})
    username = (form.get("username") or "").strip()
    password = form.get("password") or ""
    if not username or not password:
        return _render(request, "login.html", error="Missing credentials")

    salt = auth.get("password_salt", "")
    expected = auth.get("password_hash", "")
    if username != auth.get("username"):
        return _render(request, "login.html", error="Invalid credentials")
    if _hash_password(password, salt) != expected:
        return _render(request, "login.html", error="Invalid credentials")

    request.session["user"] = username
    return RedirectResponse(url="/", status_code=302)


@app.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=302)


@app.get("/")
def dashboard(request: Request):
    redirect_resp = _require_login_page(request)
    if redirect_resp:
        return redirect_resp
    config = _load_config()
    devices = _load_devices().get("devices", [])
    statuses = [_device_status(device) for device in devices]
    panel_cfg = config.get("panel", {})
    return _render(
        request,
        "dashboard.html",
        devices=devices,
        statuses=statuses,
        poll_interval=panel_cfg.get("poll_interval_ms", 1200),
    )


@app.get("/device/{device_id}")
def device_detail(request: Request, device_id: str):
    redirect_resp = _require_login_page(request)
    if redirect_resp:
        return redirect_resp
    data = _load_devices()
    device = next((item for item in data.get("devices", []) if item["id"] == device_id), None)
    if not device:
        raise HTTPException(status_code=404)
    config = _load_config()
    panel_cfg = config.get("panel", {})
    merged_env = _normalize_device_env(device, _resolve_defaults(config))
    runtime = _ensure_runtime(device_id, panel_cfg.get("log_max_lines", 5000))
    env_items = _env_items(merged_env)
    return _render(
        request,
        "device.html",
        device=device,
        status=_device_status(device),
        env_items=env_items,
        poll_interval=panel_cfg.get("poll_interval_ms", 1200),
        log_index=runtime.log_index,
    )


@app.api_route("/settings", methods=["GET", "POST"])
async def settings(request: Request):
    redirect_resp = _require_login_page(request)
    if redirect_resp:
        return redirect_resp
    config = _load_config()
    if "email" not in config:
        config["email"] = _default_config()["email"]
    if "email_db" not in config:
        config["email_db"] = _default_config()["email_db"]
    if isinstance(config["email"].get("provider_order"), str):
        config["email"]["provider_order"] = [
            item.strip()
            for item in config["email"]["provider_order"].split(",")
            if item.strip()
        ]
    error = None
    success = None
    if request.method == "POST":
        form = await request.form()
        runtime = config.get("runtime", {})
        runtime["python_path"] = (form.get("python_path") or "").strip()
        runtime["working_dir"] = (form.get("working_dir") or "").strip()
        runtime["script_path"] = (form.get("script_path") or "").strip()
        config["runtime"] = runtime

        defaults_raw = form.get("defaults_json", "{}")
        try:
            defaults = json.loads(defaults_raw) if defaults_raw.strip() else {}
        except json.JSONDecodeError:
            error = "Defaults JSON invalid"
        else:
            config["defaults"] = defaults

        email_cfg = config.get("email") or _default_config()["email"]
        providers = email_cfg.get("providers") or _default_config()["email"]["providers"]
        email_cfg["default_provider"] = (
            (form.get("email_default_provider") or email_cfg.get("default_provider") or "auto")
            .strip()
            .lower()
        )
        order_raw = form.get("email_provider_order", "")
        if order_raw.strip():
            email_cfg["provider_order"] = [item.strip() for item in order_raw.split(",") if item.strip()]

        def _form_int(value, fallback):
            try:
                return int(value)
            except (TypeError, ValueError):
                return fallback

        email_cfg["activation_link_index"] = _form_int(
            form.get("email_link_index"), email_cfg.get("activation_link_index", 3)
        )
        email_cfg["poll_interval_s"] = _form_int(
            form.get("email_poll_interval_s"), email_cfg.get("poll_interval_s", 5)
        )
        email_cfg["poll_timeout_s"] = _form_int(
            form.get("email_poll_timeout_s"), email_cfg.get("poll_timeout_s", 180)
        )

        api_token = (form.get("email_api_token") or "").strip()
        if api_token:
            email_cfg["api_token"] = api_token
        if form.get("reset_email_token"):
            email_cfg["api_token"] = secrets.token_hex(24)

        providers.setdefault("anymessage", {})
        providers.setdefault("hotmail007", {})
        providers.setdefault("lution", {})
        providers["anymessage"]["token"] = (form.get("anymessage_token") or "").strip()
        providers["anymessage"]["site"] = (
            (form.get("anymessage_site") or "discord.com").strip() or "discord.com"
        )
        providers["anymessage"]["domain"] = (
            (form.get("anymessage_domain") or "gmx.com").strip() or "gmx.com"
        )
        providers["anymessage"]["regex"] = (form.get("anymessage_regex") or "").strip()
        providers["anymessage"]["subject"] = (form.get("anymessage_subject") or "").strip()

        providers["hotmail007"]["client_key"] = (form.get("hotmail_client_key") or "").strip()
        providers["hotmail007"]["mail_type"] = (
            (form.get("hotmail_mail_type") or "hotmail").strip() or "hotmail"
        )
        providers["hotmail007"]["quantity"] = _form_int(
            form.get("hotmail_quantity"), providers["hotmail007"].get("quantity", 1)
        )
        providers["hotmail007"]["folder"] = (
            (form.get("hotmail_folder") or "inbox").strip() or "inbox"
        )

        providers["lution"]["api_key"] = (form.get("lution_api_key") or "").strip()
        providers["lution"]["category"] = (
            (form.get("lution_category") or "outlook").strip() or "outlook"
        )
        providers["lution"]["quantity"] = _form_int(
            form.get("lution_quantity"), providers["lution"].get("quantity", 1)
        )
        providers["lution"]["folder"] = (
            (form.get("lution_folder") or "inbox").strip() or "inbox"
        )
        email_cfg["providers"] = providers
        config["email"] = email_cfg

        db_cfg = config.get("email_db") or _default_config()["email_db"]
        db_cfg["engine"] = (
            (form.get("email_db_engine") or db_cfg.get("engine") or "sqlite")
            .strip()
            .lower()
        )
        mysql_cfg = db_cfg.get("mysql") or {}
        mysql_cfg["host"] = (form.get("email_db_host") or mysql_cfg.get("host", "")).strip()
        mysql_cfg["port"] = _form_int(
            form.get("email_db_port"), mysql_cfg.get("port", 3306)
        )
        mysql_cfg["user"] = (form.get("email_db_user") or mysql_cfg.get("user", "")).strip()
        mysql_cfg["database"] = (
            (form.get("email_db_name") or mysql_cfg.get("database", "")).strip()
        )
        mysql_cfg["charset"] = (
            (form.get("email_db_charset") or mysql_cfg.get("charset", "utf8mb4")).strip()
            or "utf8mb4"
        )
        db_password = form.get("email_db_password") or ""
        if db_password:
            mysql_cfg["password"] = db_password
        db_cfg["mysql"] = mysql_cfg
        config["email_db"] = db_cfg

        username = (form.get("username") or "").strip()
        new_password = form.get("new_password") or ""
        if username:
            config.setdefault("auth", {})["username"] = username
        if new_password:
            salt = secrets.token_hex(8)
            config.setdefault("auth", {})["password_salt"] = salt
            config.setdefault("auth", {})["password_hash"] = _hash_password(
                new_password, salt
            )

        if not error:
            _save_config(config)
            success = "Saved"

    defaults_json = json.dumps(config.get("defaults", {}), ensure_ascii=False, indent=2)
    return _render(
        request,
        "settings.html",
        config=config,
        defaults_json=defaults_json,
        error=error,
        success=success,
    )


@app.get(
    "/api/defaults/import",
    summary="导入默认环境变量",
    description="读取 vmos.env 并返回默认环境变量（需要面板登录会话）。",
)
def api_defaults_import(request: Request):
    auth = _require_login_json(request)
    if auth:
        return auth
    try:
        defaults = _load_vmos_env_defaults()
    except FileNotFoundError:
        return JSONResponse({"ok": False, "error": "vmos.env not found"}, status_code=404)
    except OSError as exc:
        return JSONResponse({"ok": False, "error": f"read failed: {exc}"}, status_code=500)
    return {"ok": True, "defaults": defaults}


@app.get("/accounts")
def accounts_page(request: Request):
    redirect_resp = _require_login_page(request)
    if redirect_resp:
        return redirect_resp
    status = request.query_params.get("status", "").strip()
    limit = 200
    accounts = _db_list_registered_accounts(limit=limit, offset=0, status=status or None)
    formatted = []
    for item in accounts:
        created_at = item.get("created_at")
        updated_at = item.get("updated_at")
        entry = dict(item)
        entry["created_at_str"] = _format_ts(created_at)
        entry["updated_at_str"] = _format_ts(updated_at)
        formatted.append(entry)
    return _render(
        request,
        "accounts.html",
        accounts=formatted,
        status=status,
    )


@app.get(
    "/api/devices",
    summary="设备列表",
    description="获取已配置设备列表（需要面板登录会话）。",
)
def api_devices(request: Request):
    auth = _require_login_json(request)
    if auth:
        return auth
    devices = _load_devices().get("devices", [])
    payload = [_device_status(device) for device in devices]
    return {"devices": payload}


@app.post(
    "/api/trigger",
    summary="接收设备回调",
    description="接收设备或脚本回调消息并写入回调队列。",
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "padCode": {"type": "string", "description": "设备ID"},
                            "pad_code": {"type": "string", "description": "设备ID"},
                            "deviceId": {"type": "string", "description": "设备ID"},
                            "token": {"type": "string", "description": "回调鉴权 token"},
                            "event": {"type": "string", "description": "事件名"},
                            "status": {"type": "string", "description": "状态"},
                        },
                        "additionalProperties": True,
                    },
                    "example": {"padCode": "ACXXXX", "event": "done", "token": "TOKEN"},
                },
                "text/plain": {"schema": {"type": "string"}},
            }
        }
    },
)
async def api_trigger(
    request: Request,
    webhook_token: Optional[str] = Security(webhook_api_key_header),
):
    raw = await request.body()
    payload = {}
    if raw:
        try:
            payload = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            payload = {"raw": raw.decode("utf-8", errors="replace")}
    if not isinstance(payload, dict):
        payload = {"raw": payload}

    tokens = _collect_callback_tokens()
    token = payload.get("token") or request.headers.get("X-Webhook-Token")
    if tokens and token not in tokens:
        return JSONResponse({"ok": False, "error": "invalid token"}, status_code=403)

    pad_code = (
        payload.get("padCode")
        or payload.get("padcode")
        or payload.get("pad_code")
        or payload.get("deviceId")
    )
    if pad_code:
        _get_callback_queue(pad_code).put(payload)
        return {"ok": True}

    devices = _load_devices().get("devices", [])
    if len(devices) == 1:
        _get_callback_queue(devices[0]["id"]).put(payload)
        return {"ok": True}

    return JSONResponse({"ok": False, "error": "unknown padCode"}, status_code=400)


@app.get(
    "/api/trigger/next",
    summary="获取回调消息",
    description="长轮询获取指定设备的下一条回调消息。",
)
def api_trigger_next(
    request: Request,
    pad_code: str = Query("", description="设备ID (pad_code)"),
    timeout_s: str = Query("30", description="长轮询超时秒数，0为不等待"),
):
    pad_code = (pad_code or "").strip()
    if not pad_code:
        return JSONResponse({"ok": False, "error": "pad_code required"}, status_code=400)
    timeout_raw = timeout_s
    try:
        timeout_val = float(timeout_raw)
    except (TypeError, ValueError):
        return JSONResponse({"ok": False, "error": "invalid timeout_s"}, status_code=400)
    timeout_val = max(0.0, min(3600.0, timeout_val))

    queue_obj = _get_callback_queue(pad_code)
    try:
        if timeout_val <= 0:
            payload = queue_obj.get_nowait()
        else:
            payload = queue_obj.get(timeout=timeout_val)
    except queue.Empty:
        return JSONResponse({"ok": False, "timeout": True}, status_code=504)

    return {"ok": True, "payload": payload}


@app.post(
    "/api/devices",
    summary="新增设备",
    description="创建新设备（需要面板登录会话）。",
)
def api_device_create(
    request: Request,
    payload: Optional[DeviceCreateRequest] = Body(default=None),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    payload = payload or DeviceCreateRequest()
    device_id = (payload.id or payload.pad_code or "").strip()
    if not device_id:
        return JSONResponse({"ok": False, "error": "id required"}, status_code=400)

    defaults = _resolve_defaults()
    overrides = payload.env or {}
    if not isinstance(defaults, dict):
        defaults = {}
    if not isinstance(overrides, dict):
        overrides = {}
    merged_env = _normalize_device_env({"id": device_id, "env": overrides}, defaults)

    with DEVICES_LOCK:
        data = _read_json(DEVICES_PATH, _default_devices())
        devices = data.get("devices", [])
        if any(item["id"] == device_id for item in devices):
            return JSONResponse({"ok": False, "error": "duplicate id"}, status_code=400)
        device = {
            "id": device_id,
            "name": payload.name or device_id,
            "enabled": bool(payload.enabled),
            "env": merged_env,
        }
        devices.append(device)
        data["devices"] = devices
        _save_devices(data)

    return {"ok": True, "device": device}


@app.post(
    "/api/devices/{device_id}/sync_env",
    summary="同步设备环境变量",
    description="将设备的环境变量与当前全局默认值合并（需要面板登录会话）。",
)
def api_device_sync_env(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    with DEVICES_LOCK:
        data = _read_json(DEVICES_PATH, _default_devices())
        devices = data.get("devices", [])
        device = next((item for item in devices if item["id"] == device_id), None)
        if not device:
            return JSONResponse({"ok": False, "error": "not found"}, status_code=404)
        config = _load_config()
        merged_env = _normalize_device_env(device, _resolve_defaults(config))
        device["env"] = merged_env
        _save_devices(data)
    return {"ok": True, "env": merged_env}


@app.put(
    "/api/devices/{device_id}",
    summary="更新设备",
    description="更新设备名称、启用状态或环境变量（需要面板登录会话）。",
)
def api_device_update(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
    payload: Optional[DeviceUpdateRequest] = Body(default=None),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    payload = payload or DeviceUpdateRequest()
    with DEVICES_LOCK:
        data = _read_json(DEVICES_PATH, _default_devices())
        devices = data.get("devices", [])
        device = next((item for item in devices if item["id"] == device_id), None)
        if not device:
            return JSONResponse({"ok": False, "error": "not found"}, status_code=404)
        if payload.name is not None:
            device["name"] = payload.name or device_id
        if payload.enabled is not None:
            device["enabled"] = bool(payload.enabled)
        if payload.env is not None:
            device["env"] = payload.env or {}
        _save_devices(data)

    return {"ok": True, "device": device}


@app.delete(
    "/api/devices/{device_id}",
    summary="删除设备",
    description="删除设备并停止对应进程（需要面板登录会话）。",
)
def api_device_delete(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    with DEVICES_LOCK:
        data = _read_json(DEVICES_PATH, _default_devices())
        devices = data.get("devices", [])
        updated = [item for item in devices if item["id"] != device_id]
        if len(updated) == len(devices):
            return JSONResponse({"ok": False, "error": "not found"}, status_code=404)
        data["devices"] = updated
        _save_devices(data)
    _stop_device(device_id)
    return {"ok": True}


@app.post(
    "/api/devices/{device_id}/start",
    summary="启动设备",
    description="启动指定设备进程（需要面板登录会话）。",
)
def api_device_start(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    data = _load_devices()
    device = next((item for item in data.get("devices", []) if item["id"] == device_id), None)
    if not device:
        return JSONResponse({"ok": False, "error": "not found"}, status_code=404)
    result = _start_device(device)
    return result


@app.post(
    "/api/devices/{device_id}/stop",
    summary="停止设备",
    description="停止指定设备进程（需要面板登录会话）。",
)
def api_device_stop(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    result = _stop_device(device_id)
    return result


@app.post(
    "/api/devices/{device_id}/restart",
    summary="重启设备",
    description="重启指定设备进程（需要面板登录会话）。",
)
def api_device_restart(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    data = _load_devices()
    device = next((item for item in data.get("devices", []) if item["id"] == device_id), None)
    if not device:
        return JSONResponse({"ok": False, "error": "not found"}, status_code=404)
    result = _restart_device(device)
    return result


@app.get(
    "/api/logs",
    summary="获取日志",
    description="按增量读取设备日志（需要面板登录会话）。",
)
def api_logs(
    request: Request,
    device_id: str = Query("", description="设备ID"),
    after: str = Query("0", description="起始日志序号 (上一页返回的 next)"),
    limit: str = Query("200", description="返回日志条数，最大 1000"),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    device_id = (device_id or "").strip()
    if not device_id:
        return JSONResponse({"ok": False, "error": "device_id required"}, status_code=400)
    try:
        after_val = int(after)
        limit_val = max(1, min(1000, int(limit)))
    except ValueError:
        return JSONResponse({"ok": False, "error": "invalid params"}, status_code=400)

    config = _load_config()
    panel_cfg = config.get("panel", {})
    runtime = _ensure_runtime(device_id, panel_cfg.get("log_max_lines", 5000))
    lines = runtime.get_logs_after(after_val, limit_val)
    next_idx = after_val
    if lines:
        next_idx = lines[-1]["idx"]
    return {"ok": True, "lines": lines, "next": next_idx}


@app.post(
    "/api/logs/clear",
    summary="清空日志",
    description="清空指定设备日志（需要面板登录会话）。",
)
def api_logs_clear(
    request: Request,
    payload: Optional[LogsClearRequest] = Body(default=None),
):
    auth = _require_login_json(request)
    if auth:
        return auth
    device_id = (payload.device_id if payload else "").strip()
    if not device_id:
        return JSONResponse({"ok": False, "error": "device_id required"}, status_code=400)
    config = _load_config()
    panel_cfg = config.get("panel", {})
    runtime = _ensure_runtime(device_id, panel_cfg.get("log_max_lines", 5000))
    runtime.log_buffer.clear()
    runtime.log_index = 0
    log_path = _log_path_for(device_id)
    try:
        log_path.unlink(missing_ok=True)
    except OSError:
        pass
    return {"ok": True}


@app.get(
    "/api/email/providers",
    summary="邮箱供应商列表",
    description="获取邮箱供应商配置（需要 X-Api-Token）。",
)
def api_email_providers(
    request: Request,
    api_token: Optional[str] = Security(email_api_key_header),
):
    auth = _require_email_token(request)
    if auth:
        return auth
    email_cfg = _email_config()
    order = _provider_order(email_cfg)
    providers = sorted((email_cfg.get("providers") or {}).keys())
    return {
        "ok": True,
        "default_provider": email_cfg.get("default_provider", "auto"),
        "provider_order": order,
        "providers": providers,
    }


@app.post(
    "/api/doubao/captcha/solve",
    summary="使用豆包AI识别验证码",
    description="接收验证码图片和问题，调用豆包API识别并返回点选或拖动的百分比坐标（需要 X-Api-Token）。",
)
def api_doubao_captcha_solve(
    request: Request,
    payload: DoubaoCaptchaRequest,
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    provider = (payload.provider or "").strip().lower() if payload else ""
    email_cfg = _email_config()
    if not provider:
        provider = email_cfg.get("default_provider", "auto")
    order = _provider_order(email_cfg)
    errors = []
    selected = [provider] if provider != "auto" else order
    for candidate in selected:
        try:
            result = _order_email_account(candidate, email_cfg)
            email = result["email"]
            provider_id = result.get("provider_id")
            provider_data = result.get("provider_data") or {}
            account_id = _db_insert_account(
                email=email,
                provider=candidate,
                provider_id=provider_id,
                provider_data=provider_data,
            )
            username = email.split("@", 1)[0] if "@" in email else email
            response = {
                "ok": True,
                "account_id": account_id,
                "email": email,
                "provider": candidate,
                "provider_id": provider_id,
                "username": username,
            }
            if payload and payload.include_raw:
                response["data"] = provider_data
            if "password" in provider_data:
                response["password"] = provider_data.get("password")
            return response
        except Exception as exc:
            errors.append(f"{candidate}: {exc}")
            continue
    return JSONResponse({"ok": False, "error": "no provider available", "detail": errors}, status_code=502)


@app.post(
    "/api/email/activate",
    summary="获取激活链接",
    description="轮询邮箱并解析激活链接（需要 X-Api-Token）。",
)
def api_email_activate(
    request: Request,
    payload: Optional[EmailActivateRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    email = (payload.email or "").strip() if payload else ""
    password = (
        (payload.password or payload.pwd or "").strip() if payload else ""
    )
    phone = (payload.phone or "").strip() if payload else ""
    username = (payload.username or "").strip() if payload else ""
    account_id = payload.account_id if payload else None
    email_cfg = _email_config()
    if account_id:
        account = _db_get_account_by_id(int(account_id))
    else:
        if not email:
            return JSONResponse({"ok": False, "error": "email or account_id required"}, status_code=400)
        account = _db_get_account_by_email(email)
    if not account:
        return JSONResponse({"ok": False, "error": "account not found"}, status_code=404)
    provider_data = _provider_data_from_account(account)
    if not password:
        password = (provider_data.get("password") or provider_data.get("pwd") or "").strip()
    if not password and account.get("provider") == "anymessage":
        password = _generate_email_password()
        provider_data["password"] = password
        _db_update_account(account["id"], provider_data=provider_data)
    if not username:
        username = account["email"].split("@", 1)[0] if "@" in account["email"] else account["email"]

    link_index = payload.link_index if payload else None
    try:
        link_index = int(link_index) if link_index is not None else int(
            email_cfg.get("activation_link_index", 3)
        )
    except (TypeError, ValueError):
        link_index = int(email_cfg.get("activation_link_index", 3))

    timeout_s = payload.timeout_s if payload else None
    try:
        timeout_s = int(timeout_s) if timeout_s is not None else int(
            email_cfg.get("poll_timeout_s", 180)
        )
    except (TypeError, ValueError):
        timeout_s = int(email_cfg.get("poll_timeout_s", 180))
    interval_s = payload.poll_interval_s if payload else None
    try:
        interval_s = int(interval_s) if interval_s is not None else int(
            email_cfg.get("poll_interval_s", 5)
        )
    except (TypeError, ValueError):
        interval_s = int(email_cfg.get("poll_interval_s", 5))

    if account["activation_link"]:
        reg_id = _db_upsert_registered_account(
            email=account["email"],
            password=password,
            username=username,
            phone=phone,
            activation_link=account["activation_link"],
            provider=account["provider"],
            status="wait_email_activation",
        )
        return {
            "ok": True,
            "account_id": reg_id,
            "email": account["email"],
            "provider": account["provider"],
            "activation_link": account["activation_link"],
            "status": "wait_email_activation",
        }

    deadline = time.monotonic() + timeout_s
    last_error = None
    while time.monotonic() < deadline:
        try:
            html_text = _fetch_email_message(account["provider"], account, email_cfg)
            if html_text:
                link = _pick_activation_link(html_text, link_index)
                if link:
                    _db_update_account(
                        account["id"],
                        activation_link=link,
                        status="activated",
                        last_error=None,
                    )
                    reg_id = _db_upsert_registered_account(
                        email=account["email"],
                        password=password,
                        username=username,
                        phone=phone,
                        activation_link=link,
                        provider=account["provider"],
                        status="wait_email_activation",
                    )
                    response = {
                        "ok": True,
                        "account_id": reg_id,
                        "email": account["email"],
                        "provider": account["provider"],
                        "activation_link": link,
                        "status": "wait_email_activation",
                    }
                    if payload and payload.include_links:
                        response["links"] = _extract_links(html_text)
                    return response
            last_error = "message not ready"
        except Exception as exc:
            last_error = str(exc)
        time.sleep(interval_s)

    _db_update_account(account["id"], last_error=last_error, status="wait")
    return JSONResponse({"ok": False, "error": "timeout", "detail": last_error}, status_code=504)


@app.post(
    "/api/email/mark",
    summary="标记邮箱状态",
    description="更新邮箱账号状态（需要 X-Api-Token）。",
)
def api_email_mark(
    request: Request,
    payload: Optional[EmailMarkRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    email = (payload.email or "").strip() if payload else ""
    account_id = payload.account_id if payload else None
    status = (payload.status or "").strip().lower() if payload else ""
    if not status:
        return JSONResponse({"ok": False, "error": "status required"}, status_code=400)
    if account_id:
        account = _db_get_account_by_id(int(account_id))
    else:
        if not email:
            return JSONResponse({"ok": False, "error": "email or account_id required"}, status_code=400)
        account = _db_get_account_by_email(email)
    if not account:
        return JSONResponse({"ok": False, "error": "account not found"}, status_code=404)
    _db_update_account(account["id"], status=status)
    return {"ok": True}


@app.get(
    "/api/accounts",
    summary="账号列表",
    description="查询注册账号列表（需要 X-Api-Token）。",
)
def api_accounts_list(
    request: Request,
    api_token: Optional[str] = Security(email_api_key_header),
    status: str = Query("", description="账号状态过滤"),
    limit: str = Query("200", description="返回条数，最大 1000"),
    offset: str = Query("0", description="偏移量"),
):
    auth = _require_email_token(request)
    if auth:
        return auth
    status = (status or "").strip()
    try:
        limit_val = max(1, min(1000, int(limit)))
        offset_val = max(0, int(offset))
    except ValueError:
        return JSONResponse({"ok": False, "error": "invalid limit/offset"}, status_code=400)
    accounts = _db_list_registered_accounts(limit=limit_val, offset=offset_val, status=status or None)
    return {"ok": True, "accounts": accounts}


def _require_account_email(payload):
    email = (payload.get("email") or "").strip()
    if not email:
        return None, (JSONResponse({"ok": False, "error": "email required"}, status_code=400))
    account = _db_get_registered_account_by_email(email)
    if not account:
        return None, (JSONResponse({"ok": False, "error": "account not found"}, status_code=404))
    return email, None


@app.post(
    "/api/account/status",
    summary="更新账号状态",
    description="更新注册账号状态（需要 X-Api-Token）。",
)
def api_account_status(
    request: Request,
    payload: Optional[AccountStatusRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    email, error = _require_account_email(payload_data)
    if error:
        return error
    status = (payload.status or "").strip().lower() if payload else ""
    if not status:
        return JSONResponse({"ok": False, "error": "status required"}, status_code=400)
    _db_update_registered_account(email, status=status)
    return {"ok": True}


@app.post(
    "/api/account/activate_done",
    summary="标记账号已激活",
    description="将账号状态标记为 activated（需要 X-Api-Token）。",
)
def api_account_activate_done(
    request: Request,
    payload: Optional[AccountActivateDoneRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    email, error = _require_account_email(payload_data)
    if error:
        return error
    _db_update_registered_account(email, status="activated")
    return {"ok": True}


@app.post(
    "/api/account/token",
    summary="更新账号 token",
    description="更新注册账号 token（需要 X-Api-Token）。",
)
def api_account_token(
    request: Request,
    payload: Optional[AccountTokenRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    email, error = _require_account_email(payload_data)
    if error:
        return error
    token = payload.token if payload else None
    if not token:
        return JSONResponse({"ok": False, "error": "token required"}, status_code=400)
    _db_update_registered_account(email, token=token)
    return {"ok": True}


@app.post(
    "/api/account/2fa",
    summary="更新账号 2FA",
    description="更新注册账号 2FA 密钥（需要 X-Api-Token）。",
)
def api_account_twofa(
    request: Request,
    payload: Optional[AccountTwoFARequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    email, error = _require_account_email(payload_data)
    if error:
        return error
    twofa = (
        payload.twofa_secret or payload.twofa if payload else None
    )
    if not twofa:
        return JSONResponse({"ok": False, "error": "twofa_secret required"}, status_code=400)
    _db_update_registered_account(email, twofa_secret=twofa)
    return {"ok": True}


@app.post(
    "/api/account/phone",
    summary="更新账号手机号",
    description="更新注册账号手机号（需要 X-Api-Token）。",
)
def api_account_phone(
    request: Request,
    payload: Optional[AccountPhoneRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    email, error = _require_account_email(payload_data)
    if error:
        return error
    phone = payload.phone if payload else None
    if not phone:
        return JSONResponse({"ok": False, "error": "phone required"}, status_code=400)
    _db_update_registered_account(email, phone=phone)
    return {"ok": True}


@app.post(
    "/api/account/username",
    summary="更新账号用户名",
    description="更新注册账号用户名（需要 X-Api-Token）。",
)
def api_account_username(
    request: Request,
    payload: Optional[AccountUsernameRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    email, error = _require_account_email(payload_data)
    if error:
        return error
    username = payload.username if payload else None
    if not username:
        return JSONResponse({"ok": False, "error": "username required"}, status_code=400)
    _db_update_registered_account(email, username=username)
    return {"ok": True}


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


def _extract_json_object(text: str) -> Optional[str]:
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    return text[start : end + 1]


def _read_autoo_padcode(client, device_id: str, config_path: str):
    read_cmd = f"cat {config_path} 2>/dev/null"
    response = client.sync_adb_command(device_id, read_cmd)
    if not isinstance(response, dict):
        return None, None, f"invalid adb response: {response}"
    code = response.get("code")
    if code is not None and code not in (0, 200, "0", "200"):
        error_msg = response.get("msg") or response.get("message") or "ADB command failed"
        return None, None, error_msg
    output = _extract_adb_output(response)
    json_text = _extract_json_object(output)
    if not json_text:
        return None, None, "autoo config not found"
    try:
        payload = json.loads(json_text)
    except json.JSONDecodeError as exc:
        return None, None, f"autoo config parse failed: {exc}"
    pad_code = payload.get("padCode") or payload.get("pad_code") or payload.get("padcode")
    if not pad_code:
        return None, payload, "padCode not found in autoo config"
    return str(pad_code), payload, None


@app.post(
    "/api/devices/{device_id}/padcode",
    summary="读取AutoO配置中的padCode",
    description="通过ADB读取AutoO配置文件中的padCode（需要 X-Api-Token）。",
)
def api_device_padcode(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
    payload: Optional[AdbPadcodeRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth

    data = _load_devices()
    device = next((item for item in data.get("devices", []) if item["id"] == device_id), None)
    if not device:
        return JSONResponse({"ok": False, "error": "device not found"}, status_code=404)

    config = _load_config()
    defaults = _resolve_defaults(config)
    device_env = _normalize_device_env(device, defaults)

    access_key = device_env.get("VMOS_ACCESS_KEY_ID", "")
    secret_key = device_env.get("VMOS_SECRET_ACCESS_KEY", "")
    host = device_env.get("VMOS_HOST", "api.vmoscloud.com")
    timeout = int(device_env.get("VMOS_TIMEOUT_S", "30"))

    if not access_key or not secret_key:
        return JSONResponse(
            {"ok": False, "error": "VMOS credentials not configured for device"},
            status_code=400,
        )

    config_path = payload.config_path if payload else None
    if not config_path:
        config_path = device_env.get("VMOS_AUTOO_CONFIG_PATH") or "/sdcard/autoo_config.json"
    config_path = str(config_path).strip() or "/sdcard/autoo_config.json"

    try:
        from vmos_cloud_client import VMOSCloudClient

        client = VMOSCloudClient(
            access_key_id=access_key,
            secret_access_key=secret_key,
            host=host,
            timeout=timeout,
        )

        adb_response = client.set_adb_status(device_id, open_status=1)
        if not isinstance(adb_response, dict):
            return JSONResponse(
                {"ok": False, "error": f"Invalid ADB response: {adb_response}"},
                status_code=500,
            )
        adb_code = adb_response.get("code")
        if adb_code not in (0, 200, "0", "200"):
            error_msg = (
                adb_response.get("msg")
                or adb_response.get("message")
                or "Failed to enable ADB"
            )
            return JSONResponse(
                {"ok": False, "error": error_msg, "response": adb_response},
                status_code=500,
            )

        pad_code, payload_raw, error = _read_autoo_padcode(client, device_id, config_path)
        if error:
            status_code = 404 if "not found" in error else 500
            return JSONResponse({"ok": False, "error": error}, status_code=status_code)

        result = {
            "ok": True,
            "device_id": device_id,
            "config_path": config_path,
            "pad_code": pad_code,
        }
        if payload and payload.include_raw:
            result["config"] = payload_raw
        return result
    except ImportError:
        return JSONResponse(
            {"ok": False, "error": "vmos_cloud_client module not found"},
            status_code=500,
        )
    except Exception as exc:
        return JSONResponse(
            {"ok": False, "error": f"read padCode failed: {str(exc)}"},
            status_code=500,
        )


@app.post(
    "/api/devices/{device_id}/preview",
    summary="生成预览图",
    description="调用VMOS generatePreview 生成云机预览图（需要 X-Api-Token）。",
)
def api_device_preview(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
    payload: Optional[PreviewRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth

    data = _load_devices()
    device = next((item for item in data.get("devices", []) if item["id"] == device_id), None)
    if not device:
        return JSONResponse({"ok": False, "error": "device not found"}, status_code=404)

    config = _load_config()
    defaults = _resolve_defaults(config)
    device_env = _normalize_device_env(device, defaults)

    access_key = device_env.get("VMOS_ACCESS_KEY_ID", "")
    secret_key = device_env.get("VMOS_SECRET_ACCESS_KEY", "")
    host = device_env.get("VMOS_HOST", "api.vmoscloud.com")
    timeout = int(device_env.get("VMOS_TIMEOUT_S", "30"))

    if not access_key or not secret_key:
        return JSONResponse(
            {"ok": False, "error": "VMOS credentials not configured for device"},
            status_code=400,
        )

    rotation = payload.rotation if payload else 0
    broadcast = payload.broadcast if payload else False
    try:
        rotation_val = int(rotation)
    except (TypeError, ValueError):
        rotation_val = 0
    if payload and payload.timeout_s is not None:
        try:
            timeout = int(payload.timeout_s)
        except (TypeError, ValueError):
            pass
        else:
            timeout = max(1, min(300, timeout))

    try:
        from vmos_cloud_client import VMOSCloudClient

        client = VMOSCloudClient(
            access_key_id=access_key,
            secret_access_key=secret_key,
            host=host,
            timeout=timeout,
        )
        response = client.get_screenshot(device_id, rotation=rotation_val, broadcast=broadcast)
        if not isinstance(response, dict):
            return JSONResponse(
                {"ok": False, "error": f"Invalid response: {response}"},
                status_code=500,
            )
        code = response.get("code")
        if code not in (0, 200, "0", "200"):
            error_msg = response.get("msg") or response.get("message") or "preview failed"
            return JSONResponse(
                {"ok": False, "error": error_msg, "response": response},
                status_code=500,
            )
        return {
            "ok": True,
            "device_id": device_id,
            "rotation": rotation_val,
            "broadcast": bool(broadcast),
            "response": response,
        }
    except ImportError:
        return JSONResponse(
            {"ok": False, "error": "vmos_cloud_client module not found"},
            status_code=500,
        )
    except Exception as exc:
        return JSONResponse(
            {"ok": False, "error": f"preview failed: {str(exc)}"},
            status_code=500,
        )


@app.post(
    "/api/devices/{device_id}/screenshot",
    summary="ADB截图",
    description="通过ADB执行截图命令（需要 X-Api-Token）。",
)
def api_device_screenshot(
    request: Request,
    device_id: str = ApiPath(..., description="设备ID"),
    payload: Optional[AdbScreenshotRequest] = Body(default=None),
    api_token: Optional[str] = Security(email_api_key_header),
):
    """
    执行ADB截图命令
    
    支持两种模式：
    1. 只截图到设备：return_base64=false，截图保存到指定路径
    2. 截图并返回base64：return_base64=true，截图后读取并返回base64编码
    
    使用示例：
    ```bash
    # 只截图到设备
    curl -X POST http://127.0.0.1:5050/api/devices/ACPXXXX/screenshot \
      -H "Content-Type: application/json" \
      -H "X-Api-Token: YOUR_TOKEN" \
      -d '{"save_path": "/sdcard/screenshot.png"}'
    
    # 截图并返回base64
    curl -X POST http://127.0.0.1:5050/api/devices/ACPXXXX/screenshot \
      -H "Content-Type: application/json" \
      -H "X-Api-Token: YOUR_TOKEN" \
      -d '{"return_base64": true}'
    ```
    """
    payload_data = payload.model_dump(exclude_none=True) if payload else {}
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    
    # 获取设备配置
    data = _load_devices()
    device = next((item for item in data.get("devices", []) if item["id"] == device_id), None)
    if not device:
        return JSONResponse({"ok": False, "error": "device not found"}, status_code=404)
    
    # 获取VMOS配置
    config = _load_config()
    defaults = _resolve_defaults(config)
    device_env = _normalize_device_env(device, defaults)
    
    # 获取VMOS API凭证
    access_key = device_env.get("VMOS_ACCESS_KEY_ID", "")
    secret_key = device_env.get("VMOS_SECRET_ACCESS_KEY", "")
    host = device_env.get("VMOS_HOST", "api.vmoscloud.com")
    timeout = int(device_env.get("VMOS_TIMEOUT_S", "30"))
    
    if not access_key or not secret_key:
        return JSONResponse(
            {"ok": False, "error": "VMOS credentials not configured for device"},
            status_code=400
        )
    
    # 处理请求参数
    payload_data = payload or AdbScreenshotRequest()
    save_path = payload_data.save_path or "/sdcard/screenshot.png"
    return_base64 = payload_data.return_base64 or False
    timeout_s = max(1, min(300, payload_data.timeout_s))
    
    try:
        # 导入VMOSCloudClient
        from vmos_cloud_client import VMOSCloudClient
        
        # 创建客户端
        request_timeout = max(timeout, timeout_s + 5)
        client = VMOSCloudClient(
            access_key_id=access_key,
            secret_access_key=secret_key,
            host=host,
            timeout=request_timeout
        )

        # Ensure ADB is enabled before running screencap.
        adb_response = client.set_adb_status(device_id, open_status=1)
        if not isinstance(adb_response, dict):
            return JSONResponse(
                {"ok": False, "error": f"Invalid ADB response: {adb_response}"},
                status_code=500
            )
        adb_code = adb_response.get("code")
        if adb_code not in (0, 200, "0", "200"):
            error_msg = (
                adb_response.get("msg")
                or adb_response.get("message")
                or "Failed to enable ADB"
            )
            return JSONResponse(
                {"ok": False, "error": error_msg, "response": adb_response},
                status_code=500
            )
        
        # 执行截图命令
        screencap_cmd = f"screencap -p {save_path}"
        response = client.sync_adb_command(device_id, screencap_cmd, timeout_s=timeout_s)
        
        # 检查命令执行结果
        if not isinstance(response, dict):
            return JSONResponse(
                {"ok": False, "error": f"Invalid response: {response}"},
                status_code=500
            )
        
        code = response.get("code")
        if code not in (0, 200, "0", "200"):
            error_msg = response.get("msg") or response.get("message") or "ADB command failed"
            return JSONResponse(
                {"ok": False, "error": error_msg, "response": response},
                status_code=500
            )
        
        result = {
            "ok": True,
            "device_id": device_id,
            "save_path": save_path,
            "adb_response": response
        }
        
        # 如果需要返回base64编码的截图
        if return_base64:
            # 读取截图文件并转换为base64
            read_cmd = f"base64 {save_path}"
            read_response = client.sync_adb_command(device_id, read_cmd, timeout_s=timeout_s)
            
            if not isinstance(read_response, dict):
                return JSONResponse(
                    {"ok": True, "screenshot_saved": True, "base64_error": "Failed to read screenshot"},
                    status_code=200
                )
            
            read_code = read_response.get("code")
            if read_code in (0, 200, "0", "200"):
                # 获取base64数据
                base64_data = read_response.get("data") or read_response.get("msg") or read_response.get("message")
                if base64_data:
                    result["base64"] = base64_data
                else:
                    result["base64_error"] = "No base64 data in response"
            else:
                result["base64_error"] = "Failed to convert screenshot to base64"
        else:
            result["screenshot_saved"] = True
        
        return result
        
    except ImportError:
        return JSONResponse(
            {"ok": False, "error": "vmos_cloud_client module not found"},
            status_code=500
        )
    except Exception as exc:
        return JSONResponse(
            {"ok": False, "error": f"screenshot failed: {str(exc)}"},
            status_code=500
        )


@app.post(
    "/api/hcaptcha/solve",
    summary="识别hCaptcha验证码",
    description="接收预览图的base64编码和谜题文本，调用识别服务并返回结果（需要 X-Api-Token）。",
)
def api_hcaptcha_solve(
    request: Request,
    payload: HcaptchaSolveRequest,
    api_token: Optional[str] = Security(email_api_key_header),
):
    """
    hCaptcha验证码识别接口
    
    接收参数：
    - image_base64: 图片的base64编码（必需）
    - text_instructions: 验证码谜题文本（必需）
    - click_type: 验证码类型，默认 hcap2（可选）
    - action: 动作类型，swipe（拖拽）或 click（点击），默认 swipe（可选）
    - use_json: 是否使用JSON格式，默认 true（可选）
    - max_attempts: 最大尝试次数，默认 8（可选）
    - interval_ms: 轮询间隔毫秒数，默认 2000（可选）
    - 备注：图片大小限制 10MB，最长等待 15 秒
    
    使用示例：
    ```bash
    curl -X POST http://127.0.0.1:5050/api/hcaptcha/solve \
      -H "Content-Type: application/json" \
      -H "X-Api-Token: YOUR_TOKEN" \
      -d '{
        "image_base64": "iVBORw0KGgoAAAANSUhEUg...",
        "text_instructions": "please drag the shape half on the right to complete the shape",
        "click_type": "hcap2",
        "action": "swipe"
      }'
    ```
    
    返回格式：
    ```json
    {
      "ok": true,
      "coordinates": [
        {"x": 563, "y": 544},
        {"x": 198, "y": 597}
      ],
      "actions": [
        {
          "type": "swipe",
          "startX": 563,
          "startY": 444,
          "endX": 563,
          "endY": 644,
          "durationMs": 529
        }
      ],
      "rawRequest": "move:x=563,y=544;x=198,y=597"
    }
    ```
    """
    payload_data = payload.model_dump(exclude_none=True)
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    
    try:
        # 导入 hcaptcha_solver
        import sys
        from pathlib import Path
        
        # 确保 panel 目录在 Python 路径中
        panel_dir = BASE_DIR
        if str(panel_dir) not in sys.path:
            sys.path.insert(0, str(panel_dir))
        
        from hcaptcha_solver import solve_hcaptcha, set_debug_mode
        
        # 临时禁用调试模式以减少日志输出
        set_debug_mode(False)
        
        # 将 base64 保存到临时文件
        import tempfile
        import base64 as b64
        
        max_image_bytes = 10 * 1024 * 1024
        max_wait_ms = 15000
        max_base64_len = ((max_image_bytes + 2) // 3) * 4
        
        # 优先使用 image_base64，否则使用 image_url
        if payload.image_base64:
            # 处理 base64 编码
            image_data = payload.image_base64
            if image_data.startswith("data:image/"):
                image_data = image_data.split(",", 1)[1] if "," in image_data else ""
            image_data = "".join(image_data.split())
            
            if len(image_data) > max_base64_len:
                return JSONResponse(
                    {"ok": False, "error": "image too large (max 10MB)"},
                    status_code=413
                )
            
            # 解码 base64 数据
            try:
                padding_len = (-len(image_data)) % 4
                if padding_len:
                    image_data = f"{image_data}{'=' * padding_len}"
                image_bytes = b64.b64decode(image_data, validate=True)
            except Exception as exc:
                return JSONResponse(
                    {"ok": False, "error": f"invalid base64 data: {str(exc)}"},
                    status_code=400
                )
            if len(image_bytes) > max_image_bytes:
                return JSONResponse(
                    {"ok": False, "error": "image too large (max 10MB)"},
                    status_code=413
                )
        elif payload.image_url:
            # 从 URL 下载图片
            image_url = payload.image_url.strip()
            if not image_url:
                return JSONResponse(
                    {"ok": False, "error": "image_url is required when image_base64 is not provided"},
                    status_code=400
                )
            
            try:
                response = requests.get(image_url, timeout=30)
                response.raise_for_status()
                image_bytes = response.content
            except Exception as exc:
                return JSONResponse(
                    {"ok": False, "error": f"failed to download image from URL: {str(exc)}"},
                    status_code=400
                )
            
            if len(image_bytes) > max_image_bytes:
                return JSONResponse(
                    {"ok": False, "error": "image too large (max 10MB)"},
                    status_code=413
                )
        else:
            return JSONResponse(
                {"ok": False, "error": "Either image_base64 or image_url is required"},
                status_code=400
            )
        
        # 保存到临时文件
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as temp_file:
                temp_path = temp_file.name
                temp_file.write(image_bytes)

            interval_ms = payload.interval_ms if payload.interval_ms is not None else 2000
            try:
                interval_ms = int(interval_ms)
            except (TypeError, ValueError):
                interval_ms = 2000
            if interval_ms <= 0:
                interval_ms = 2000

            max_attempts = payload.max_attempts if payload.max_attempts is not None else 30
            try:
                max_attempts = int(max_attempts)
            except (TypeError, ValueError):
                max_attempts = 30
            if max_attempts <= 0:
                max_attempts = 1

            max_attempts_limit = max(1, (max_wait_ms // interval_ms) + 1)
            if max_attempts > max_attempts_limit:
                max_attempts = max_attempts_limit
        
            # 调用识别服务
            result = solve_hcaptcha(
                image_path=temp_path,
                text_instructions=payload.text_instructions,
                options={
                    "click_type": payload.click_type or "hcap2",
                    "action": payload.action or "swipe",
                    "use_json": payload.use_json if payload.use_json is not None else True,
                    "max_attempts": max_attempts,
                    "interval_ms": interval_ms,
                }
            )
        finally:
            if temp_path:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass
        
        # 返回结果
        if result.get("success"):
            return JSONResponse({
                "ok": True,
                "coordinates": result.get("coordinates", []),
                "actions": result.get("actions", []),
                "rawRequest": result.get("data", {}).get("rawRequest") if result.get("data") else None,
            })
        else:
            return JSONResponse(
                {"ok": False, "error": result.get("error", "unknown error")},
                status_code=500
            )
            
    except ImportError as exc:
        return JSONResponse(
            {"ok": False, "error": f"hcaptcha_solver module not found: {str(exc)}"},
            status_code=500
        )
    except Exception as exc:
        return JSONResponse(
            {"ok": False, "error": f"captcha solve failed: {str(exc)}"},
            status_code=500
        )


@app.post(
    "/api/doubao/captcha/solve",
    summary="使用豆包AI识别验证码",
    description="接收验证码图片和问题，调用豆包API识别并返回点选或拖动的百分比坐标（需要 X-Api-Token）。",
)
def api_doubao_captcha_solve(
    request: Request,
    payload: DoubaoCaptchaRequest,
    api_token: Optional[str] = Security(email_api_key_header),
):
    """
    豆包AI验证码识别接口
    
    接收参数：
    - image_base64: 图片的base64编码（与image_url二选一，优先使用此字段）
    - image_url: 图片的URL地址（与image_base64二选一，当image_base64为空时使用）
    - question: 验证码问题（必需），例如：'你看见了什么？'
    - model: 豆包模型名称，默认 doubao-seed-1-8-251228（可选）
    
    使用示例：
    ```bash
    curl -X POST http://127.0.0.1:5050/api/doubao/captcha/solve \
      -H "Content-Type: application/json" \
      -H "X-Api-Token: YOUR_TOKEN" \
      -d '{
        "image_base64": "iVBORw0KGgoAAAANSUhEUg...",
        "question": "你看见了什么？"
      }'
    ```
    
    返回格式：
    ```json
    {
      "ok": true,
      "model": "doubao-seed-1-8-251228",
      "question": "你看见了什么？",
      "coordinates": [
        {"x": 0.5, "y": 0.3},
        {"x": 0.7, "y": 0.4}
      ],
      "response": "原始的API响应内容"
    }
    ```
    """
    payload_data = payload.model_dump(exclude_none=True)
    auth = _require_email_token(request, payload_data)
    if auth:
        return auth
    
    # 豆包API配置
    API_URL = "https://ark.cn-beijing.volces.com/api/v3/responses"
    API_KEY = "753db429-02c1-4f8a-a343-71e53d4892ac"
    MODEL = payload.model or "doubao-seed-1-8-251228"
    
    try:
        # 处理图片数据
        max_image_bytes = 10 * 1024 * 1024  # 10MB
        max_base64_len = ((max_image_bytes + 2) // 3) * 4
        
        image_url = None
        if payload.image_base64:
            # 处理 base64 编码
            import base64 as b64
            image_data = payload.image_base64
            if image_data.startswith("data:image/"):
                image_data = image_data.split(",", 1)[1] if "," in image_data else ""
            image_data = "".join(image_data.split())
            
            if len(image_data) > max_base64_len:
                return JSONResponse(
                    {"ok": False, "error": "image too large (max 10MB)"},
                    status_code=413
                )
            
            # 验证 base64 数据
            try:
                padding_len = (-len(image_data)) % 4
                if padding_len:
                    image_data = f"{image_data}{'=' * padding_len}"
                image_bytes = b64.b64decode(image_data, validate=True)
            except Exception as exc:
                return JSONResponse(
                    {"ok": False, "error": f"invalid base64 data: {str(exc)}"},
                    status_code=400
                )
            if len(image_bytes) > max_image_bytes:
                return JSONResponse(
                    {"ok": False, "error": "image too large (max 10MB)"},
                    status_code=413
                )
            
            # 上传图片到临时URL（这里简化处理，实际应该上传到可访问的URL）
            # 由于豆包API需要图片URL，这里假设用户直接提供image_url
            # 如果只有base64，需要先上传到图床或使用其他方式
            return JSONResponse(
                {"ok": False, "error": "image_url is required. Please provide a publicly accessible image URL."},
                status_code=400
            )
            
        elif payload.image_url:
            image_url = payload.image_url.strip()
            if not image_url:
                return JSONResponse(
                    {"ok": False, "error": "image_url is required"},
                    status_code=400
                )
        else:
            return JSONResponse(
                {"ok": False, "error": "Either image_base64 or image_url is required"},
                status_code=400
            )
        
        # 构建请求体
        request_body = {
            "model": MODEL,
            "input": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_image",
                            "image_url": image_url
                        },
                        {
                            "type": "input_text",
                            "text": payload.question
                        }
                    ]
                }
            ]
        }
        
        # 调用豆包API
        response = requests.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json=request_body,
            timeout=30
        )
        
        # 检查响应状态
        if response.status_code != 200:
            return JSONResponse(
                {
                    "ok": False,
                    "error": f"API request failed with status {response.status_code}",
                    "response": response.text
                },
                status_code=500
            )
        
        # 解析响应
        try:
            response_data = response.json()
        except Exception as exc:
            return JSONResponse(
                {
                    "ok": False,
                    "error": f"Failed to parse API response: {str(exc)}",
                    "response": response.text
                },
                status_code=500
            )
        
        # 提取坐标信息
        coordinates = []
        content_text = ""
        
        # 尝试从响应中提取坐标信息
        if "choices" in response_data and len(response_data["choices"]) > 0:
            message = response_data["choices"][0].get("message", {})
            content_text = message.get("content", "")
        elif "output" in response_data:
            content_text = response_data["output"].get("text", "")
        elif "message" in response_data:
            content_text = response_data["message"].get("content", "")
        
        # 尝试解析文本中的坐标信息（假设格式为百分比）
        import re
        # 匹配类似 "x=0.5, y=0.3" 或 "(50%, 30%)" 的格式
        pattern1 = r'x\s*=\s*([0-9.]+)\s*,\s*y\s*=\s*([0-9.]+)'
        pattern2 = r'\(\s*([0-9.]+)%\s*,\s*([0-9.]+)%\s*\)'
        
        matches = re.findall(pattern1, content_text)
        if not matches:
            matches = re.findall(pattern2, content_text)
        
        for match in matches:
            try:
                x = float(match[0])
                y = float(match[1])
                # 如果是百分比形式（0-100），转换为0-1的格式
                if x > 1:
                    x = x / 100
                if y > 1:
                    y = y / 100
                coordinates.append({"x": round(x, 4), "y": round(y, 4)})
            except (ValueError, IndexError):
                continue
        
        return JSONResponse({
            "ok": True,
            "model": MODEL,
            "question": payload.question,
            "image_url": image_url,
            "coordinates": coordinates,
            "raw_response": response_data
        })
        
    except requests.exceptions.Timeout:
        return JSONResponse(
            {"ok": False, "error": "API request timeout"},
            status_code=504
        )
    except requests.exceptions.RequestException as exc:
        return JSONResponse(
            {"ok": False, "error": f"API request failed: {str(exc)}"},
            status_code=500
        )
    except Exception as exc:
        return JSONResponse(
            {"ok": False, "error": f"doubao captcha solve failed: {str(exc)}"},
            status_code=500
        )


if __name__ == "__main__":
    config = _load_config()
    panel_cfg = config.get("panel", {})
    port = panel_cfg.get("port", 5050)
    try:
        port = int(port)
    except (TypeError, ValueError):
        port = 5050
    env_port = os.environ.get("PANEL_PORT") or os.environ.get("PORT")
    if env_port:
        try:
            port = int(env_port)
        except ValueError:
            pass
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
