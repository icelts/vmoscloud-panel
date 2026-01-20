# ADB截图API使用说明

## 概述

通过Panel的API接口执行ADB截图命令，解决Auto.js在Android 13上无法直接截图的问题。

## 认证方式

本API使用 **X-Api-Token** 进行鉴权，无需登录会话。

获取X-Api-Token：
1. 在Panel的设置页面生成或查看API Token
2. 或者在 `data/config.json` 中查看 `email.api_token` 字段

## API端点

```
POST /api/devices/{device_id}/screenshot
```

## 请求参数

### 路径参数

- `device_id`: 设备ID（必需）

### 请求头（JSON）

```json
{
  "Content-Type": "application/json",
  "X-Api-Token": "YOUR_API_TOKEN_HERE"
}
```

### 请求体（JSON）

```json
{
  "save_path": "/sdcard/screenshot.png",
  "return_base64": false,
  "timeout_s": 30
}
```

| 参数 | 类型 | 必需 | 默认值 | 说明 |
|------|------|------|--------|------|
| save_path | string | 否 | /sdcard/screenshot.png | 截图保存路径 |
| return_base64 | boolean | 否 | false | 是否返回截图的base64编码 |
| timeout_s | integer | 否 | 30 | ADB命令执行超时时间（秒） |

## 响应格式

### 成功响应

**仅保存截图到设备（return_base64=false）：**

```json
{
  "ok": true,
  "device_id": "ACPXXXX",
  "save_path": "/sdcard/screenshot.png",
  "screenshot_saved": true,
  "adb_response": {
    "code": 0,
    "data": "截图成功"
  }
}
```

**保存并返回base64（return_base64=true）：**

```json
{
  "ok": true,
  "device_id": "ACPXXXX",
  "save_path": "/sdcard/screenshot.png",
  "base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
  "adb_response": {
    "code": 0,
    "data": "截图成功"
  }
}
```

### 错误响应

```json
{
  "ok": false,
  "error": "错误信息"
}
```

## 使用场景

### 场景1：仅截图到设备

适用于需要截图保存在设备上，后续通过其他方式传输的情况。

**请求示例：**

```bash
curl -X POST http://127.0.0.1:5050/api/devices/ACPXXXX/screenshot \
  -H "Content-Type: application/json" \
  -H "X-Api-Token: YOUR_API_TOKEN_HERE" \
  -d '{
    "save_path": "/sdcard/screenshot.png",
    "return_base64": false
  }'
```

### 场景2：截图并返回base64

适用于需要立即获取截图数据的情况，如实时预览。

**请求示例：**

```bash
curl -X POST http://127.0.0.1:5050/api/devices/ACPXXXX/screenshot \
  -H "Content-Type: application/json" \
  -H "X-Api-Token: YOUR_API_TOKEN_HERE" \
  -d '{
    "return_base64": true,
    "timeout_s": 30
  }'
```

### 场景3：自定义保存路径

```bash
curl -X POST http://127.0.0.1:5050/api/devices/ACPXXXX/screenshot \
  -H "Content-Type: application/json" \
  -H "X-Api-Token: YOUR_API_TOKEN_HERE" \
  -d '{
    "save_path": "/sdcard/screenshots/test_001.png",
    "return_base64": false
  }'
```

## Auto.js调用示例

### 方法1：仅截图到设备

```javascript
// Panel配置
const PANEL_URL = "http://127.0.0.1:5050";
const DEVICE_ID = "ACPXXXX";
const API_TOKEN = "YOUR_API_TOKEN_HERE";  // 在Panel设置页面获取

/**
 * 通过Panel API执行ADB截图
 * @param {string} savePath 截图保存路径
 * @returns {boolean} 是否成功
 */
function screenshotViaPanel(savePath) {
    savePath = savePath || "/sdcard/screenshot.png";
    
    const url = `${PANEL_URL}/api/devices/${DEVICE_ID}/screenshot`;
    
    const response = http.postJson({
        url: url,
        headers: {
            "Content-Type": "application/json",
            "X-Api-Token": API_TOKEN
        },
        body: {
            save_path: savePath,
            return_base64: false,
            timeout_s: 30
        }
    });
    
    if (response.body && response.body.ok) {
        console.log("截图成功:", response.body);
        return true;
    } else {
        console.error("截图失败:", response.body);
        return false;
    }
}

// 使用示例
if (screenshotViaPanel("/sdcard/screenshot.png")) {
    toast("截图成功");
    // 可以继续使用截图文件
    // var img = images.read("/sdcard/screenshot.png");
} else {
    toast("截图失败");
}
```

### 方法2：截图并获取base64

```javascript
// Panel配置
const PANEL_URL = "http://127.0.0.1:5050";
const DEVICE_ID = "ACPXXXX";
const API_TOKEN = "YOUR_API_TOKEN_HERE";

/**
 * 通过Panel API截图并返回base64
 * @returns {string|null} base64编码的截图，失败返回null
 */
function screenshotAndGetBase64() {
    const url = `${PANEL_URL}/api/devices/${DEVICE_ID}/screenshot`;
    
    const response = http.postJson({
        url: url,
        headers: {
            "Content-Type": "application/json",
            "X-Api-Token": API_TOKEN
        },
        body: {
            return_base64: true,
            timeout_s: 30
        }
    });
    
    if (response.body && response.body.ok && response.body.base64) {
        console.log("截图成功");
        return response.body.base64;
    } else {
        console.error("截图失败:", response.body);
        return null;
    }
}

// 使用示例
const base64Img = screenshotAndGetBase64();
if (base64Img) {
    // 将base64转换为图片对象
    var img = images.fromBase64(base64Img);
    images.save(img, "/sdcard/screenshot_from_api.png");
    toast("截图成功并保存");
    img.recycle();
} else {
    toast("截图失败");
}
```

### 方法3：完整封装类

```javascript
/**
 * Panel截图助手类（使用X-Api-Token鉴权）
 */
function PanelScreenshotHelper(panelUrl, deviceId, apiToken) {
    this.panelUrl = panelUrl;
    this.deviceId = deviceId;
    this.apiToken = apiToken;
    
    /**
     * 截图到设备
     */
    this.capture = function(savePath) {
        savePath = savePath || "/sdcard/screenshot.png";
        
        const url = `${this.panelUrl}/api/devices/${this.deviceId}/screenshot`;
        const response = http.postJson({
            url: url,
            headers: {
                "Content-Type": "application/json",
                "X-Api-Token": this.apiToken
            },
            body: {
                save_path: savePath,
                return_base64: false
            }
        });
        
        return response.body && response.body.ok;
    };
    
    /**
     * 截图并返回base64
     */
    this.captureToBase64 = function() {
        const url = `${this.panelUrl}/api/devices/${this.deviceId}/screenshot`;
        const response = http.postJson({
            url: url,
            headers: {
                "Content-Type": "application/json",
                "X-Api-Token": this.apiToken
            },
            body: {
                return_base64: true
            }
        });
        
        if (response.body && response.body.ok) {
            return response.body.base64 || null;
        }
        return null;
    };
}

// 使用示例
const helper = new PanelScreenshotHelper(
    "http://127.0.0.1:5050",
    "ACPXXXX",
    "YOUR_API_TOKEN_HERE"
);

// 截图到设备
if (helper.capture("/sdcard/test.png")) {
    toast("截图成功");
}

// 截图并获取base64
const base64 = helper.captureToBase64();
if (base64) {
    const img = images.fromBase64(base64);
    // 使用图片...
    img.recycle();
}
```

### 方法4：带重试的截图函数

```javascript
/**
 * 带重试机制的截图函数
 * @param {string} savePath 保存路径
 * @param {number} maxRetries 最大重试次数
 * @param {number} retryDelay 重试延迟（毫秒）
 * @returns {boolean} 是否成功
 */
function screenshotWithRetry(savePath, maxRetries, retryDelay) {
    savePath = savePath || "/sdcard/screenshot.png";
    maxRetries = maxRetries || 3;
    retryDelay = retryDelay || 1000;
    
    const PANEL_URL = "http://127.0.0.1:5050";
    const DEVICE_ID = "ACPXXXX";
    const API_TOKEN = "YOUR_API_TOKEN_HERE";
    
    for (let i = 0; i < maxRetries; i++) {
        const url = `${PANEL_URL}/api/devices/${DEVICE_ID}/screenshot`;
        const response = http.postJson({
            url: url,
            headers: {
                "Content-Type": "application/json",
                "X-Api-Token": API_TOKEN
            },
            body: {
                save_path: savePath,
                return_base64: false
            }
        });
        
        if (response.body && response.body.ok) {
            console.log(`截图成功 (尝试 ${i + 1}/${maxRetries})`);
            return true;
        }
        
        console.error(`截图失败 (尝试 ${i + 1}/${maxRetries}):`, response.body);
        
        if (i < maxRetries - 1) {
            console.log(`等待 ${retryDelay}ms 后重试...`);
            sleep(retryDelay);
        }
    }
    
    return false;
}

// 使用示例
if (screenshotWithRetry("/sdcard/screenshot.png", 3, 2000)) {
    toast("截图成功");
} else {
    toast("截图失败，已达到最大重试次数");
}
```

## 获取API Token

### 方法1：通过Panel设置页面

1. 访问 `http://127.0.0.1:5050/settings`
2. 在"邮箱API"部分查看"API Token"
3. 点击"重置"可以生成新的token

### 方法2：通过配置文件

在 `data/config.json` 中查看：

```json
{
  "email": {
    "api_token": "your_api_token_here"
  }
}
```

## cURL命令行工具

### 截图到设备

```bash
#!/bin/bash

PANEL_URL="http://127.0.0.1:5050"
DEVICE_ID="ACPXXXX"
API_TOKEN="YOUR_API_TOKEN_HERE"

curl -X POST "${PANEL_URL}/api/devices/${DEVICE_ID}/screenshot" \
  -H "Content-Type: application/json" \
  -H "X-Api-Token: ${API_TOKEN}" \
  -d '{
    "save_path": "/sdcard/screenshot.png",
    "return_base64": false
  }'
```

### 截图并返回base64

```bash
#!/bin/bash

PANEL_URL="http://127.0.0.1:5050"
DEVICE_ID="ACPXXXX"
API_TOKEN="YOUR_API_TOKEN_HERE"

curl -X POST "${PANEL_URL}/api/devices/${DEVICE_ID}/screenshot" \
  -H "Content-Type: application/json" \
  -H "X-Api-Token: ${API_TOKEN}" \
  -d '{
    "return_base64": true
  }' | jq -r '.base64' | base64 -d > screenshot.png
```

## Python调用示例

```python
import requests
import base64

# 配置
PANEL_URL = "http://127.0.0.1:5050"
DEVICE_ID = "ACPXXXX"
API_TOKEN = "YOUR_API_TOKEN_HERE"

# 请求头
headers = {
    "Content-Type": "application/json",
    "X-Api-Token": API_TOKEN
}

# 截图到设备
screenshot_data = {
    "save_path": "/sdcard/screenshot.png",
    "return_base64": False
}

response = requests.post(
    f"{PANEL_URL}/api/devices/{DEVICE_ID}/screenshot",
    headers=headers,
    json=screenshot_data,
    timeout=30
)

if response.json().get("ok"):
    print("截图成功")
    print(response.json())
else:
    print("截图失败:", response.json())

# 截图并返回base64
screenshot_data["return_base64"] = True

response = requests.post(
    f"{PANEL_URL}/api/devices/{DEVICE_ID}/screenshot",
    headers=headers,
    json=screenshot_data,
    timeout=30
)

if response.json().get("ok"):
    print("截图成功")
    result = response.json()
    base64_data = result.get("base64")
    if base64_data:
        # 保存base64为图片
        with open("screenshot.png", "wb") as f:
            f.write(base64.b64decode(base64_data))
        print("截图已保存到 screenshot.png")
else:
    print("截图失败:", response.json())
```

## 故障排查

### 问题1：提示 "X-Api-Token required"

**原因**：未提供API Token

**解决方案**：
1. 在Panel设置页面查看"邮箱API Token"
2. 在请求头中添加 `X-Api-Token: YOUR_TOKEN`

### 问题2：提示 "invalid token"

**原因**：API Token无效或已过期

**解决方案**：
1. 在Panel设置页面重新生成API Token
2. 确保使用最新的token

### 问题3：提示 "device not found"

**原因**：设备ID不存在

**解决方案**：
1. 检查设备ID是否正确
2. 在Panel的设备页面确认设备已创建

### 问题4：提示 "VMOS credentials not configured"

**原因**：设备未配置VMOS API凭证

**解决方案**：
1. 在Panel中为设备配置VMOS_ACCESS_KEY_ID和VMOS_SECRET_ACCESS_KEY
2. 确保凭证有效

### 问题5：截图超时

**原因**：ADB命令执行超时

**解决方案**：
1. 增加timeout_s参数值
2. 检查设备网络连接
3. 检查设备是否正常运行

### 问题6：base64转换失败

**原因**：截图文件读取或转换失败

**解决方案**：
1. 检查截图文件是否存在
2. 检查文件权限
3. 检查设备存储空间

## 优势

相比直接使用Auto.js截图，通过Panel API截图的优势：

1. **兼容性更好**：不依赖Auto.js的截图功能，通过ADB命令实现
2. **稳定性更高**：使用VMOS官方API执行ADB命令
3. **灵活性更强**：可以选择只保存到设备或返回base64
4. **易于调试**：API返回详细的错误信息
5. **远程控制**：可以通过Panel远程触发截图
6. **统一鉴权**：使用X-Api-Token，无需管理session

## 注意事项

1. **鉴权**：API需要X-Api-Token，确保token有效
2. **超时**：根据设备性能调整timeout_s参数
3. **存储路径**：确保save_path路径有写入权限
4. **性能**：base64模式会增加网络传输量，按需使用
5. **权限**：确保Panel可以访问VMOS API
6. **Token安全**：妥善保管API Token，不要在公共代码库中暴露

## 相关文档

- [VMOS Cloud API文档](https://cloud.vmoscloud.com/vmoscloud/doc/zh/server/OpenAPI.html)
- [Panel主程序](panel/app.py)
- [VMOS客户端](panel/vmos_cloud_client.py)
- [设备回调模拟工具](panel/mock_device_callback.py)
