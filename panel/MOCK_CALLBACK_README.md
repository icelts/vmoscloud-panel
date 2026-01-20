# 设备回调模拟工具使用说明

## 概述

`mock_device_callback.py` 是一个模拟VMOS云设备发送回调的测试工具，用于测试Panel的回调接收功能。

## 快速开始

### 1. 配置脚本

编辑 `mock_device_callback.py` 文件中的配置区域：

```python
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
```

### 2. 运行脚本

```bash
cd panel
python mock_device_callback.py
```

### 3. 查看结果

脚本会显示发送的回调和Panel的响应：

```
============================================================
模拟设备回调发送器
============================================================

正在发送回调到: http://127.0.0.1:5050/api/trigger
设备ID: ACPXXXX
Payload: {
  "padCode": "ACPXXXX",
  "event": "done",
  "status": "completed",
  "message": "任务已完成",
  "timestamp": 1705185600,
  "custom_field": "自定义值"
}

响应状态码: 200
响应内容: {"ok": true}

✓ 回调发送成功!

============================================================
```

## 配置说明

### PANEL_URL

Panel服务器的URL地址。
- 本地测试: `http://127.0.0.1:5050`
- 远程服务器: `http://your-server-ip:5050`

### PAD_CODE

设备ID，对应Panel中配置的设备ID。
- 可以在Panel的设备页面查看
- 或者在 `data/devices.json` 中查看

### CALLBACK_TOKEN

回调鉴权token，用于验证回调的合法性。
- 如果Panel配置中设置了 `VMOS_CALLBACK_TOKEN`，则需要在此处设置相同的token
- 如果未设置，可以留空

### EVENT

事件类型，表示触发的事件名称。
常用值：
- `done`: 任务完成
- `success`: 成功
- `fail`: 失败
- `error`: 错误
- `pending`: 进行中

### STATUS

状态，表示当前的状态。
常用值：
- `completed`: 已完成
- `failed`: 失败
- `pending`: 待处理
- `running`: 运行中

### EXTRA_DATA

额外的自定义数据，可以根据需要添加任意字段。

## 常见使用场景

### 场景1: 模拟任务完成

```python
EVENT = "done"
STATUS = "completed"
EXTRA_DATA = {
    "message": "一键新机完成",
    "task_type": "one_click_new_phone"
}
```

### 场景2: 模拟任务失败

```python
EVENT = "fail"
STATUS = "failed"
EXTRA_DATA = {
    "message": "一键新机失败",
    "error": "设备未就绪",
    "error_code": "DEVICE_NOT_READY"
}
```

### 场景3: 模拟进度更新

```python
EVENT = "progress"
STATUS = "running"
EXTRA_DATA = {
    "progress": 50,
    "message": "正在安装应用",
    "total_steps": 5,
    "current_step": 3
}
```

### 场景4: 模拟自定义事件

```python
EVENT = "custom_event"
STATUS = "custom_status"
EXTRA_DATA = {
    "event_type": "user_action",
    "action": "button_clicked",
    "button_id": "submit_button",
    "user_data": {
        "username": "test_user",
        "session_id": "abc123"
    }
}
```

## 使用函数调用

也可以在其他Python脚本中导入并使用：

```python
from mock_device_callback import send_callback

# 发送回调
result = send_callback(
    panel_url="http://127.0.0.1:5050",
    pad_code="ACPXXXX",
    token="your-token-here",
    event="done",
    status="completed",
    extra_data={
        "message": "测试回调",
        "custom_field": "测试值"
    }
)

if result and result.get("ok"):
    print("回调发送成功!")
else:
    print("回调发送失败!")
```

## 鉴权说明

Panel支持两种鉴权方式：

### 1. Token鉴权

在payload中包含token字段：

```python
payload = {
    "padCode": "ACPXXXX",
    "token": "your-token-here",
    "event": "done"
}
```

### 2. Header鉴权

在HTTP请求头中包含token：

```python
headers = {
    "Content-Type": "application/json",
    "X-Webhook-Token": "your-token-here"
}
```

脚本会自动使用两种方式：如果设置了token，会同时添加到payload和header中。

## 故障排查

### 问题1: 回调发送失败，提示 "invalid token"

**原因**: token配置不匹配

**解决方案**:
- 检查Panel配置中的 `VMOS_CALLBACK_TOKEN`
- 确保脚本中的 `CALLBACK_TOKEN` 与Panel配置一致
- 如果Panel未配置token，确保脚本中 `CALLBACK_TOKEN` 为空字符串

### 问题2: 回调发送失败，提示 "unknown padCode"

**原因**: 设备ID不存在

**解决方案**:
- 检查 `PAD_CODE` 是否正确
- 在Panel中确认设备已创建
- 可以访问 `http://127.0.0.1:5050/api/devices` 查看设备列表

### 问题3: 连接失败

**原因**: Panel服务器未运行或URL配置错误

**解决方案**:
- 确认Panel服务器正在运行
- 检查 `PANEL_URL` 配置是否正确
- 尝试在浏览器中访问 `http://127.0.0.1:5050`

### 问题4: 超时错误

**原因**: 请求超时

**解决方案**:
- 检查网络连接
- 增加脚本中的 `timeout` 参数（默认10秒）

## 扩展功能

### 批量发送回调

```python
# 模拟多个设备发送回调
devices = ["ACPXXXX1", "ACPXXXX2", "ACPXXXX3"]

for device_id in devices:
    result = send_callback(
        panel_url="http://127.0.0.1:5050",
        pad_code=device_id,
        event="done",
        status="completed"
    )
    print(f"设备 {device_id}: {'成功' if result and result.get('ok') else '失败'}")
```

### 定时发送回调

```python
import time

# 每5秒发送一次回调
for i in range(10):
    result = send_callback(
        panel_url="http://127.0.0.1:5050",
        pad_code="ACPXXXX",
        event="progress",
        status="running",
        extra_data={
            "progress": i * 10,
            "message": f"进度 {i * 10}%"
        }
    )
    time.sleep(5)
```

## API端点说明

Panel提供的回调相关API：

### POST /api/trigger

接收设备回调

**请求格式**:
```json
{
  "padCode": "设备ID",
  "token": "鉴权token（可选）",
  "event": "事件名",
  "status": "状态",
  "...": "其他自定义数据"
}
```

**响应格式**:
```json
{
  "ok": true
}
```

### GET /api/trigger/next

长轮询获取回调消息（供vmos_cloud_client.py使用）

**参数**:
- `pad_code`: 设备ID
- `timeout_s`: 超时秒数

**响应格式**:
```json
{
  "ok": true,
  "payload": {
    "padCode": "设备ID",
    "event": "事件名",
    "status": "状态"
  }
}
```

## 注意事项

1. **Token安全性**: 生产环境中请妥善保管token，不要在公共代码库中暴露
2. **时间戳**: 脚本会自动填充时间戳，无需手动设置
3. **编码**: 所有文本使用UTF-8编码
4. **网络**: 确保脚本可以访问Panel服务器
5. **依赖**: 需要安装 `requests` 库: `pip install requests`

## 相关文件

- `panel/app.py`: Panel主程序，包含回调接收端点
- `panel/vmos_cloud_client.py`: 云设备客户端，包含回调发送逻辑
- `panel/data/config.json`: Panel配置文件
- `panel/data/devices.json`: 设备配置文件
