# hCaptcha求解器使用说明

## 功能概述

`hcaptcha_solver.js` 是一个AutoJS脚本，用于自动识别和解决hCaptcha验证码。它通过调用cap.guru的API进行图像识别，并根据返回的坐标自动执行滑动或点击操作。

**API参考**：http://api2.cap.guru/

**重要提示**：本脚本使用简化的API调用方式，完全按照官方文档实现，支持hcap和hcap2两种点击类型，以及纯文本和JSON两种响应格式。

## 主要功能

- 📸 **图片识别**：读取本地图片并通过API识别hCaptcha
- 🎯 **坐标提取**：从API响应中提取识别结果的坐标
- 👆 **自动操作**：根据坐标执行滑动或点击操作
- 🔧 **灵活配置**：支持多种配置选项，包括代理、滑动参数等
- 📊 **调试模式**：详细的日志输出，便于调试
- 🔄 **多格式支持**：支持hcap和hcap2两种点击类型，支持纯文本和JSON两种响应格式

## 配置说明

### 1. 基本配置

打开 `hcaptcha_solver.js`，修改以下配置：

```javascript
// API密钥（必填）
const API_KEY = "YOUR_API_KEY_HERE";
```

**获取API密钥**：
1. 访问 https://docs.cap.guru/
2. 注册账号并获取API密钥
3. 将密钥填入 `API_KEY` 变量

### 2. 滑动配置

```javascript
const SWIPE_CONFIG = {
    duration: 500,          // 滑动持续时间（毫秒）
    startOffset: 0,         // 起始偏移量（像素）
    endOffset: 0,           // 结束偏移量（像素）
    randomDelay: true,      // 是否添加随机延迟
    randomDuration: 100     // 随机持续时间范围（毫秒）
};
```

### 3. 代理配置（可选）

如果需要通过代理访问API：

```javascript
const PROXY = {
    enabled: true,
    host: "proxy.example.com",
    port: 8080,
    username: "",      // 如果需要认证
    password: ""
};
```

## 使用方法

### 方法1：基本使用（推荐）

```javascript
// 引入模块
const hCaptchaSolver = require('./hcaptcha_solver.js');

// 设置API密钥
hCaptchaSolver.setApiKey("your_api_key_here");

// 识别并自动滑动（默认使用hcap2和JSON格式）
const imagePath = "/sdcard/hcaptcha_image.png";
const textInstructions = "Please click each image containing a ladybug";
const result = hCaptchaSolver.solveHCaptcha(imagePath, textInstructions);

if (result.success) {
    console.log("识别成功！坐标：", result.coordinates);
    console.log("操作执行：", result.actionSuccess ? "成功" : "失败");
} else {
    console.error("识别失败：", result.error);
}
```

**参数说明**：
- `imagePath`: 图片文件的本地路径
- `textInstructions`: hCaptcha验证码的英文题目（如"Please click each image containing a ladybug"）
- `options`: 可选配置（见下文）

**最简单的用法**：
```javascript
// 只需要3个参数：图片路径、指令文本、API密钥
solveHCaptcha("/sdcard/image.png", "Select all bicycles");
```

### 方法2：选择点击类型

**点击类型说明**：
- `hcap`: 返回格式为 `OK|coordinate:x=44,y=32;x=143,y=11`
- `hcap2`: 返回格式为 `OK|1,2,6,9`

```javascript
// 使用hcap2类型（默认）
const result = hCaptchaSolver.solveHCaptcha("/sdcard/image.png", "Select all bicycles");

// 使用hcap类型
const result = hCaptchaSolver.solveHCaptcha("/sdcard/image.png", "Select all bicycles", {
    clickType: "hcap"
});
```

### 方法3：选择响应格式

**响应格式说明**：
- `JSON`: 返回JSON对象 `{"status":1,"request":"coordinate:x=44,y=32;x=143,y=11"}`
- `纯文本`: 返回纯文本 `OK|coordinate:x=44,y=32;x=143,y=11`

```javascript
// 使用JSON格式（默认）
const result = hCaptchaSolver.solveHCaptcha("/sdcard/image.png", "Select all bicycles", {
    useJson: true
});

// 使用纯文本格式
const result = hCaptchaSolver.solveHCaptcha("/sdcard/image.png", "Select all bicycles", {
    useJson: false
});
```

### 方法4：自定义滑动配置

```javascript
const textInstructions = "Select all images with traffic lights";
const result = hCaptchaSolver.solveHCaptcha("/sdcard/hcaptcha_image.png", textInstructions, {
    swipeConfig: {  // 自定义滑动配置
        duration: 800,
        startOffset: -50,
        endOffset: 50,
        randomDelay: true,
        randomDuration: 200
    }
});
```

### 方法5：截图并识别

```javascript
// 确保有截图权限
if (!requestScreenCapture()) {
    console.error("无法获取截图权限");
    return;
}

sleep(1000);

// 截图并识别
const textInstructions = "Select all traffic lights";
const result = hCaptchaSolver.screenshotAndSolve("/sdcard/screenshot.png", textInstructions);

if (result.success) {
    console.log("识别成功！");
}
```

## 指令文本说明

**指令文本（textInstructions）是最重要的参数**，直接使用hCaptcha验证码上显示的英文题目。

### 常见指令示例

| 指令文本 | 中文说明 |
|---------|---------|
| "Please click each image containing a ladybug" | 点击包含瓢虫的图片 |
| "Select all bicycles" | 选择所有自行车 |
| "Select all images with traffic lights" | 选择所有红绿灯的图片 |
| "Select all cars" | 选择所有汽车 |
| "Select all bridges" | 选择所有桥 |
| "Select all trains" | 选择所有火车 |
| "Select all animals" | 选择所有动物 |

**使用示例**：

```javascript
// 场景1：hCaptcha显示 "Please click each image containing a ladybug"
const result1 = hCaptchaSolver.solveHCaptcha("/sdcard/image1.png", 
    "Please click each image containing a ladybug"
);

// 场景2：hCaptcha显示 "Select all bicycles"
const result2 = hCaptchaSolver.solveHCaptcha("/sdcard/image2.png", 
    "Select all bicycles"
);

// 场景3：hCaptcha显示 "Select all traffic lights"
const result3 = hCaptchaSolver.solveHCaptcha("/sdcard/image3.png", 
    "Select all traffic lights"
);
```

**重要提示**：
- 指令文本必须完全匹配hCaptcha显示的英文题目
- 包括大小写、标点符号都要一致
- 直接复制粘贴验证码上的英文题目即可

## API响应格式

API返回的坐标数据格式可能如下：

```javascript
{
    "success": true,
    "actionSuccess": true,
    "coordinates": [
        {"x": 100, "y": 200},
        {"x": 300, "y": 400}
    ],
    "data": {
        "status": "ready",
        "solution": {
            "coordinates": [...]
        }
    }
}
```

## 配合截图助手使用

如果你已经使用了 `autojs_screenshot_helper.js`，可以这样组合使用：

```javascript
const screenshotHelper = require('./autojs_screenshot_helper.js');
const hCaptchaSolver = require('./hcaptcha_solver.js');

// 使用截图助手截图
const screenshotPath = "/sdcard/hcaptcha.png";
screenshotHelper.screenshot(screenshotPath);

// 等待截图完成
sleep(2000);

// 识别并自动滑动（传入指令文本）
const textInstructions = "Please click each image containing a ladybug";
const result = hCaptchaSolver.solveHCaptcha(screenshotPath, textInstructions);

if (result.success && result.actionSuccess) {
    toast("✓ hCaptcha识别并执行成功");
} else {
    toast("✗ 失败");
}
```

## 高级用法

### 动态修改配置

```javascript
// 修改滑动配置
hCaptchaSolver.setSwipeConfig({
    duration: 1000,
    randomDelay: false
});

// 修改代理配置
hCaptchaSolver.setProxy({
    enabled: true,
    host: "127.0.0.1",
    port: 7890
});

// 切换调试模式
hCaptchaSolver.setDebugMode(false);
```

### 批量处理

```javascript
const images = [
    { path: "/sdcard/hcaptcha_1.png", text: "Select all bicycles" },
    { path: "/sdcard/hcaptcha_2.png", text: "Select all cars" },
    { path: "/sdcard/hcaptcha_3.png", text: "Select all traffic lights" }
];

for (const item of images) {
    console.log("处理:", item.path);
    
    const result = hCaptchaSolver.solveHCaptcha(item.path, item.text);
    
    if (result.success) {
        console.log("成功！等待2秒...");
        sleep(2000);
    } else {
        console.error("失败:", result.error);
    }
}
```

### 错误处理

```javascript
try {
    const textInstructions = "Select all bicycles";
    const result = hCaptchaSolver.solveHCaptcha("/sdcard/image.png", textInstructions);
    
    if (!result.success) {
        console.error("识别失败:", result.error);
        
        // 根据错误信息判断
        if (result.error.indexOf("ERROR_KEY_DOES_NOT_EXIST") >= 0) {
            console.error("API密钥错误，请检查密钥是否正确");
        } else if (result.error.indexOf("ERROR_ZERO_BALANCE") >= 0) {
            console.error("余额不足，请充值");
        } else if (result.error.indexOf("ERROR_ZERO_CAPTCHA_FILESIZE") >= 0) {
            console.error("图片文件大小为0或文件不存在");
        } else {
            console.error("未知错误");
        }
        return;
    }
    
    if (!result.actionSuccess) {
        console.error("识别成功，但操作执行失败");
        // 可能需要重试或使用其他方式
    }
    
} catch (e) {
    console.error("发生异常:", e);
}
```

## 常见问题

### 1. API密钥错误

**问题**：提示"ERROR_KEY_DOES_NOT_EXIST"

**解决**：
- 检查API密钥是否正确填写
- 确认API密钥是否有效
- 检查网络连接是否正常

### 2. 余额不足

**问题**：提示"ERROR_ZERO_BALANCE"

**解决**：
- 检查API账户余额
- 充值后重试

### 3. 图片文件问题

**问题**：提示"ERROR_ZERO_CAPTCHA_FILESIZE"或"图片读取失败"

**解决**：
- 确认图片文件存在
- 检查图片文件大小是否正常
- 确认图片格式（推荐PNG）
- 检查文件路径是否正确

### 4. 坐标超出屏幕范围

**问题**：提示"坐标超出屏幕范围"

**解决**：
- 确认截图的图片是否包含完整的验证码区域
- 检查API返回的坐标是否是相对于图片的坐标
- 可能需要手动调整坐标偏移

### 5. 识别结果不准确

**问题**：识别成功但验证失败

**解决**：
- 确认指令文本（textInstructions）是否完全匹配hCaptcha题目
- 检查图片是否清晰完整
- 尝试使用不同的滑动配置
- 考虑使用点击操作替代滑动

### 6. 滑动操作失败

**问题**：识别成功但滑动操作失败

**解决**：
- 尝试使用点击操作替代滑动（`action: 'click'`）
- 调整滑动配置（duration、offset等）
- 检查AutoJS是否有足够的权限
- 确认屏幕亮度和触摸是否正常

## 调试技巧

1. **启用调试模式**：
   ```javascript
   hCaptchaSolver.setDebugMode(true);
   ```

2. **查看详细日志**：
   调试模式下，所有操作都会输出到控制台

3. **保存原始图片**：
   ```javascript
   const result = hCaptchaSolver.solveHCaptcha("/sdcard/test.png");
   // 原始图片保存在 /sdcard/test.png
   ```

4. **分步测试**：
   ```javascript
   // 先测试图片识别
   const textInstructions = "Select all bicycles";
   const result = hCaptchaSolver.HcaptchaSolver.solve("/sdcard/test.png", textInstructions);
   console.log("识别结果:", result);
   
   // 再测试坐标操作
   const coords = result.coordinates;
   hCaptchaSolver.SwipeHandler.swipeToCoordinates(coords);
   ```

## 注意事项

1. **API费用**：使用cap.guru API会产生费用，请注意余额
2. **速率限制**：API可能有速率限制，避免频繁调用
3. **隐私**：不要将包含敏感信息的图片上传到API
4. **权限**：确保AutoJS有截图、点击等必要权限
5. **网络**：确保设备能够访问API服务器

## 示例脚本

完整的示例脚本已包含在 `hcaptcha_solver.js` 文件中。要运行示例，请：

1. 配置API密钥
2. 取消注释 `main()` 函数中的示例代码
3. 运行脚本

```javascript
function main() {
    // ...配置检查...
    
    // 取消注释下面这行来运行示例1
    example1();
}
```

## 更新日志

### v2.0.0 (2024-01-15)
- 完全按照官方API文档实现
- 支持hcap和hcap2两种点击类型
- 支持JSON和纯文本两种响应格式
- 优化错误处理和坐标解析
- 更新文档说明新的API调用方式

### v1.0.0 (2024-01-14)
- 初始版本发布
- 支持hCaptcha图像识别
- 支持滑动和点击操作
- 支持代理配置
- 完善的错误处理

## 技术支持

- API文档：http://api2.cap.guru/
- 问题反馈：请联系开发者

## 许可证

本脚本仅供学习和研究使用，请勿用于非法用途。
