# 豆包AI验证码识别接口文档

## 概述

本接口集成了豆包AI的视觉识别能力，可以用于识别各种验证码（包括点选验证码、拖动验证码等），并返回百分比坐标信息。

## 接口地址

```
POST /api/doubao/captcha/solve
```

## 认证方式

需要在请求头中包含API Token：

```http
X-Api-Token: YOUR_TOKEN
```

API Token可在面板的设置页面查看或重置。

## 请求参数

| 参数名 | 类型 | 必需 | 描述 |
|--------|------|------|------|
| image_url | string | 二选一 | 图片的公网URL地址 |
| image_base64 | string | 二选一 | 图片的base64编码（注意：当前版本仅支持image_url，因为豆包API需要可访问的URL） |
| question | string | 是 | 验码问题，例如："你看见了什么？"、"请点击图中所有的交通信号灯" |
| model | string | 否 | 豆包模型名称，默认 `doubao-seed-1-8-251228` |

## 请求示例

### 使用图片URL（推荐）

```bash
curl -X POST http://127.0.0.1:5050/api/doubao/captcha/solve \
  -H "Content-Type: application/json" \
  -H "X-Api-Token: YOUR_TOKEN" \
  -d '{
    "image_url": "https://example.com/captcha.png",
    "question": "你看见了什么？"
  }'
```

### 使用Python请求

```python
import requests

url = "http://127.0.0.1:5050/api/doubao/captcha/solve"
headers = {
    "Content-Type": "application/json",
    "X-Api-Token": "YOUR_TOKEN"
}
payload = {
    "image_url": "https://example.com/captcha.png",
    "question": "请点击图中所有的交通信号灯"
}

response = requests.post(url, headers=headers, json=payload)
result = response.json()

if result["ok"]:
    print("识别成功！")
    for coord in result["coordinates"]:
        print(f"坐标: x={coord['x']}, y={coord['y']}")
else:
    print(f"识别失败: {result['error']}")
```

### 使用JavaScript请求

```javascript
const response = await fetch('http://127.0.0.1:5050/api/doubao/captcha/solve', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-Api-Token': 'YOUR_TOKEN'
  },
  body: JSON.stringify({
    image_url: 'https://example.com/captcha.png',
    question: '你看见了什么？'
  })
});

const result = await response.json();

if (result.ok) {
  console.log('识别成功！');
  result.coordinates.forEach(coord => {
    console.log(`坐标: x=${coord.x}, y=${coord.y}`);
  });
} else {
  console.error('识别失败:', result.error);
}
```

## 响应格式

### 成功响应

```json
{
  "ok": true,
  "model": "doubao-seed-1-8-251228",
  "question": "你看见了什么？",
  "image_url": "https://example.com/captcha.png",
  "coordinates": [
    {"x": 0.5, "y": 0.3},
    {"x": 0.7, "y": 0.4}
  ],
  "raw_response": {
    "原始API响应数据..."
  }
}
```

### 错误响应

```json
{
  "ok": false,
  "error": "错误描述信息"
}
```

## 字段说明

| 字段 | 类型 | 描述 |
|------|------|------|
| ok | boolean | 请求是否成功 |
| model | string | 使用的豆包模型名称 |
| question | string | 提交的问题 |
| image_url | string | 识别的图片URL |
| coordinates | array | 识别到的坐标数组，每个坐标为百分比格式（0-1之间） |
| raw_response | object | 豆包API的原始响应数据 |

## 坐标说明

返回的坐标为百分比格式，范围在0-1之间：

- `x=0` 表示图片最左侧
- `x=1` 表示图片最右侧
- `y=0` 表示图片最顶部
- `y=1` 表示图片最底部

### 将百分比转换为像素坐标

```python
# 如果图片宽度为800，高度为600
img_width = 800
img_height = 600

# 百分比坐标
percent_x = 0.5
percent_y = 0.3

# 转换为像素坐标
pixel_x = int(percent_x * img_width)  # 400
pixel_y = int(percent_y * img_height)  # 180
```

## 常见使用场景

### 1. 点选验证码识别

```python
payload = {
    "image_url": "https://example.com/captcha.png",
    "question": "请点击图中所有的交通信号灯"
}
```

### 2. 拖动验证码识别

```python
payload = {
    "image_url": "https://example.com/slide_captcha.png",
    "question": "请识别滑块应该移动到哪个位置"
}
```

### 3. 物体检测

```python
payload = {
    "image_url": "https://example.com/image.png",
    "question": "图中有什么物体？请列出所有看到的物体及其位置"
}
```

## 注意事项

1. **图片URL必须是公网可访问的**：由于豆包API的限制，需要提供可公开访问的图片URL，不支持内网地址
2. **图片大小限制**：最大支持10MB的图片
3. **API Token保护**：请妥善保管API Token，不要泄露
4. **响应超时**：接口超时时间为30秒
5. **坐标格式**：返回的坐标为百分比格式，需要根据实际图片尺寸进行转换

## 错误处理

### 常见错误码

| HTTP状态码 | 错误信息 | 说明 |
|-----------|---------|------|
| 400 | image_url is required | 必须提供image_url参数 |
| 400 | image too large | 图片大小超过10MB限制 |
| 401 | unauthorized | API Token无效或未提供 |
| 500 | API request failed | 豆包API请求失败 |
| 504 | API request timeout | 请求超时 |

### 错误处理示例

```python
response = requests.post(url, headers=headers, json=payload)

if response.status_code == 200:
    result = response.json()
    if result["ok"]:
        # 处理成功结果
        coordinates = result["coordinates"]
    else:
        # 处理业务错误
        print(f"识别失败: {result['error']}")
elif response.status_code == 401:
    print("API Token无效，请检查配置")
elif response.status_code == 400:
    print("请求参数错误")
else:
    print(f"请求失败，状态码: {response.status_code}")
```

## 高级用法

### 自定义模型

如果需要使用其他豆包模型，可以指定model参数：

```python
payload = {
    "image_url": "https://example.com/captcha.png",
    "question": "你看见了什么？",
    "model": "doubao-pro-32k"  # 使用专业版模型
}
```

### 批量处理

```python
captchas = [
    {"url": "https://example.com/captcha1.png", "question": "你看见了什么？"},
    {"url": "https://example.com/captcha2.png", "question": "请点击图中所有的汽车"},
    {"url": "https://example.com/captcha3.png", "question": "识别滑块位置"}
]

results = []
for captcha in captchas:
    payload = {
        "image_url": captcha["url"],
        "question": captcha["question"]
    }
    response = requests.post(url, headers=headers, json=payload)
    results.append(response.json())
```

## 与其他验证码接口对比

| 特性 | 豆包API接口 | hCaptcha接口 |
|------|-------------|---------------|
| AI模型 | 豆包AI | 第三方服务 |
| 支持类型 | 点选、拖动、物体检测 | hCaptcha验证码 |
| 返回格式 | 百分比坐标 | 像素坐标+动作序列 |
| 图片要求 | 公网URL | base64或URL |
| 灵活性 | 高，支持自定义问题 | 低，固定格式 |

## 故障排查

### 问题：返回"image_url is required"

**解决方案**：确保提供了image_url参数，并且是公网可访问的URL。

### 问题：识别结果为空坐标

**解决方案**：
1. 检查问题是否清晰明确
2. 确认图片URL可访问
3. 尝试调整问题的表述方式

### 问题：请求超时

**解决方案**：
1. 检查网络连接
2. 确认豆包API服务正常
3. 考虑减小图片大小

## 技术支持

如有问题，请联系技术支持或查看日志文件：
- `panel/data/panel_server.out.log` - 输出日志
- `panel/data/panel_server.err.log` - 错误日志

## 更新日志

### v1.0.0 (2024-01-20)
- 初始版本
- 支持图片URL识别
- 支持百分比坐标返回
- 集成豆包API
