#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试 FastAPI hCaptcha 验证码识别接口
"""

import base64
import json
import requests
from pathlib import Path

# API 配置
API_URL = "http://127.0.0.1:5050/api/hcaptcha/solve"
API_TOKEN = "YOUR_API_TOKEN_HERE"  # 请替换为实际的 API Token

# 图片路径
IMAGE_PATH = r"C:\Users\a2720\Desktop\screenshot.png"

# 验证码谜题
TEXT_INSTRUCTIONS = "please drag the shape half on the right to complete the shape"


def main():
    # 读取图片并转换为 base64
    print(f"读取图片: {IMAGE_PATH}")
    with open(IMAGE_PATH, "rb") as f:
        image_data = f.read()
    
    # 转换为 base64
    base64_data = base64.b64encode(image_data).decode("utf-8")
    print(f"图片大小: {len(image_data)} 字节")
    print(f"Base64 大小: {len(base64_data)} 字节")
    
    # 准备请求体
    payload = {
        "image_base64": base64_data,
        "text_instructions": TEXT_INSTRUCTIONS,
        "click_type": "hcap2",
        "action": "swipe",
        "use_json": True,
        "max_attempts": 30,
        "interval_ms": 2000,
    }
    
    # 发送请求
    headers = {
        "Content-Type": "application/json",
        "X-Api-Token": API_TOKEN,
    }
    
    print("\n发送请求到 API...")
    print(f"URL: {API_URL}")
    print(f"谜题: {TEXT_INSTRUCTIONS}")
    
    try:
        response = requests.post(
            API_URL,
            headers=headers,
            json=payload,
            timeout=120  # 2 分钟超时
        )
        
        print(f"\n状态码: {response.status_code}")
        
        # 解析响应
        result = response.json()
        
        print("\n响应结果:")
        print("=" * 60)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print("=" * 60)
        
        # 分析结果
        if result.get("ok"):
            print("\n[SUCCESS] 识别成功!")
            coordinates = result.get("coordinates", [])
            print(f"识别到 {len(coordinates)} 个坐标点:")
            for i, coord in enumerate(coordinates, 1):
                print(f"  {i}. X: {coord.get('x')}, Y: {coord.get('y')}")
            
            actions = result.get("actions", [])
            print(f"\n生成了 {len(actions)} 个动作:")
            for i, action in enumerate(actions, 1):
                action_type = action.get("type")
                if action_type == "swipe":
                    print(f"  {i}. 拖拽: 从 ({action.get('startX')}, {action.get('startY')}) "
                          f"到 ({action.get('endX')}, {action.get('endY')}), "
                          f"耗时 {action.get('durationMs')}ms")
                elif action_type == "click":
                    print(f"  {i}. 点击: ({action.get('x')}, {action.get('y')}), "
                          f"延迟 {action.get('delayMs')}ms")
            
            raw_request = result.get("rawRequest")
            if raw_request:
                print(f"\n原始请求: {raw_request}")
        else:
            print(f"\n[FAILED] 识别失败: {result.get('error')}")
            return 1
            
    except requests.exceptions.Timeout:
        print("\n[ERROR] 请求超时")
        return 1
    except requests.exceptions.ConnectionError:
        print("\n[ERROR] 无法连接到 API 服务器")
        print("请确保面板服务正在运行: python panel/app.py")
        return 1
    except Exception as e:
        print(f"\n[ERROR] 请求失败: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
