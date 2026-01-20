#!/usr/bin/env python3
"""
循环测试智能IP功能
每次循环都会重置代理IP并应用智能IP
"""
import os
import sys
import time
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from vmos_cloud_client import (
    VMOSCloudClient,
    _env,
    _env_int,
    _log,
    _ensure_response_ok,
    _extract_task_ids,
    _wait_for_tasks,
    _wait_for_instance_ready,
    _wait_for_task_status,
    _extract_task_items,
    _normalize_task_status,
    _task_item_success_hint,
    _extract_proxy_check_data,
    _is_proxy_working,
    _apply_language_settings,
)

# 日志文件
LOG_FILE = "data/smart_ip_loop_test.log"


def log_with_time(message):
    """带时间戳的日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    full_message = f"[{timestamp}] {message}"
    try:
        print(full_message, flush=True)
    except UnicodeEncodeError:
        # 如果编码失败，移除特殊字符
        cleaned = message.encode('ascii', 'ignore').decode('ascii')
        full_message = f"[{timestamp}] {cleaned}"
        print(full_message, flush=True)
    
    # 写入日志文件
    try:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(full_message + "\n")
    except Exception as e:
        print(f"[ERROR] 写入日志失败: {e}")


def reset_proxy_ip(reset_url, timeout_s=15):
    """重置代理IP"""
    import requests
    
    log_with_time("=" * 60)
    log_with_time("[RESET] 开始重置代理IP...")
    
    try:
        response = requests.get(reset_url, timeout=timeout_s)
        response.raise_for_status()
        
        try:
            payload = response.json()
        except ValueError:
            payload = response.text.strip()
        
        log_with_time(f"[OK] 代理重置响应: {payload}")
        
        # 提取remaining_time
        if isinstance(payload, dict):
            remaining = payload.get("data", {}).get("remaining_time")
            if remaining:
                log_with_time(f"[WAIT] 冷却时间: {remaining}秒")
                time.sleep(remaining)
        
        return True
    except Exception as e:
        log_with_time(f"[ERROR] 代理重置失败: {e}")
        return False


def get_proxy_info():
    """获取代理配置"""
    proxy_host = _env("VMOS_PROXY_HOST", "ip.mproxy.vn")
    proxy_port = _env_int("VMOS_PROXY_PORT", 12416)
    proxy_account = _env("VMOS_PROXY_ACCOUNT", "cashbag")
    proxy_password = _env("VMOS_PROXY_PASSWORD")
    
    log_with_time(f"[INFO] 代理配置: {proxy_account}@{proxy_host}:{proxy_port}")
    
    return {
        "host": proxy_host,
        "port": proxy_port,
        "account": proxy_account,
        "password": proxy_password,
    }


def check_proxy_egress(proxy_info, timeout_s=15):
    """检查代理出口IP"""
    import requests
    
    log_with_time("[CHECK] 检查代理出口IP...")
    
    proxies = {
        "http": f"http://{proxy_info['account']}:{proxy_info['password']}@{proxy_info['host']}:{proxy_info['port']}",
        "https": f"http://{proxy_info['account']}:{proxy_info['password']}@{proxy_info['host']}:{proxy_info['port']}",
    }
    
    check_urls = [
        "https://api.ipify.org",
        "https://ip.sb/api/ip",
        "https://ifconfig.me/ip",
    ]
    
    egress_ip = None
    for url in check_urls:
        try:
            response = requests.get(url, proxies=proxies, timeout=timeout_s)
            response.raise_for_status()
            egress_ip = response.text.strip()
            log_with_time(f"[OK] 代理出口IP: {egress_ip} (通过 {url})")
            break
        except Exception as e:
            log_with_time(f"[WARN] {url} 检查失败: {str(e)[:50]}")
    
    if egress_ip:
        return egress_ip
    else:
        log_with_time("[ERROR] 无法获取代理出口IP")
        return None


def apply_smart_ip(client, pad_code, proxy_info, loop_num, reset_url):
    """应用智能IP"""
    log_with_time("=" * 60)
    log_with_time(f"[SMART_IP] 第 {loop_num} 次智能IP设置")
    
    # 1. 重置代理IP
    if reset_url:
        # 替换URL中的密码占位符或硬编码密码
        proxy_password = _env("VMOS_PROXY_PASSWORD")
        if proxy_password:
            # 替换硬编码的密码
            reset_url = reset_url.replace("W0oGqAOWG8YHkH1", proxy_password)
        if not reset_proxy_ip(reset_url):
            log_with_time("[WARN] 代理重置失败，继续执行...")
    
    # 2. 获取代理信息
    proxy = get_proxy_info()
    
    # 3. 检查代理出口IP（可选）
    egress_ip = check_proxy_egress(proxy)
    
    # 4. 检查智能IP可用性
    log_with_time("[CHECK] 检查智能IP可用性...")
    proxy_type = _env("VMOS_PROXY_TYPE", "http")
    check_response = client.check_smart_ip_proxy(
        host=proxy["host"],
        port=proxy["port"],
        account=proxy["account"],
        password=proxy["password"],
        proxy_type=proxy_type,
    )
    log_with_time(f"智能IP检查响应: {check_response}")
    
    check_code = check_response.get("code") if isinstance(check_response, dict) else None
    if check_code not in (0, 200, "0", "200"):
        log_with_time(f"[ERROR] 智能IP检查失败: {check_response}")
        return False
    
    check_data = _extract_proxy_check_data(check_response)
    if check_data:
        proxy_location = check_data.get("proxyLocation")
        public_ip = check_data.get("publicIp")
        proxy_working = check_data.get("proxyWorking")
        
        log_with_time(f"[INFO] 代理位置: {proxy_location}")
        log_with_time(f"[INFO] 公网IP: {public_ip}")
        log_with_time(f"[OK] 代理状态: {'正常' if proxy_working else '异常'}")
        
        if not _is_proxy_working(proxy_working):
            log_with_time("[ERROR] 智能IP不可用")
            return False
    else:
        log_with_time("[WARN] 无法解析智能IP检查数据")
        return False
    
    # 5. 应用智能IP
    log_with_time("[APPLY] 应用智能IP...")
    response = client.set_smart_ip(
        pad_codes=[pad_code],
        host=proxy["host"],
        port=proxy["port"],
        account=proxy["account"],
        password=proxy["password"],
        proxy_type=proxy_type,
        mode="proxy",
    )
    log_with_time(f"[INFO] 智能IP应用响应: {response}")
    
    if not isinstance(response, dict) or response.get("code") not in (0, 200, "0", "200"):
        log_with_time(f"[ERROR] 智能IP应用失败: {response}")
        return False
    
    task_ids = _extract_task_ids(response)
    if task_ids:
        log_with_time(f"[INFO] 任务ID: {task_ids}")
    
    # 6. 等待60秒
    wait_seconds = 60
    log_with_time(f"[WAIT] 等待 {wait_seconds} 秒...")
    time.sleep(wait_seconds)
    
    # 7. 查询任务状态
    log_with_time("[CHECK] 查询任务状态...")
    if not _wait_for_task_status(
        client,
        task_ids,
        timeout_s=300,
        interval_s=5,
    ):
        log_with_time("[ERROR] 智能IP任务超时")
        return False
    
    # 8. 获取任务详情
    for task_id in task_ids:
        detail = client.get_task_status(task_id)
        log_with_time(f"[INFO] 任务详情: {detail}")
    
    # 9. 等待设备就绪
    log_with_time("[WAIT] 等待设备就绪...")
    if not _wait_for_instance_ready(
        client,
        pad_code,
        timeout_s=600,
        interval_s=5,
    ):
        log_with_time("[ERROR] 设备未就绪")
        return False
    
    log_with_time("[OK] 设备已就绪")
    
    # 10. 更新语言
    language = _env("VMOS_LANGUAGE", "en-US")
    country = _env("VMOS_LANGUAGE_COUNTRY")
    
    log_with_time(f"[INFO] 更新语言: {language}")
    _apply_language_settings(client, type('Config', (), {
        'pad_code': pad_code,
        'language': language,
        'language_country': country,
        'ready_timeout_s': 600,
        'poll_interval_s': 5,
    })())
    
    log_with_time("=" * 60)
    log_with_time(f"[OK] 第 {loop_num} 次智能IP设置完成")
    log_with_time(f"[INFO] 代理位置: {proxy_location}")
    log_with_time(f"[INFO] 公网IP: {public_ip}")
    if egress_ip:
        log_with_time(f"[INFO] 出口IP: {egress_ip}")
    log_with_time("=" * 60)
    
    return True


def load_env_from_file(env_file):
    """从文件加载环境变量"""
    import re
    
    if not os.path.exists(env_file):
        log_with_time(f"[WARN] 环境变量文件不存在: {env_file}")
        return
    
    with open(env_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            # 跳过注释和空行
            if not line or line.startswith('#'):
                continue
            # 匹配 KEY=VALUE 格式
            match = re.match(r'^(\w+)=(.*)$', line)
            if match:
                key, value = match.groups()
                # 移除值两端的引号
                value = value.strip('"\'')
                os.environ[key] = value
                log_with_time(f"[ENV] {key}={value[:20]}..." if len(value) > 20 else f"[ENV] {key}={value}")


def main():
    """主函数"""
    # 加载环境变量
    env_file = os.path.join(os.path.dirname(__file__), "vmos.env")
    load_env_from_file(env_file)
    
    log_with_time("[START] 开始循环智能IP测试")
    
    # 获取配置
    access_key = _env("VMOS_ACCESS_KEY_ID", required=True)
    secret_key = _env("VMOS_SECRET_ACCESS_KEY", required=True)
    host = _env("VMOS_HOST", "api.vmoscloud.com")
    timeout = _env_int("VMOS_TIMEOUT_S", 30)
    pad_code = _env("VMOS_PAD_CODE", required=True)
    reset_url = _env("VMOS_PROXY_RESET_URL")
    
    # 循环次数
    loop_count = 5
    
    # 创建客户端
    client = VMOSCloudClient(
        access_key_id=access_key,
        secret_access_key=secret_key,
        host=host,
        timeout=timeout,
    )
    
    # 循环测试
    success_count = 0
    fail_count = 0
    
    for i in range(1, loop_count + 1):
        log_with_time(f"\n{'=' * 60}")
        log_with_time(f"[LOOP] 开始第 {i}/{loop_count} 次循环")
        log_with_time(f"{'=' * 60}")
        
        try:
            if apply_smart_ip(client, pad_code, None, i, reset_url):
                success_count += 1
                log_with_time(f"[OK] 第 {i} 次循环成功")
            else:
                fail_count += 1
                log_with_time(f"[FAIL] 第 {i} 次循环失败")
        except Exception as e:
            fail_count += 1
            log_with_time(f"[ERROR] 第 {i} 次循环异常: {e}")
        
        # 如果不是最后一次循环，等待一段时间
        if i < loop_count:
            log_with_time(f"[WAIT] 等待 10 秒后继续下一次循环...")
            time.sleep(10)
    
    # 总结
    log_with_time("\n" + "=" * 60)
    log_with_time("[SUMMARY] 测试总结")
    log_with_time("=" * 60)
    log_with_time(f"[INFO] 总循环次数: {loop_count}")
    log_with_time(f"[INFO] 成功次数: {success_count}")
    log_with_time(f"[INFO] 失败次数: {fail_count}")
    log_with_time(f"[INFO] 成功率: {success_count / loop_count * 100:.1f}%")
    log_with_time("=" * 60)
    log_with_time("[DONE] 测试完成")
    
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
