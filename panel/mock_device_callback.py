#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模拟设备发送回调的脚本

使用方法:
1. 修改 PANEL_URL 和 PAD_CODE 为你的配置
2. 如果配置了回调token，需要设置 CALLBACK_TOKEN
3. 运行脚本: python mock_device_callback.py
"""

import json
import sys
import requests
from pathlib import Path

# ==================== 配置区域 ====================

# Panel URL (默认本地端口5050)
PANEL_URL = "http://127.0.0.1:5050"

# 设备ID (pad_code)
PAD_CODE = "ACPXXXX"  # 修改为你的实际设备ID

# 回调鉴权token (如果在配置中设置了VMOS_CALLBACK_TOKEN，需要设置此项)
CALLBACK_TOKEN = ""  # 留空表示不使用token

# 事件类型
EVENT = "done"  # 可选值: "done", "success", "fail", "error", "pending" 等

# 状态
STATUS = "completed"  # 可选值: "completed", "failed", "pending", "running" 等

# 额外的自定义数据
EXTRA_DATA = {
    "message": "任务已完成",
    "timestamp": None,  # 会自动填充当前时间戳
    "custom_field": "自定义值"
}

# ==================== 代码区域 ====================

def send_callback(panel_url, pad_code, token=None, event=None, status=None, extra_data=None):
    """
    发送设备回调到Panel
    
    Args:
        panel_url: Panel的URL
        pad_code: 设备ID
        token: 回调鉴权token (可选)
        event: 事件类型 (可选)
        status: 状态 (可选)
        extra_data: 额外数据 (可选)
    
    Returns:
        dict: 响应结果
    """
    import time
    
    # 构建回调payload
    payload = {
        "padCode": pad_code,
    }
    
    # 添加可选字段
    if token:
        payload["token"] = token
    if event:
        payload["event"] = event
    if status:
        payload["status"] = status
    
    # 合并额外数据
    if extra_data:
        if isinstance(extra_data, dict):
            payload.update(extra_data)
            # 自动填充时间戳
            if "timestamp" in extra_data and extra_data["timestamp"] is None:
                payload["timestamp"] = int(time.time())
    
    # 构建完整的API URL
    api_url = f"{panel_url.rstrip('/')}/api/trigger"
    
    print(f"正在发送回调到: {api_url}")
    print(f"设备ID: {pad_code}")
    print(f"Payload: {json.dumps(payload, ensure_ascii=False, indent=2)}")
    
    try:
        # 发送POST请求
        headers = {
            "Content-Type": "application/json"
        }
        
        # 如果有token，也可以放在header中
        if token:
            headers["X-Webhook-Token"] = token
        
        response = requests.post(
            api_url,
            json=payload,
            headers=headers,
            timeout=10
        )
        
        print(f"\n响应状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        
        if response.status_code == 200:
            result = response.json()
            if result.get("ok"):
                print("\n✓ 回调发送成功!")
                return result
            else:
                print(f"\n✗ 回调发送失败: {result.get('error')}")
                return result
        else:
            print(f"\n✗ HTTP错误: {response.status_code}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"\n✗ 请求失败: {e}")
        return None
    except Exception as e:
        print(f"\n✗ 未知错误: {e}")
        return None


def main():
    """主函数"""
    print("=" * 60)
    print("模拟设备回调发送器")
    print("=" * 60)
    print()
    
    # 检查配置
    if not PANEL_URL:
        print("错误: PANEL_URL 未设置")
        sys.exit(1)
    
    if not PAD_CODE:
        print("错误: PAD_CODE 未设置")
        sys.exit(1)
    
    # 发送回调
    result = send_callback(
        panel_url=PANEL_URL,
        pad_code=PAD_CODE,
        token=CALLBACK_TOKEN,
        event=EVENT,
        status=STATUS,
        extra_data=EXTRA_DATA
    )
    
    print()
    print("=" * 60)
    
    if result and result.get("ok"):
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
