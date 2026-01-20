import base64
import json
import hmac
import hashlib
import datetime
import os
import queue
import sys
import threading
import time
import uuid
from urllib.parse import urlencode, urlparse

import requests

class VMOSCloudClient:
    """VMOS Cloud API 客户端"""
    
    def __init__(self, access_key_id, secret_access_key, host="api.vmoscloud.com", timeout=30):
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.host = host
        self.base_url = f"https://{self.host}"
        self.timeout = timeout
        self.service = "armcloud-paas"
        self.algorithm = "HMAC-SHA256"
        self.content_type = "application/json;charset=UTF-8"
        
    def _get_utc_time(self):
        """获取UTC时间"""
        return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    
    def _sha256_hex(self, data):
        """计算SHA-256哈希值"""
        if isinstance(data, str):
            data = data.encode("utf-8")
        return hashlib.sha256(data).hexdigest()
    
    def _hmac_sha256(self, key, data):
        """计算HMAC-SHA256"""
        if isinstance(key, str):
            key = key.encode('utf-8')
        if isinstance(data, str):
            data = data.encode('utf-8')
        return hmac.new(key, data, hashlib.sha256).digest()
    
    def _build_body(self, body):
        if body is None:
            return ""
        if isinstance(body, str):
            return body
        return json.dumps(body, separators=(",", ":"), ensure_ascii=False)

    def _build_query_string(self, params):
        if not params:
            return ""
        if isinstance(params, str):
            return params
        return urlencode(params, doseq=True)

    def _generate_signature(self, payload_str):
        """生成签名"""
        x_date = self._get_utc_time()
        short_x_date = x_date[:8]
        credential_scope = f"{short_x_date}/{self.service}/request"

        x_content_sha256 = self._sha256_hex(payload_str)
        signed_headers = "content-type;host;x-content-sha256;x-date"
        canonical_string = (
            f"host:{self.host}\n"
            f"x-date:{x_date}\n"
            f"content-type:{self.content_type}\n"
            f"signedHeaders:{signed_headers}\n"
            f"x-content-sha256:{x_content_sha256}"
        )

        hash_canonical_string = self._sha256_hex(canonical_string)
        string_to_sign = (
            f"{self.algorithm}\n"
            f"{x_date}\n"
            f"{credential_scope}\n"
            f"{hash_canonical_string}"
        )

        k_date = self._hmac_sha256(self.secret_access_key, short_x_date)
        k_service = self._hmac_sha256(k_date, self.service)
        k_signing = self._hmac_sha256(k_service, "request")
        signature = self._hmac_sha256(k_signing, string_to_sign).hex()

        authorization = (
            f"HMAC-SHA256 Credential={self.access_key_id}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, "
            f"Signature={signature}"
        )

        return {
            "content-type": self.content_type,
            "x-date": x_date,
            "x-host": self.host,
            "authorization": authorization,
        }

    def _parse_response(self, response):
        try:
            return response.json()
        except ValueError:
            return {"code": response.status_code, "msg": response.text}

    def _request(self, method, path, params=None, body=None):
        method = method.upper()
        if method == "GET":
            params_str = self._build_query_string(params)
            payload_str = params_str
        else:
            params_str = ""
            payload_str = self._build_body(body)

        headers = self._generate_signature(payload_str)
        url = f"{self.base_url}{path}"
        if method == "GET":
            if params_str:
                url = f"{url}?{params_str}"
            response = requests.get(url, headers=headers, timeout=self.timeout)
        else:
            response = requests.post(url, headers=headers, data=payload_str, timeout=self.timeout)

        return self._parse_response(response)
    
    def get_cloud_phone_list(self, pad_code=None, equipment_ids=None):
        """
        查询云手机列表
        :param pad_code: 实例编号（可选）
        :param equipment_ids: 设备编号列表（可选）
        :return: 响应数据
        """
        data = {}
        if pad_code:
            data["padCode"] = pad_code
        if equipment_ids:
            data["equipmentIds"] = equipment_ids
        return self._request("POST", "/vcpcloud/api/padApi/userPadList", body=data)
    
    def get_cloud_phone_info(self, pad_code):
        """
        查询云手机信息
        :param pad_code: 实例编号
        :return: 响应数据
        """
        data = {
            "padCode": pad_code
        }
        return self._request("POST", "/vcpcloud/api/padApi/padInfo", body=data)

    def get_instance_properties(self, pad_code):
        """
        查询实例属性
        :param pad_code: 实例编号
        :return: 响应数据
        """
        data = {
            "padCode": pad_code
        }
        return self._request("POST", "/vcpcloud/api/padApi/padProperties", body=data)
    
    def restart_instance(self, pad_code, change_ip=False):
        """
        重启实例
        :param pad_code: 实例编号
        :param change_ip: 是否更换IP
        :return: 响应数据
        """
        data = {
            "padCodes": [pad_code],
            "changeIpFlag": change_ip
        }
        return self._request("POST", "/vcpcloud/api/padApi/restart", body=data)

    def set_instance_proxy(
        self,
        pad_codes,
        enable,
        ip=None,
        port=None,
        account=None,
        password=None,
        proxy_type="proxy",
        proxy_name=None,
        bypass_package_list=None,
        bypass_ip_list=None,
        bypass_domain_list=None,
    ):
        """
        Set instance proxy via VMOS API.
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]

        data = {
            "padCodes": pad_code_list,
            "enable": bool(enable),
        }
        if ip:
            data["ip"] = ip
        if port is not None:
            data["port"] = port
        if account:
            data["account"] = account
        if password:
            data["password"] = password
        if proxy_type:
            data["proxyType"] = proxy_type
        if proxy_name:
            data["proxyName"] = proxy_name
        if bypass_package_list:
            data["bypassPackageList"] = bypass_package_list
        if bypass_ip_list:
            data["bypassIpList"] = bypass_ip_list
        if bypass_domain_list:
            data["bypassDomainList"] = bypass_domain_list

        return self._request("POST", "/vcpcloud/api/padApi/setProxy", body=data)

    def check_smart_ip_proxy(
        self,
        host,
        port,
        account,
        password,
        proxy_type="Socks5",
        country=None,
        ip=None,
        loc=None,
        city=None,
        region=None,
        timezone=None,
    ):
        """
        Check proxy usability for smart IP flow.
        """
        data = {
            "host": host,
            "port": port,
            "account": "" if account is None else account,
            "password": "" if password is None else password,
            "type": proxy_type,
        }
        if country:
            data["country"] = country
        if ip:
            data["ip"] = ip
        if loc:
            data["loc"] = loc
        if city:
            data["city"] = city
        if region:
            data["region"] = region
        if timezone:
            data["timezone"] = timezone

        return self._request("POST", "/vcpcloud/api/padApi/checkIP", body=data)

    def set_smart_ip(
        self,
        pad_codes,
        host,
        port,
        account,
        password,
        proxy_type="Socks5",
        mode="proxy",
    ):
        """
        Set smart IP proxy for instances.
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]

        data = {
            "padCodes": pad_code_list,
            "host": host,
            "port": port,
            "account": "" if account is None else account,
            "password": "" if password is None else password,
            "type": proxy_type,
            "mode": mode,
        }
        return self._request("POST", "/vcpcloud/api/padApi/smartIp", body=data)

    def cancel_smart_ip(self, pad_codes):
        """
        Cancel smart IP settings for instances.
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]
        data = {"padCodes": pad_code_list}
        return self._request("POST", "/vcpcloud/api/padApi/notSmartIp", body=data)
    
    def get_adb_connection(self, pad_codes, enable=True):
        """
        获取ADB连接信息
        :param pad_codes: 实例编号或实例编号列表
        :param enable: 是否开启ADB
        :return: 响应数据
        """
        pad_codes_value = pad_codes
        if isinstance(pad_codes, (list, tuple)) and len(pad_codes) == 1:
            pad_codes_value = pad_codes[0]

        data = {
            "padCodes": pad_codes_value,
            "enable": enable
        }
        return self._request("POST", "/vcpcloud/api/padApi/adb", body=data)

    def set_adb_status(self, pad_codes, open_status):
        """
        开启/关闭ADB
        :param pad_codes: 实例编号或实例编号列表
        :param open_status: 1开启，0关闭
        :return: 响应数据
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]
        status = 1 if open_status is True else 0 if open_status is False else open_status
        data = {
            "padCodes": pad_code_list,
            "openStatus": status
        }
        return self._request("POST", "/vcpcloud/api/padApi/openOnlineAdb", body=data)
    
    def async_adb_command(self, pad_codes, command):
        """
        异步执行ADB命令
        :param pad_codes: 实例编号或实例编号列表
        :param command: ADB命令
        :return: 响应数据
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]

        data = {
            "padCodes": pad_code_list,
            "scriptContent": command
        }
        return self._request("POST", "/vcpcloud/api/padApi/asyncCmd", body=data)

    def sync_adb_command(self, pad_code, command, timeout_s=None):
        """
        同步执行ADB命令
        :param pad_code: 实例编号
        :param command: ADB命令
        :return: 响应数据
        """
        data = {
            "padCode": pad_code,
            "scriptContent": command
        }
        if timeout_s is not None:
            try:
                timeout_val = int(timeout_s)
            except (TypeError, ValueError):
                timeout_val = None
            if timeout_val:
                data["timeout"] = timeout_val
        return self._request("POST", "/vcpcloud/api/padApi/syncCmd", body=data)
    
    def get_screenshot(self, pad_code, rotation=0, broadcast=False):
        """
        生成预览图
        :param pad_code: 实例编号
        :return: 响应数据
        """
        try:
            rotation_val = int(rotation)
        except (TypeError, ValueError):
            rotation_val = 0
        data = {
            "padCodes": [pad_code],
            "rotation": rotation_val,
            "broadcast": bool(broadcast)
        }
        return self._request("POST", "/vcpcloud/api/padApi/generatePreview", body=data)

    def one_click_new_phone(
        self,
        pad_codes,
        country_code=None,
        real_phone_template_id=None,
        replacement_real_adi_flag=None,
        exclude_real_phone_template_ids=None,
        android_prop=None,
        certificate=None,
    ):
        """
        一键新机
        :param pad_codes: 实例编号或实例编号列表
        :param country_code: 国家编码
        :param real_phone_template_id: 真机模板ID
        :param replacement_real_adi_flag: Enable random real device template selection
        :param exclude_real_phone_template_ids: Template IDs to exclude from random selection
        :param android_prop: 安卓改机属性
        :param certificate: 手机根证书
        :return: 响应数据
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]

        data = {"padCodes": pad_code_list}
        if country_code:
            data["countryCode"] = country_code
        if real_phone_template_id:
            data["realPhoneTemplateId"] = real_phone_template_id
        if replacement_real_adi_flag is not None:
            data["replacementRealAdiFlag"] = _coerce_bool(replacement_real_adi_flag)
        exclude_ids = _coerce_int_list(
            exclude_real_phone_template_ids,
            "excludeRealPhoneTemplateIds",
        )
        if exclude_ids:
            data["excludeRealPhoneTemplateIds"] = exclude_ids
        if android_prop:
            data["androidProp"] = android_prop
        if certificate:
            data["certificate"] = certificate

        return self._request("POST", "/vcpcloud/api/padApi/replacePad", body=data)

    def simulate_touch(self, pad_codes, width, height, positions):
        """
        云机模拟触控
        :param pad_codes: 实例编号或实例编号列表
        :param width: 触控容器宽度
        :param height: 触控容器高度
        :param positions: 触控坐标集合
        :return: 响应数据
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]
        data = {
            "padCodes": pad_code_list,
            "width": width,
            "height": height,
            "positions": positions
        }
        return self._request("POST", "/vcpcloud/api/padApi/simulateTouch", body=data)

    def get_task_detail(self, task_ids):
        """
        查询实例操作任务详情
        :param task_ids: 任务ID或任务ID列表
        :return: 响应数据
        """
        if isinstance(task_ids, (list, tuple)):
            task_id_list = list(task_ids)
        else:
            task_id_list = [task_ids]
        data = {
            "taskIds": task_id_list
        }
        return self._request("POST", "/vcpcloud/api/padApi/padTaskDetail", body=data)

    def get_task_status(self, task_id):
        """
        Query smart IP task status by task ID.
        """
        data = {"taskId": task_id}
        return self._request("POST", "/vcpcloud/api/padApi/getTaskStatus", body=data)
    
    def start_app(self, pad_code, package_name):
        """
        启动应用
        :param pad_code: 实例编号
        :param package_name: 应用包名
        :return: 响应数据
        """
        data = {
            "padCodes": [pad_code],
            "pkgName": package_name
        }
        return self._request("POST", "/vcpcloud/api/padApi/startApp", body=data)

    def stop_app(self, pad_code, package_name):
        """
        停止应用
        :param pad_code: 实例编号
        :param package_name: 应用包名
        :return: 响应数据
        """
        data = {
            "padCodes": [pad_code],
            "pkgName": package_name
        }
        return self._request("POST", "/vcpcloud/api/padApi/stopApp", body=data)

    def restart_app(self, pad_code, package_name):
        """
        重启应用
        :param pad_code: 实例编号
        :param package_name: 应用包名
        :return: 响应数据
        """
        data = {
            "padCodes": [pad_code],
            "pkgName": package_name
        }
        return self._request("POST", "/vcpcloud/api/padApi/restartApp", body=data)

    def uninstall_app(self, pad_codes, package_names):
        """
        卸载应用
        :param pad_codes: 实例编号列表
        :param package_names: 应用包名列表
        :return: 响应数据
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]
        if isinstance(package_names, (list, tuple)):
            package_list = list(package_names)
        else:
            package_list = [package_names]

        data = {
            "padCodeList": pad_code_list,
            "apkPackageList": package_list
        }
        return self._request("POST", "/vcpcloud/api/padApi/uninstallApp", body=data)
    
    def install_app(self, pad_code, url, package_name=None):
        """
        安装应用
        :param pad_code: 实例编号
        :param url: 应用下载地址
        :param package_name: 应用包名
        :return: 响应数据
        """
        data = {
            "padCodes": [pad_code],
            "url": url,
            "autoInstall": 1
        }
        
        if package_name:
            data["packageName"] = package_name
        
        return self._request("POST", "/vcpcloud/api/padApi/uploadFileV3", body=data)

    def get_user_files(self):
        """
        Query cloud storage files for the current account.
        """
        return self._request("POST", "/vcpcloud/api/padApi/selectFiles", body={})

    def update_language(self, pad_codes, language, country=None):
        """
        Update system language for instances.
        """
        if isinstance(pad_codes, (list, tuple)):
            pad_code_list = list(pad_codes)
        else:
            pad_code_list = [pad_codes]
        data = {"padCodes": pad_code_list, "language": language}
        if country is not None and str(country).strip() != "":
            data["country"] = country
        return self._request("POST", "/vcpcloud/api/padApi/updateLanguage", body=data)


class OrchestratorConfig:
    def __init__(
        self,
        pad_code,
        country_code=None,
        real_phone_template_id=None,
        replacement_real_adi_flag=None,
        exclude_real_phone_template_ids=None,
        target_app_url=None,
        target_app_name=None,
        target_app_package=None,
        autoo_app_url=None,
        autoo_app_name=None,
        autoo_package=None,
        autoo_config_path="/sdcard/autoo_config.json",
        adb_write_retries=3,
        adb_write_retry_delay_s=2,
        adb_write_retry_max_delay_s=30,
        proxy_token=None,
        proxy_api_template=None,
        proxy_type="http",
        proxy_mode="proxy",
        proxy_name=None,
        proxy_host=None,
        proxy_port=None,
        proxy_account=None,
        proxy_password=None,
        language=None,
        language_country=None,
        proxy_method="set_proxy",
        smart_ip_country=None,
        smart_ip_ip=None,
        smart_ip_loc=None,
        smart_ip_city=None,
        smart_ip_region=None,
        smart_ip_timezone=None,
        smart_ip_wait_s=60,
        smart_ip_ignore_fail=False,
        skip_smart_ip_check=False,
        proxy_min_interval_s=60,
        proxy_timeout_s=15,
        proxy_reset_url=None,
        proxy_reset_wait_s=5,
        switch_proxy=False,
        callback_path="/api/trigger",
        callback_token=None,
        callback_event="done",
        poll_interval_s=5,
        ready_timeout_s=600,
        new_phone_timeout_s=600,
        install_timeout_s=600,
        loop_delay_s=10,
        max_cycles=0,
        list_cloud_files=False,
        cloud_files_limit=50,
        skip_autoo_wait=False,
        new_phone_wait_s=0,
    ):
        self.pad_code = pad_code
        self.country_code = country_code
        self.real_phone_template_id = real_phone_template_id
        self.replacement_real_adi_flag = replacement_real_adi_flag
        self.exclude_real_phone_template_ids = exclude_real_phone_template_ids
        self.target_app_url = target_app_url
        self.target_app_name = target_app_name
        self.target_app_package = target_app_package
        self.autoo_app_url = autoo_app_url
        self.autoo_app_name = autoo_app_name
        self.autoo_package = autoo_package
        self.autoo_config_path = autoo_config_path
        self.adb_write_retries = adb_write_retries
        self.adb_write_retry_delay_s = adb_write_retry_delay_s
        self.adb_write_retry_max_delay_s = adb_write_retry_max_delay_s
        self.proxy_token = proxy_token
        self.proxy_api_template = proxy_api_template
        self.proxy_type = proxy_type
        self.proxy_mode = proxy_mode
        self.proxy_name = proxy_name
        self.proxy_host = proxy_host
        self.proxy_port = proxy_port
        self.proxy_account = proxy_account
        self.proxy_password = proxy_password
        self.language = language
        self.language_country = language_country
        self.proxy_method = proxy_method
        self.smart_ip_country = smart_ip_country
        self.smart_ip_ip = smart_ip_ip
        self.smart_ip_loc = smart_ip_loc
        self.smart_ip_city = smart_ip_city
        self.smart_ip_region = smart_ip_region
        self.smart_ip_timezone = smart_ip_timezone
        self.smart_ip_wait_s = smart_ip_wait_s
        self.smart_ip_ignore_fail = smart_ip_ignore_fail
        self.skip_smart_ip_check = skip_smart_ip_check
        self.proxy_min_interval_s = proxy_min_interval_s
        self.proxy_timeout_s = proxy_timeout_s
        self.proxy_reset_url = proxy_reset_url
        self.switch_proxy = switch_proxy
        self.callback_path = callback_path
        self.callback_token = callback_token
        self.callback_event = callback_event
        self.poll_interval_s = poll_interval_s
        self.ready_timeout_s = ready_timeout_s
        self.new_phone_timeout_s = new_phone_timeout_s
        self.install_timeout_s = install_timeout_s
        self.loop_delay_s = loop_delay_s
        self.max_cycles = max_cycles
        self.list_cloud_files = list_cloud_files
        self.cloud_files_limit = cloud_files_limit
        self.skip_autoo_wait = skip_autoo_wait
        self.new_phone_wait_s = new_phone_wait_s


def _log(message):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {message}", flush=True)


def _safe_log_payload(payload):
    if isinstance(payload, str):
        return repr(payload)
    try:
        return json.dumps(payload, ensure_ascii=True)
    except (TypeError, ValueError):
        return repr(payload)


def _supports_color():
    if os.getenv("NO_COLOR"):
        return False
    try:
        return sys.stdout.isatty()
    except Exception:
        return False


def _colorize(text, color):
    if not _supports_color():
        return text
    colors = {
        "red": "\x1b[31m",
        "yellow": "\x1b[33m",
        "green": "\x1b[32m",
    }
    prefix = colors.get(color)
    if not prefix:
        return text
    return f"{prefix}{text}\x1b[0m"


def _describe_error_cn(message):
    if not message:
        return "未知错误"
    lowered = message.lower()
    if "task failed" in lowered:
        return "任务失败"
    if "timeout" in lowered:
        return "超时"
    if "not ready" in lowered:
        return "实例未就绪"
    if "missing required env var" in lowered:
        return "缺少必需环境变量"
    if "smart ip check failed" in lowered:
        return "智能IP检测失败"
    if "smart ip timeout" in lowered:
        return "智能IP任务超时"
    if "proxy parse failed" in lowered:
        return "代理解析失败"
    if "panel callback" in lowered:
        return "回调请求失败"
    return "执行失败"


def _log_error(exc, context=None):
    raw = str(exc).strip()
    desc = _describe_error_cn(raw)
    if context:
        prefix = f"{context} 失败"
    else:
        prefix = "失败"
    message = f"{prefix}: {desc}"
    if raw and desc not in raw:
        message = f"{message} (原始错误: {raw})"
    _log(_colorize(message, "red"))


def _ensure_response_ok(response, context):
    if not isinstance(response, dict):
        return
    code = response.get("code")
    if code is None:
        return
    if code not in (0, 200, "0", "200"):
        raise RuntimeError(f"{context} failed: {response}")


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


def _coerce_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(value)


def _coerce_int_list(value, name):
    if value is None:
        return None
    if isinstance(value, (list, tuple, set)):
        items = list(value)
    elif isinstance(value, str):
        raw = value.strip()
        if raw == "":
            return None
        items = []
        for chunk in raw.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            items.extend(part for part in chunk.split() if part)
    else:
        items = [value]

    result = []
    for item in items:
        if item is None:
            continue
        if isinstance(item, str):
            item = item.strip()
            if item == "":
                continue
        try:
            result.append(int(item))
        except (TypeError, ValueError):
            raise SystemExit(f"Invalid int in {name}: {item}")
    return result or None


def _env_int_list(name):
    value = _env(name)
    if value is None or str(value).strip() == "":
        return None
    return _coerce_int_list(value, name)


def _build_defaults_from_env():
    return {
        "country_code": _env("VMOS_COUNTRY_CODE"),
        "real_phone_template_id": _env("VMOS_REAL_PHONE_TEMPLATE_ID"),
        "replacement_real_adi_flag": _env_bool("VMOS_REPLACEMENT_REAL_ADI_FLAG", None),
        "exclude_real_phone_template_ids": _env_int_list(
            "VMOS_EXCLUDE_REAL_PHONE_TEMPLATE_IDS"
        ),
        "target_app_url": _env("VMOS_TARGET_APP_URL"),
        "target_app_name": _env("VMOS_TARGET_APP_NAME"),
        "target_app_package": _env("VMOS_TARGET_APP_PACKAGE"),
        "autoo_app_url": _env("VMOS_AUTOO_URL"),
        "autoo_app_name": _env("VMOS_AUTOO_APP_NAME"),
        "autoo_package": _env("VMOS_AUTOO_PACKAGE"),
        "autoo_config_path": _env("VMOS_AUTOO_CONFIG_PATH", "/sdcard/autoo_config.json"),
        "adb_write_retries": _env_int("VMOS_ADB_WRITE_RETRIES", 3),
        "adb_write_retry_delay_s": _env_int("VMOS_ADB_WRITE_RETRY_DELAY_S", 2),
        "adb_write_retry_max_delay_s": _env_int("VMOS_ADB_WRITE_RETRY_MAX_DELAY_S", 30),
        "proxy_token": _env("VMOS_PROXY_TOKEN"),
        "proxy_api_template": _env("VMOS_PROXY_API_TEMPLATE"),
        "proxy_type": _env("VMOS_PROXY_TYPE", "http"),
        "proxy_mode": _env("VMOS_PROXY_MODE", "proxy"),
        "proxy_name": _env("VMOS_PROXY_NAME"),
        "proxy_host": _env("VMOS_PROXY_HOST"),
        "proxy_port": _env_int_optional("VMOS_PROXY_PORT"),
        "proxy_account": _env("VMOS_PROXY_ACCOUNT"),
        "proxy_password": _env("VMOS_PROXY_PASSWORD"),
        "language": _env("VMOS_LANGUAGE"),
        "language_country": _env("VMOS_LANGUAGE_COUNTRY"),
        "proxy_method": _env("VMOS_PROXY_METHOD", "set_proxy"),
        "smart_ip_country": _env("VMOS_SMART_IP_COUNTRY"),
        "smart_ip_ip": _env("VMOS_SMART_IP_IP"),
        "smart_ip_loc": _env("VMOS_SMART_IP_LOC"),
        "smart_ip_city": _env("VMOS_SMART_IP_CITY"),
        "smart_ip_region": _env("VMOS_SMART_IP_REGION"),
        "smart_ip_timezone": _env("VMOS_SMART_IP_TIMEZONE"),
        "smart_ip_wait_s": _env_int("VMOS_SMART_IP_WAIT_S", 60),
        "smart_ip_ignore_fail": _env_bool("VMOS_SMART_IP_IGNORE_FAIL", False),
        "skip_smart_ip_check": _env_bool("VMOS_SKIP_SMART_IP_CHECK", False),
        "proxy_min_interval_s": _env_int("VMOS_PROXY_MIN_INTERVAL_S", 60),
        "proxy_timeout_s": _env_int("VMOS_PROXY_TIMEOUT_S", 15),
        "proxy_reset_url": _env("VMOS_PROXY_RESET_URL"),
        "proxy_reset_wait_s": _env_int("VMOS_PROXY_RESET_WAIT_S", 5),
        "switch_proxy": _env_bool("VMOS_SWITCH_PROXY", False),
        "callback_path": _env("VMOS_CALLBACK_PATH", "/api/trigger"),
        "callback_token": _env("VMOS_CALLBACK_TOKEN"),
        "callback_event": _env("VMOS_CALLBACK_EVENT", "done"),
        "poll_interval_s": _env_int("VMOS_POLL_INTERVAL_S", 5),
        "ready_timeout_s": _env_int("VMOS_READY_TIMEOUT_S", 600),
        "new_phone_timeout_s": _env_int("VMOS_NEW_PHONE_TIMEOUT_S", 600),
        "install_timeout_s": _env_int("VMOS_INSTALL_TIMEOUT_S", 600),
        "loop_delay_s": _env_int("VMOS_LOOP_DELAY_S", 10),
        "max_cycles": _env_int("VMOS_MAX_CYCLES", 0),
        "list_cloud_files": _env_bool("VMOS_LIST_CLOUD_FILES", False),
        "cloud_files_limit": _env_int("VMOS_CLOUD_FILES_LIMIT", 50),
        "skip_autoo_wait": _env_bool("VMOS_SKIP_AUTOO_WAIT", False),
        "new_phone_wait_s": _env_int("VMOS_NEW_PHONE_WAIT_S", 60),
    }


def _build_config_from_env():
    defaults = _build_defaults_from_env()
    defaults["pad_code"] = _env("VMOS_PAD_CODE", required=True)
    return OrchestratorConfig(**defaults)


def _first_value(mapping, *keys):
    for key in keys:
        if key in mapping:
            return mapping[key]
    return None


def _build_config_from_dict(data, defaults):
    if not isinstance(data, dict):
        raise SystemExit("Device config entry must be a dict")
    merged = dict(defaults)
    merged.update(data)
    pad_code = _first_value(data, "pad_code", "padCode", "padcode")
    if not pad_code:
        raise SystemExit("Device config missing pad_code")
    merged["pad_code"] = pad_code
    return OrchestratorConfig(**merged)


def _load_devices_from_file(path, defaults):
    with open(path, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict):
        raise SystemExit("Devices file must be a JSON object")
    merged_defaults = dict(defaults)
    file_defaults = raw.get("defaults")
    if isinstance(file_defaults, dict):
        merged_defaults.update(file_defaults)
    devices = raw.get("devices")
    if not isinstance(devices, list) or not devices:
        raise SystemExit("Devices file must include a non-empty devices list")
    return [_build_config_from_dict(item, merged_defaults) for item in devices]


def _panel_base_url():
    panel_url = _env("VMOS_PANEL_URL")
    if panel_url:
        return panel_url.rstrip("/")
    return None


def _fetch_panel_callback(pad_code, timeout_s):
    panel_url = _panel_base_url()
    if not panel_url:
        raise RuntimeError("VMOS_PANEL_URL is required to fetch callbacks from panel")
    try:
        timeout_val = float(timeout_s)
    except (TypeError, ValueError):
        timeout_val = 30.0
    timeout_val = max(1.0, min(3600.0, timeout_val))
    url = f"{panel_url}/api/trigger/next"
    params = {"pad_code": pad_code, "timeout_s": int(timeout_val)}
    try:
        response = requests.get(url, params=params, timeout=timeout_val + 5)
    except requests.RequestException as exc:
        raise RuntimeError(f"panel callback request failed: {exc}") from exc
    if response.status_code == 504:
        return None
    if response.status_code >= 400:
        raise RuntimeError(f"panel callback error: {response.text}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(f"panel callback invalid response: {response.text}") from exc
    if isinstance(payload, dict) and payload.get("ok"):
        return payload.get("payload")
    if isinstance(payload, dict) and payload.get("timeout"):
        return None
    raise RuntimeError(f"panel callback error: {payload}")


def _drain_queue(callback_queue):
    while True:
        try:
            callback_queue.get_nowait()
        except queue.Empty:
            break


def _extract_task_ids(response):
    if not isinstance(response, dict):
        return []

    for key in ("taskId", "taskID", "taskIds"):
        if key in response:
            value = response[key]
            return value if isinstance(value, list) else [value]

    data = response.get("data")
    if isinstance(data, (str, int)):
        return [data]
    if isinstance(data, dict):
        for key in ("taskId", "taskID", "taskIds", "id"):
            if key in data:
                value = data[key]
                return value if isinstance(value, list) else [value]
        task_list = data.get("taskList")
        if isinstance(task_list, list):
            ids = []
            for item in task_list:
                if isinstance(item, dict):
                    task_id = item.get("taskId") or item.get("id")
                    if task_id is not None:
                        ids.append(task_id)
            return ids
    elif isinstance(data, list):
        ids = []
        for item in data:
            if isinstance(item, dict):
                task_id = item.get("taskId") or item.get("id")
                if task_id is not None:
                    ids.append(task_id)
            elif item is not None:
                ids.append(item)
        return ids

    return []


def _extract_task_items(response):
    if not isinstance(response, dict):
        return []
    data = response.get("data")
    if isinstance(data, dict):
        if "taskList" in data and isinstance(data["taskList"], list):
            return data["taskList"]
        if "list" in data and isinstance(data["list"], list):
            return data["list"]
        return [data]
    if isinstance(data, list):
        return data
    return []


def _normalize_task_status(value):
    # Adjust these mappings to match the API response for task states.
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in (
            "success",
            "successful",
            "successfully",
            "done",
            "finished",
            "finish",
            "completed",
            "ok",
        ):
            return "done"
        if normalized in (
            "fail",
            "failed",
            "error",
            "timeout",
            "timedout",
            "canceled",
            "cancelled",
        ):
            return "fail"
        if normalized in ("executing", "running", "processing", "pending"):
            return "pending"
        return "pending"
    if isinstance(value, int):
        if value in (2,):
            return "done"
        if value in (-1, 3, 4):
            return "fail"
    return "pending"


def _task_item_success_hint(item):
    if not isinstance(item, dict):
        return False
    for key in ("errorMsg", "errMsg", "message", "msg", "taskResult", "result"):
        value = item.get(key)
        if isinstance(value, str):
            lowered = value.strip().lower()
            if "success" in lowered or lowered == "ok":
                return True
            if "成功" in value or "完成" in value:
                return True
    return False


def _wait_for_tasks(client, task_ids, timeout_s, interval_s):
    if not task_ids:
        return True

    pending = {str(task_id) for task_id in task_ids if task_id is not None}
    deadline = time.monotonic() + timeout_s

    while pending:
        response = client.get_task_detail(list(pending))
        items = _extract_task_items(response)
        for item in items:
            if not isinstance(item, dict):
                continue
            task_id = item.get("taskId") or item.get("id")
            status = _normalize_task_status(
                item.get("status") or item.get("taskStatus") or item.get("state")
            )
            if status == "fail" and _task_item_success_hint(item):
                _log(f"task status override: {task_id or 'unknown'} treated as done")
                status = "done"
            if status == "done":
                if task_id is None and len(pending) == 1:
                    pending.clear()
                else:
                    pending.discard(str(task_id))
            elif status == "fail":
                raise RuntimeError(f"Task failed: {task_id or 'unknown'} {item}")

        if not pending:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(interval_s)

    return True


def _wait_for_task_status(client, task_ids, timeout_s, interval_s):
    if not task_ids:
        return True

    pending = {str(task_id) for task_id in task_ids if task_id is not None}
    deadline = time.monotonic() + timeout_s

    while pending:
        for task_id in list(pending):
            response = client.get_task_status(task_id)
            code = response.get("code") if isinstance(response, dict) else None
            if code not in (0, 200, "0", "200"):
                raise RuntimeError(f"task status query failed: {response}")
            items = _extract_task_status_items(response)
            if not items:
                continue
            for item in items:
                status = _normalize_task_status(
                    item.get("taskStatus") or item.get("status") or item.get("state")
                )
                if status == "fail" and _task_item_success_hint(item):
                    _log(f"task status override: {task_id} treated as done")
                    status = "done"
                if status == "done":
                    pending.discard(task_id)
                    break
                if status == "fail":
                    _log(
                        "task status failed: "
                        f"task_id={task_id} "
                        f"item={_safe_log_payload(item)} "
                        f"response={_safe_log_payload(response)}"
                    )
                    raise RuntimeError(f"Task failed: {task_id} {item}")

        if not pending:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(interval_s)

    return True


def _is_instance_ready(info):
    if not isinstance(info, dict):
        return False
    data = info.get("data")
    if not isinstance(data, dict):
        return False
    found_status = False
    for key in ("runStatus", "status", "state"):
        if key not in data:
            continue
        found_status = True
        value = data.get(key)
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in ("running", "online", "ready"):
                return True
            return False
        if isinstance(value, int):
            if value in (1, 2):
                return True
            return False
    if found_status:
        return False
    return True


def _extract_instance_status(info):
    if not isinstance(info, dict):
        return None, None
    data = info.get("data")
    if not isinstance(data, dict):
        return None, None
    for key in ("runStatus", "status", "state"):
        if key in data:
            return key, data.get(key)
    return None, None


def _wait_for_instance_ready(client, pad_code, timeout_s, interval_s):
    deadline = time.monotonic() + timeout_s
    last_status = None
    while True:
        info = client.get_cloud_phone_info(pad_code)
        # 添加调试日志，查看完整的API响应
        if last_status is None:
            _log(f"get_cloud_phone_info response: {_safe_log_payload(info)}")
        status_key, status_value = _extract_instance_status(info)
        if status_key:
            current = (status_key, status_value)
            if current != last_status:
                _log(f"instance status: {status_key}={status_value}")
                last_status = current
        if _is_instance_ready(info):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(interval_s)


def _wait_for_callback(config, expected_event):
    request_timeout_s = 60
    while True:
        payload = _fetch_panel_callback(config.pad_code, request_timeout_s)
        if payload is None:
            continue

        if not expected_event:
            return True, payload
        event = str(payload.get("event") or payload.get("status") or "").strip().lower()
        expected = expected_event.strip().lower()
        if event == expected:
            return True, payload
        if expected == "done" and event in ("success", "completed", "finish", "finished"):
            return True, payload


def _build_callback_url(config):
    panel_url = _panel_base_url()
    if not panel_url:
        raise RuntimeError("VMOS_PANEL_URL is required to build callback url")
    path = config.callback_path or "/api/trigger"
    if not path.startswith("/"):
        path = f"/{path}"
    return f"{panel_url}{path}"


def _extract_cloud_files(response):
    if not isinstance(response, dict):
        return []
    data = response.get("data")
    if isinstance(data, list):
        return data
    return []


def _extract_task_status_items(response):
    if not isinstance(response, dict):
        return []
    data = response.get("data")
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        return [data]
    return []


def _get_cloud_files(client):
    response = client.get_user_files()
    code = response.get("code")
    if code not in (0, 200, "0", "200"):
        raise RuntimeError(f"cloud file list failed: {response}")
    return _extract_cloud_files(response)


def _normalize_text(value):
    if value is None:
        return ""
    return str(value).strip().lower()


def _extract_file_fields(item):
    if not isinstance(item, dict):
        return {}
    return {
        "name": item.get("appName") or item.get("fileName") or item.get("name"),
        "package_name": item.get("packageName") or item.get("pkgName") or item.get("package"),
        "file_id": item.get("fileId") or item.get("id"),
        "download_url": item.get("downloadUrl") or item.get("url"),
    }


def _log_cloud_files(files, limit, title="cloud files"):
    if not files:
        _log(f"{title}: empty")
        return
    lines = []
    for item in files:
        fields = _extract_file_fields(item)
        name = fields.get("name") or "<unknown>"
        pkg = fields.get("package_name") or "-"
        file_id = fields.get("file_id") or "-"
        lines.append(f"{name} (pkg={pkg}, id={file_id})")
    if limit and len(lines) > limit:
        remaining = len(lines) - limit
        lines = lines[:limit] + [f"... and {remaining} more"]
    _log(f"{title}: {len(files)} items")
    for line in lines:
        _log(f"  - {line}")


def _resolve_cloud_app(files, app_name=None, package_name=None, file_id=None):
    if not files:
        raise RuntimeError("cloud file list is empty")

    normalized_name = _normalize_text(app_name)
    normalized_pkg = _normalize_text(package_name)
    normalized_id = _normalize_text(file_id)

    exact_name_matches = []
    partial_name_matches = []

    for item in files:
        fields = _extract_file_fields(item)
        if not fields or not fields.get("download_url"):
            continue
        if normalized_id:
            if _normalize_text(fields.get("file_id")) == normalized_id:
                return fields
        if normalized_pkg:
            if _normalize_text(fields.get("package_name")) == normalized_pkg:
                return fields
        if normalized_name:
            name_value = _normalize_text(fields.get("name"))
            if name_value == normalized_name:
                exact_name_matches.append(fields)
            elif normalized_name in name_value:
                partial_name_matches.append(fields)

    if exact_name_matches:
        return exact_name_matches[0]
    if partial_name_matches:
        return partial_name_matches[0]

    raise RuntimeError(
        f"cloud file not found (name={app_name}, package={package_name}, file_id={file_id})"
    )


def _build_proxy_url(config):
    if not config.proxy_api_template or not config.proxy_token:
        return None
    return config.proxy_api_template.format(token=config.proxy_token)


def _parse_proxy_string(value):
    if not value:
        return None
    value = value.strip()
    # Handle simple host:port[:user[:pass]] formats.
    if "://" not in value and not value.startswith("[") and value.count(":") >= 1:
        parts = value.split(":")
        while parts and parts[-1] == "":
            parts.pop()
        if len(parts) >= 2 and parts[0]:
            host = parts[0]
            try:
                port = int(parts[1])
            except ValueError:
                port = None
            if port:
                username = parts[2] if len(parts) > 2 and parts[2] else None
                password = parts[3] if len(parts) > 3 and parts[3] else None
                return {
                    "scheme": None,
                    "host": host,
                    "port": port,
                    "username": username,
                    "password": password,
                }

    parsed_value = value if "://" in value else f"//{value}"
    parsed = urlparse(parsed_value)
    try:
        port = parsed.port
    except ValueError:
        return None
    if not parsed.hostname or not port:
        return None
    scheme = parsed.scheme.lower() if parsed.scheme else None
    username = parsed.username or None
    password = parsed.password or None
    return {
        "scheme": scheme,
        "host": parsed.hostname,
        "port": int(port),
        "username": username,
        "password": password,
    }


def _select_proxy(payload, prefer_type):
    if isinstance(payload, str):
        return _parse_proxy_string(payload)

    if not isinstance(payload, dict):
        return None

    lower_type = (prefer_type or "").strip().lower()
    candidates = []

    def auth_from_dict(data):
        if not isinstance(data, dict):
            return None, None
        account = data.get("account") or data.get("username") or data.get("user")
        password = data.get("password") or data.get("pwd") or data.get("pass")
        return account, password

    def add_candidate(value, default_auth=None, scheme_hint=None):
        parsed = _parse_proxy_string(value) if isinstance(value, str) else None
        if not parsed:
            return
        if scheme_hint and not parsed.get("scheme"):
            parsed["scheme"] = scheme_hint
        if default_auth:
            if not parsed.get("username"):
                parsed["username"] = default_auth[0]
            if not parsed.get("password"):
                parsed["password"] = default_auth[1]
        candidates.append(parsed)

    def add_from_dict(data):
        if not isinstance(data, dict):
            return
        lowered = {str(k).lower(): v for k, v in data.items()}
        default_auth = auth_from_dict(data)
        for key, hint in (
            ("proxyhttp", "http"),
            ("proxyhttps", "https"),
            ("proxysocks5", "socks5"),
            ("http", "http"),
            ("https", "https"),
            ("socks5", "socks5"),
            ("socks", "socks"),
            ("proxy", None),
        ):
            if key in lowered:
                add_candidate(lowered[key], default_auth, hint)
        if "ip" in lowered and "port" in lowered:
            add_candidate(f"{lowered['ip']}:{lowered['port']}", default_auth)

    add_from_dict(payload)
    if "data" in payload:
        add_from_dict(payload.get("data"))
    if "proxy" in payload and isinstance(payload["proxy"], dict):
        add_from_dict(payload["proxy"])

    if lower_type:
        for candidate in candidates:
            scheme = (candidate.get("scheme") or "").lower()
            if lower_type.startswith("socks") and scheme.startswith("socks"):
                return candidate
            if lower_type in ("http", "https"):
                if not scheme or scheme.startswith("http"):
                    return candidate

    return candidates[0] if candidates else None


def _format_proxy_for_log(proxy):
    if not isinstance(proxy, dict):
        return "<none>"
    scheme = proxy.get("scheme") or "unknown"
    host = proxy.get("host") or "?"
    port = proxy.get("port") or "?"
    auth = "auth" if proxy.get("username") or proxy.get("password") else "no-auth"
    return f"{scheme}://{host}:{port} ({auth})"


def _fetch_proxy(proxy_url, timeout_s, prefer_type):
    response = requests.get(proxy_url, timeout=timeout_s)
    response.raise_for_status()
    try:
        payload = response.json()
    except ValueError:
        payload = response.text
    proxy = _select_proxy(payload, prefer_type)
    if not proxy:
        raise RuntimeError(f"proxy parse failed: {payload}")
    _log(f"proxy selected from api: {_format_proxy_for_log(proxy)}")
    return proxy


def _smart_ip_type_from_proxy(proxy, fallback_type):
    scheme = (proxy.get("scheme") or "").lower()
    if scheme.startswith("socks"):
        return "Socks5"
    if scheme == "https":
        return "https"
    if scheme == "http":
        return "http"
    fallback = (fallback_type or "").strip().lower()
    if fallback.startswith("socks"):
        return "Socks5"
    if fallback == "https":
        return "https"
    return "http"


def _extract_proxy_check_data(response):
    if not isinstance(response, dict):
        return None
    data = response.get("data")
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                return item
        return None
    if isinstance(data, dict):
        return data
    return None


def _is_proxy_working(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "y", "ok", "success")
    return False


def _ensure_proxy_interval(config):
    min_interval = getattr(config, "proxy_min_interval_s", 0) or 0
    if min_interval <= 0:
        return
    last_fetch = getattr(config, "_proxy_last_fetch_at", None)
    if not last_fetch:
        return
    elapsed = time.monotonic() - last_fetch
    if elapsed < min_interval:
        wait_s = int(min_interval - elapsed)
        if wait_s > 0:
            _log(f"proxy fetch cooldown: wait {wait_s}s")
            time.sleep(wait_s)


def _ensure_proxy_reset_interval(config):
    min_interval = getattr(config, "proxy_min_interval_s", 0) or 0
    if min_interval <= 0:
        return
    last_reset = getattr(config, "_proxy_last_reset_at", None)
    if not last_reset:
        return
    elapsed = time.monotonic() - last_reset
    if elapsed < min_interval:
        wait_s = int(min_interval - elapsed)
        if wait_s > 0:
            _log(f"proxy reset cooldown: wait {wait_s}s")
            time.sleep(wait_s)


def _reset_proxy_ip(config):
    reset_url = getattr(config, "proxy_reset_url", None)
    if not reset_url:
        return False
    _ensure_proxy_reset_interval(config)
    
    # Replace placeholders in URL
    url = reset_url
    url = url.replace("{VMOS_PROXY_ACCOUNT}", config.proxy_account or "")
    url = url.replace("{VMOS_PROXY_PASSWORD}", config.proxy_password or "")
    url = url.replace("{VMOS_PROXY_TOKEN}", config.proxy_token or "")
    
    # Replace common placeholder values with actual values
    if config.proxy_password and config.proxy_password not in url:
        url = url.replace("W0oGqAOWG8YHkH1", config.proxy_password)
    if config.proxy_token and config.proxy_token not in url:
        url = url.replace("HAodMUIUMpvknpZMsyGXtU", config.proxy_token)
    
    _log(f"proxy reset: request URL = {url}")
    response = requests.get(url, timeout=config.proxy_timeout_s)
    response.raise_for_status()
    try:
        payload = response.json()
    except ValueError:
        payload = response.text.strip()
    _log(f"proxy reset response: {_safe_log_payload(payload)}")
    config._proxy_last_reset_at = time.monotonic()
    
    # Wait for proxy server to switch to new IP
    wait_s = int(getattr(config, "proxy_reset_wait_s", 5) or 0)
    if wait_s > 0:
        _log(f"proxy reset: wait {wait_s}s for IP switch")
        time.sleep(wait_s)
    
    return True


def _apply_proxy_settings(client, config, proxy):
    scheme = (proxy.get("scheme") or "").lower()
    proxy_name = config.proxy_name
    if not proxy_name:
        if scheme:
            proxy_name = scheme
        else:
            proxy_name = (config.proxy_type or "").strip().lower() or "http"
    account = proxy.get("username") or config.proxy_account
    password = proxy.get("password") or config.proxy_password

    response = client.set_instance_proxy(
        pad_codes=[config.pad_code],
        enable=True,
        ip=proxy.get("host"),
        port=proxy.get("port"),
        account=account,
        password=password,
        proxy_type="proxy",
        proxy_name=proxy_name,
    )
    _log(f"set proxy response: {response}")
    _ensure_response_ok(response, "set proxy")
    task_ids = _extract_task_ids(response)
    if task_ids:
        _log(f"set proxy task ids: {task_ids}")
    if not _wait_for_tasks(
        client,
        task_ids,
        config.ready_timeout_s,
        config.poll_interval_s,
    ):
        if task_ids:
            detail = client.get_task_detail(task_ids)
            _log(f"set proxy task detail: {detail}")
        raise TimeoutError("set proxy timeout")
    if task_ids:
        detail = client.get_task_detail(task_ids)
        _log(f"set proxy task detail: {detail}")
    if not _wait_for_instance_ready(
        client,
        config.pad_code,
        config.ready_timeout_s,
        config.poll_interval_s,
    ):
        raise TimeoutError("instance not ready after set proxy")
    _log(
        f"proxy applied via api: {proxy_name}://{proxy.get('host')}:{proxy.get('port')}"
    )
    _apply_language_settings(client, config)


def _apply_smart_ip_settings(client, config, proxy):
    account = proxy.get("username") or config.proxy_account or ""
    password = proxy.get("password") or config.proxy_password or ""
    proxy_type = _smart_ip_type_from_proxy(proxy, config.proxy_type)
    
    # 输出详细的代理信息
    _log(f"smart ip settings: host={proxy.get('host')}, port={proxy.get('port')}, "
          f"account={account}, password={password if password else '(empty)'}, "
          f"proxy_type={proxy_type}, mode={config.proxy_mode or 'proxy'}")

    try:
        if config.skip_smart_ip_check:
            _log("smart ip check skipped")
        else:
            check_response = client.check_smart_ip_proxy(
                host=proxy.get("host"),
                port=proxy.get("port"),
                account=account,
                password=password,
                proxy_type=proxy_type,
                country=config.smart_ip_country,
                ip=config.smart_ip_ip,
                loc=config.smart_ip_loc,
                city=config.smart_ip_city,
                region=config.smart_ip_region,
                timezone=config.smart_ip_timezone,
            )
            _log(f"smart ip check response: {check_response}")
            check_code = check_response.get("code") if isinstance(check_response, dict) else None
            if check_code not in (0, 200, "0", "200"):
                raise RuntimeError(f"smart ip check failed: {check_response}")
            check_data = _extract_proxy_check_data(check_response)
            if not check_data or not _is_proxy_working(check_data.get("proxyWorking")):
                raise RuntimeError(f"smart ip check not working: {check_response}")

        _log(f"smart ip set request: pad_code={config.pad_code}, "
              f"host={proxy.get('host')}, port={proxy.get('port')}, "
              f"account={account}, proxy_type={proxy_type}, "
              f"mode={config.proxy_mode or 'proxy'}")
        
        response = client.set_smart_ip(
            pad_codes=[config.pad_code],
            host=proxy.get("host"),
            port=proxy.get("port"),
            account=account,
            password=password,
            proxy_type=proxy_type,
            mode=config.proxy_mode or "proxy",
        )
        _log(f"smart ip response: {response}")
        _ensure_response_ok(response, "smart ip")
        task_ids = _extract_task_ids(response)
        if task_ids:
            _log(f"smart ip task ids: {task_ids}")
        wait_s = int(getattr(config, "smart_ip_wait_s", 0) or 0)
        if wait_s > 0:
            _log(f"smart ip wait: {wait_s}s before task status polling")
            time.sleep(wait_s)
        if not _wait_for_task_status(
            client,
            task_ids,
            config.ready_timeout_s,
            config.poll_interval_s,
        ):
            if task_ids:
                for task_id in task_ids:
                    detail = client.get_task_status(task_id)
                    _log(f"smart ip task detail: {detail}")
            raise TimeoutError("smart ip timeout")
        if task_ids:
            for task_id in task_ids:
                detail = client.get_task_status(task_id)
                _log(f"smart ip task detail: {detail}")
        if not _wait_for_instance_ready(
            client,
            config.pad_code,
            config.ready_timeout_s,
            config.poll_interval_s,
        ):
            raise TimeoutError("instance not ready after smart ip switch")
        _log(f"smart ip applied: {proxy_type} {proxy.get('host')}:{proxy.get('port')}")
        _apply_language_settings(client, config)
    except Exception as exc:
        if getattr(config, "smart_ip_ignore_fail", False):
            _log(_colorize(f"智能IP失败，已忽略: {exc}", "yellow"))
            return
        raise


def _apply_language_settings(client, config):
    language = getattr(config, "language", None)
    if not language:
        return
    country = getattr(config, "language_country", None)
    response = client.update_language(
        pad_codes=[config.pad_code],
        language=language,
        country=country,
    )
    _log(f"update language response: {response}")
    _ensure_response_ok(response, "update language")
    task_ids = _extract_task_ids(response)
    if task_ids:
        if not _wait_for_tasks(
            client,
            task_ids,
            config.ready_timeout_s,
            config.poll_interval_s,
        ):
            raise TimeoutError("update language timeout")
        detail = client.get_task_detail(task_ids)
        _log(f"update language task detail: {detail}")
    if not _wait_for_instance_ready(
        client,
        config.pad_code,
        config.ready_timeout_s,
        config.poll_interval_s,
    ):
        raise TimeoutError("instance not ready after update language")
    suffix = f"_{country}" if country else ""
    _log(f"language applied: {language}{suffix}")


def _switch_proxy(client, config):
    _reset_proxy_ip(config)
    proxy = None
    if config.proxy_host and config.proxy_port:
        scheme = (config.proxy_type or "").strip().lower() or None
        proxy = {
            "scheme": scheme,
            "host": config.proxy_host,
            "port": config.proxy_port,
            "username": config.proxy_account,
            "password": config.proxy_password,
        }
        _log(f"state switch_proxy: use static proxy {_format_proxy_for_log(proxy)}")
    else:
        proxy_url = _build_proxy_url(config)
        if proxy_url:
            _ensure_proxy_interval(config)
            _log("state switch_proxy: fetch proxy via api")
            config._proxy_last_fetch_at = time.monotonic()
            proxy = _fetch_proxy(
                proxy_url,
                config.proxy_timeout_s,
                config.proxy_type,
            )

    if proxy:
        method = (config.proxy_method or "").strip().lower()
        if method in ("smart_ip", "smartip", "smart-ip"):
            _apply_smart_ip_settings(client, config, proxy)
        else:
            _apply_proxy_settings(client, config, proxy)
        return

    _log("state switch_proxy: restart instance with change_ip=True")
    response = client.restart_instance(config.pad_code, change_ip=True)
    _ensure_response_ok(response, "switch proxy restart")
    task_ids = _extract_task_ids(response)
    if not _wait_for_tasks(
        client,
        task_ids,
        config.ready_timeout_s,
        config.poll_interval_s,
    ):
        raise TimeoutError("switch proxy task timeout")
    if not _wait_for_instance_ready(
        client,
        config.pad_code,
        config.ready_timeout_s,
        config.poll_interval_s,
    ):
        raise TimeoutError("instance not ready after proxy switch")


def _push_autoo_config(client, config, callback_url):
    payload = {
        "padCode": config.pad_code,
        "callbackUrl": callback_url,
        "token": config.callback_token or "",
    }
    raw = json.dumps(payload, ensure_ascii=False)
    b64 = base64.b64encode(raw.encode("utf-8")).decode("ascii")
    cmd = (
        f"echo {b64} | base64 -d > {config.autoo_config_path} "
        f"|| echo {b64} | base64 --decode > {config.autoo_config_path}"
    )
    attempts = max(1, int(getattr(config, "adb_write_retries", 3) or 1))
    delay_s = max(0, int(getattr(config, "adb_write_retry_delay_s", 2) or 0))
    max_delay_s = max(0, int(getattr(config, "adb_write_retry_max_delay_s", 30) or 0))
    last_error = None
    for attempt in range(1, attempts + 1):
        response = client.sync_adb_command(config.pad_code, cmd)
        ok = True
        if isinstance(response, dict) and "code" in response:
            code = response.get("code")
            if code not in (0, 200, "0", "200"):
                ok = False
                last_error = response
        if ok:
            _log(f"adb config written to {config.autoo_config_path}")
            return
        if attempt < attempts:
            sleep_s = min(max_delay_s, delay_s) if max_delay_s else delay_s
            _log(f"adb write failed, retry in {sleep_s}s ({attempt}/{attempts})")
            if sleep_s:
                time.sleep(sleep_s)
            if delay_s:
                delay_s = max(delay_s * 2, delay_s + 1)
    raise RuntimeError(f"adb write config failed after {attempts} attempts: {last_error}")


def _run_cycle(client, config, callback_queue):
    _drain_queue(callback_queue)
    state = "one_click_new_phone"
    callback_url = _build_callback_url(config)
    target_url = config.target_app_url
    target_pkg = config.target_app_package
    autoo_url = config.autoo_app_url
    autoo_pkg = config.autoo_package
    cloud_files = None
    cloud_files_logged = False

    def ensure_cloud_files():
        nonlocal cloud_files
        if cloud_files is None:
            cloud_files = _get_cloud_files(client)
        return cloud_files

    def maybe_log_cloud_files(reason):
        nonlocal cloud_files_logged
        if cloud_files_logged:
            return
        try:
            files = ensure_cloud_files()
        except Exception as exc:
            _log(f"{reason}: failed to load cloud files: {exc}")
            cloud_files_logged = True
            return
        _log_cloud_files(files, config.cloud_files_limit, reason)
        cloud_files_logged = True

    if config.list_cloud_files:
        maybe_log_cloud_files("cloud files")

    if not target_url and config.target_app_name:
        try:
            resolved = _resolve_cloud_app(
                ensure_cloud_files(),
                app_name=config.target_app_name,
                package_name=config.target_app_package,
            )
        except RuntimeError:
            maybe_log_cloud_files("cloud files (resolve target app)")
            raise
        target_url = resolved.get("download_url")
        if not target_pkg and resolved.get("package_name"):
            target_pkg = resolved.get("package_name")
        _log(f"target app resolved from cloud: {resolved.get('name')}")

    if not autoo_url and config.autoo_app_name:
        try:
            resolved = _resolve_cloud_app(
                ensure_cloud_files(),
                app_name=config.autoo_app_name,
                package_name=config.autoo_package,
            )
        except RuntimeError:
            maybe_log_cloud_files("cloud files (resolve autoo app)")
            raise
        autoo_url = resolved.get("download_url")
        if not autoo_pkg and resolved.get("package_name"):
            autoo_pkg = resolved.get("package_name")
        _log(f"autoo app resolved from cloud: {resolved.get('name')}")

    while True:
        if state == "one_click_new_phone":
            _log("state one_click_new_phone")
            _log(f"one_click_new_phone params: country_code={config.country_code}, "
                  f"real_phone_template_id={config.real_phone_template_id}, "
                  f"replacement_real_adi_flag={config.replacement_real_adi_flag}, "
                  f"exclude_real_phone_template_ids={config.exclude_real_phone_template_ids}")
            response = client.one_click_new_phone(
                config.pad_code,
                country_code=config.country_code,
                real_phone_template_id=config.real_phone_template_id,
                replacement_real_adi_flag=config.replacement_real_adi_flag,
                exclude_real_phone_template_ids=config.exclude_real_phone_template_ids,
            )
            _log(f"one_click_new_phone response: {response}")
            _ensure_response_ok(response, "one_click_new_phone")
            task_ids = _extract_task_ids(response)
            _log(f"one_click_new_phone task_ids: {task_ids}")
            if task_ids:
                # 查询任务详情，查看是否有错误信息
                detail = client.get_task_detail(task_ids)
                _log(f"one_click_new_phone task detail: {detail}")
            if not _wait_for_tasks(
                client,
                task_ids,
                config.new_phone_timeout_s,
                config.poll_interval_s,
            ):
                raise TimeoutError("one_click_new_phone timeout")
            
            # 硬性等待指定时间（一键新机后实例重启需要时间）
            wait_s = int(config.new_phone_wait_s or 0)
            if wait_s > 0:
                _log(f"one_click_new_phone: wait {wait_s}s for instance restart")
                time.sleep(wait_s)
            
            state = "wait_ready"
        elif state == "wait_ready":
            _log("state wait_ready")
            if not _wait_for_instance_ready(
                client,
                config.pad_code,
                config.ready_timeout_s,
                config.poll_interval_s,
            ):
                raise TimeoutError("instance not ready")
            if config.switch_proxy:
                state = "switch_proxy"
            else:
                state = "install_target_app"
        elif state == "switch_proxy":
            _switch_proxy(client, config)
            state = "install_target_app"
        elif state == "install_target_app":
            if target_url:
                _log("state install_target_app")
                response = client.install_app(
                    config.pad_code,
                    target_url,
                    package_name=target_pkg,
                )
                _ensure_response_ok(response, "install target app")
                task_ids = _extract_task_ids(response)
                if not _wait_for_tasks(
                    client,
                    task_ids,
                    config.install_timeout_s,
                    config.poll_interval_s,
                ):
                    raise TimeoutError("target app install timeout")
            state = "install_autoo"
        elif state == "install_autoo":
            if autoo_url:
                _log("state install_autoo")
                response = client.install_app(
                    config.pad_code,
                    autoo_url,
                    package_name=autoo_pkg,
                )
                _ensure_response_ok(response, "install autoo app")
                task_ids = _extract_task_ids(response)
                if not _wait_for_tasks(
                    client,
                    task_ids,
                    config.install_timeout_s,
                    config.poll_interval_s,
                ):
                    raise TimeoutError("autoo app install timeout")
            state = "start_target_app"
        elif state == "start_target_app":
            if target_pkg:
                _log("state start_target_app")
                client.start_app(config.pad_code, target_pkg)
            state = "start_autoo"
        elif state == "start_autoo":
            if autoo_pkg:
                _log("state start_autoo")
                _push_autoo_config(client, config, callback_url)
                client.start_app(config.pad_code, autoo_pkg)
            state = "wait_autoo_done"
        elif state == "wait_autoo_done":
            _log("state wait_autoo_done")
            if config.skip_autoo_wait:
                _log("autoo callback wait skipped")
                return True
            ok, payload = _wait_for_callback(
                config,
                config.callback_event,
            )
            _log(f"callback received: {payload}")
            return True
        else:
            raise RuntimeError(f"unknown state: {state}")


def _run_loop(client, config, callback_queue):
    cycle = 0
    while True:
        cycle += 1
        cycle_id = uuid.uuid4().hex[:8]
        _log(f"cycle {cycle} start ({cycle_id})")
        try:
            _run_cycle(client, config, callback_queue)
            _log(f"cycle {cycle} done ({cycle_id})")
        except Exception as exc:
            _log_error(exc, context=f"循环 {cycle} ({cycle_id})")

        if config.max_cycles and cycle >= config.max_cycles:
            _log("max_cycles reached, exiting")
            break
        time.sleep(config.loop_delay_s)


def _run_device_worker(access_key, secret_key, host, timeout, config, callback_queue):
    client = VMOSCloudClient(
        access_key_id=access_key,
        secret_access_key=secret_key,
        host=host,
        timeout=timeout,
    )
    _run_loop(client, config, callback_queue)


def main():
    access_key = _env("VMOS_ACCESS_KEY_ID", required=True)
    secret_key = _env("VMOS_SECRET_ACCESS_KEY", required=True)
    host = _env("VMOS_HOST", "api.vmoscloud.com")
    timeout = _env_int("VMOS_TIMEOUT_S", 30)
    devices_file = _env("VMOS_DEVICES_FILE")
    defaults = _build_defaults_from_env()
    if devices_file:
        configs = _load_devices_from_file(devices_file, defaults)
    else:
        configs = [_build_config_from_env()]

    callback_config = configs[0]
    callback_queues = {cfg.pad_code: queue.Queue() for cfg in configs}

    try:
        callback_url = _build_callback_url(callback_config)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
    _log(f"callback url: {callback_url}")

    threads = []
    for cfg in configs:
        thread = threading.Thread(
            target=_run_device_worker,
            args=(access_key, secret_key, host, timeout, cfg, callback_queues[cfg.pad_code]),
            name=f"worker-{cfg.pad_code}",
            daemon=True,
        )
        thread.start()
        threads.append(thread)

    for thread in threads:
        thread.join()


if __name__ == "__main__":
    main()
