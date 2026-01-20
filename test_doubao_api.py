"""
测试豆包API验证码识别接口
"""
import requests
import base64

# 配置
API_URL = "http://127.0.0.1:5050/api/doubao/captcha/solve"
API_TOKEN = "YOUR_API_TOKEN"  # 请替换为实际的API Token

# 测试1: 使用图片URL
def test_with_image_url():
    print("=== 测试1: 使用图片URL ===")
    payload = {
        "image_url": "https://ark-project.tos-cn-beijing.volces.com/doc_image/ark_demo_img_1.png",
        "question": "你看见了什么？"
    }
    
    response = requests.post(
        API_URL,
        headers={
            "Content-Type": "application/json",
            "X-Api-Token": API_TOKEN
        },
        json=payload,
        timeout=30
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")

# 测试2: 使用base64图片
def test_with_base64():
    print("\n=== 测试2: 使用base64图片 ===")
    
    # 读取测试图片并转换为base64
    try:
        with open("test_captcha.png", "rb") as f:
            image_data = f.read()
        image_base64 = base64.b64encode(image_data).decode('utf-8')
    except FileNotFoundError:
        print("测试图片 test_captcha.png 未找到，跳过此测试")
        return
    
    payload = {
        "image_base64": image_base64,
        "question": "请点击图中所有的交通信号灯"
    }
    
    response = requests.post(
        API_URL,
        headers={
            "Content-Type": "application/json",
            "X-Api-Token": API_TOKEN
        },
        json=payload,
        timeout=30
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")

if __name__ == "__main__":
    print("豆包API验证码识别接口测试")
    print("=" * 50)
    
    # 注意: 当前实现只支持image_url，因为豆包API需要可访问的URL
    test_with_image_url()
    
    # 测试base64功能（需要先实现图片上传到图床的功能）
    # test_with_base64()
