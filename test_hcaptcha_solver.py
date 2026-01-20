#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试 hCaptcha 验证码识别服务
"""

import sys
import json
from pathlib import Path

# 添加 panel 目录到 Python 路径
panel_dir = Path(__file__).parent / "panel"
sys.path.insert(0, str(panel_dir))

from hcaptcha_solver import solve_hcaptcha, set_debug_mode


def main():
    # 设置调试模式
    set_debug_mode(True)
    
    # 图片路径
    image_path = r"C:\Users\a2720\Desktop\screenshot.png"
    
    # 谜题文本
    text_instructions = "please drag the shape half on the right to complete the shape"
    
    print("=" * 60)
    print("hCaptcha 验证码识别测试")
    print("=" * 60)
    print(f"图片路径: {image_path}")
    print(f"谜题文本: {text_instructions}")
    print("=" * 60)
    
    # 调用识别服务
    result = solve_hcaptcha(
        image_path=image_path,
        text_instructions=text_instructions,
        options={
            "action": "swipe",  # 根据谜题，这是一个拖拽验证码
            "click_type": "hcap",
            "use_json": True,
            "max_attempts": 30,
            "interval_ms": 2000,
        }
    )
    
    print("\n识别结果:")
    print("=" * 60)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    print("=" * 60)
    
    # 分析结果
    if result.get("success"):
        print("\n[SUCCESS] 识别成功!")
        coordinates = result.get("coordinates", [])
        print(f"识别到 {len(coordinates)} 个坐标点:")
        for i, coord in enumerate(coordinates, 1):
            print(f"  {i}. X: {coord.get('x')}, Y: {coord.get('y')}")
        
        if "actions" in result:
            actions = result["actions"]
            print(f"\n生成了 {len(actions)} 个动作:")
            for i, action in enumerate(actions, 1):
                action_type = action.get("type")
                if action_type == "swipe":
                    print(f"  {i}. 拖拽: 从 ({action.get('startX')}, {action.get('startY')}) 到 ({action.get('endX')}, {action.get('endY')}), 耗时 {action.get('durationMs')}ms")
                elif action_type == "click":
                    print(f"  {i}. 点击: ({action.get('x')}, {action.get('y')}), 延迟 {action.get('delayMs')}ms")
    else:
        print(f"\n[FAILED] 识别失败: {result.get('error')}")
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
