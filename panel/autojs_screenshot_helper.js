/**
 * Auto.js截图助手 - 通过Panel API执行ADB截图
 * 
 * 功能说明：
 * - 解决Auto.js在Android 13+上无法直接截图的问题
 * - 通过Panel的REST API调用VMOS的ADB命令
 * - 支持截图保存到设备或返回base64编码
 * 
 * 使用方法：
 * 1. 修改下面的配置参数
 * 2. 在Auto.js中运行此脚本
 * 3. 调用screenshot()或screenshotToBase64()函数
 */

// ==================== 配置区域 ====================

// Panel服务器地址
const PANEL_URL = "http://127.0.0.1:5050";

// 设备ID（在Panel中配置的设备ID）
const DEVICE_ID = "ACPXXXX";  // 修改为你的设备ID

// Panel登录凭证
const PANEL_USERNAME = "admin";  // Panel用户名
const PANEL_PASSWORD = "admin";  // Panel密码

// 是否启用自动登录
const AUTO_LOGIN = true;

// Session Cookie（如果AUTO_LOGIN=false，需要手动设置）
let SESSION_COOKIE = "";
// X-Api-Token for the panel API.
let API_TOKEN = "YOUR_API_TOKEN_HERE";

// ==================== 代码区域 ====================

/**
 * HTTP请求助手
 */
const HttpClient = {
    /**
     * POST JSON请求
     */
    postJson: function(url, data, headers) {
        try {
            const response = http.postJson({
                url: url,
                headers: headers || {},
                body: data || {}
            });
            return response;
        } catch (e) {
            console.error("HTTP请求失败:", e);
            return { body: { ok: false, error: e.toString() } };
        }
    },

    /**
     * POST表单请求
     */
    postForm: function(url, data, headers) {
        try {
            const response = http.post({
                url: url,
                headers: headers || {},
                body: data || ""
            });
            return response;
        } catch (e) {
            console.error("HTTP请求失败:", e);
            return { body: { ok: false, error: e.toString() } };
        }
    }
};

/**
 * Panel API客户端
 */
const PanelClient = function(panelUrl, deviceId) {
    this.panelUrl = panelUrl;
    this.deviceId = deviceId;

    /**
     * 登录Panel
     */
    this.login = function(username, password) {
        console.log("正在登录Panel...");
        
        const url = `${this.panelUrl}/login`;
        const formData = `username=${username}&password=${password}`;
        
        const response = HttpClient.postForm(url, formData, {
            "Content-Type": "application/x-www-form-urlencoded"
        });

        // 从响应中提取session cookie
        const setCookieHeader = response.headers["Set-Cookie"] || response.headers["set-cookie"];
        if (setCookieHeader) {
            const sessionMatch = setCookieHeader.match(/session=([^;]+)/);
            if (sessionMatch) {
                SESSION_COOKIE = sessionMatch[1];
                console.log("登录成功，session:", SESSION_COOKIE.substring(0, 10) + "...");
                return true;
            }
        }

        console.error("登录失败，未找到session cookie");
        return false;
    };

    /**
     * 截图到设备
     * @param {string} savePath 保存路径
     * @param {number} timeout 超时时间（秒）
     * @returns {object} 结果对象
     */
    this.screenshot = function(savePath, timeout) {
        savePath = savePath || "/sdcard/screenshot.png";
        timeout = timeout || 30;

        const url = `${this.panelUrl}/api/devices/${this.deviceId}/screenshot`;
        const data = {
            save_path: savePath,
            return_base64: false,
            timeout_s: timeout
        };

        console.log(`正在截图到: ${savePath}`);
        const response = HttpClient.postJson(url, data, {
            "Content-Type": "application/json",
            "X-Api-Token": API_TOKEN
        });

        if (response.body && response.body.ok) {
            console.log("截图成功:", response.body);
            return {
                success: true,
                data: response.body
            };
        } else {
            console.error("截图失败:", response.body);
            return {
                success: false,
                error: response.body ? response.body.error : "未知错误"
            };
        }
    };

    /**
     * 截图并返回base64
     * @param {number} timeout 超时时间（秒）
     * @returns {object} 结果对象
     */
    this.screenshotToBase64 = function(timeout) {
        timeout = timeout || 30;

        const url = `${this.panelUrl}/api/devices/${this.deviceId}/screenshot`;
        const data = {
            return_base64: true,
            timeout_s: timeout
        };

        console.log("正在截图并返回base64...");
        const response = HttpClient.postJson(url, data, {
            "Content-Type": "application/json",
            "X-Api-Token": API_TOKEN
        });

        if (response.body && response.body.ok && response.body.base64) {
            console.log("截图成功");
            return {
                success: true,
                base64: response.body.base64,
                data: response.body
            };
        } else {
            console.error("截图失败:", response.body);
            return {
                success: false,
                error: response.body ? response.body.error : "未知错误"
            };
        }
    };
};

// ==================== 全局函数 ====================

let panelClient = null;

/**
 * 初始化Panel客户端
 */
function initPanelClient() {
    if (panelClient) {
        return true;
    }

    console.log("初始化Panel客户端...");
    panelClient = new PanelClient(PANEL_URL, DEVICE_ID);
    if (!API_TOKEN) {
        console.error("API_TOKEN required");
        return false;
    }
    return true;

    // 如果需要自动登录
    if (AUTO_LOGIN && !SESSION_COOKIE) {
        const success = panelClient.login(PANEL_USERNAME, PANEL_PASSWORD);
        if (!success) {
            console.error("自动登录失败");
            return false;
        }
    }

    // 检查session
    if (!SESSION_COOKIE) {
        console.error("未设置SESSION_COOKIE");
        return false;
    }

    console.log("Panel客户端初始化成功");
    return true;
}

/**
 * 截图到设备（全局函数）
 * @param {string} savePath 保存路径（可选）
 * @returns {boolean} 是否成功
 */
function screenshot(savePath) {
    if (!initPanelClient()) {
        return false;
    }

    const result = panelClient.screenshot(savePath);
    return result.success;
}

/**
 * 截图并返回base64（全局函数）
 * @returns {string|null} base64编码的截图，失败返回null
 */
function screenshotToBase64() {
    if (!initPanelClient()) {
        return null;
    }

    const result = panelClient.screenshotToBase64();
    return result.success ? result.base64 : null;
}

/**
 * 截图并保存为图片（全局函数）
 * @param {string} savePath 保存路径
 * @returns {boolean} 是否成功
 */
function screenshotAndSave(savePath) {
    if (!initPanelClient()) {
        return false;
    }

    savePath = savePath || "/sdcard/screenshot_from_api.png";

    // 先截图到设备
    const tempPath = "/sdcard/screenshot_temp.png";
    const result = panelClient.screenshot(tempPath);

    if (!result.success) {
        return false;
    }

    // 读取临时文件
    try {
        const img = images.read(tempPath);
        
        // 保存到目标路径
        images.save(img, savePath);
        img.recycle();
        
        console.log(`截图已保存到: ${savePath}`);
        return true;
    } catch (e) {
        console.error("读取或保存截图失败:", e);
        return false;
    }
}

/**
 * 截图并显示（全局函数）
 * @returns {boolean} 是否成功
 */
function screenshotAndShow() {
    if (!initPanelClient()) {
        return false;
    }

    // 获取base64
    const base64 = screenshotToBase64();
    if (!base64) {
        return false;
    }

    try {
        // 转换为图片对象
        const img = images.fromBase64(base64);
        
        // 显示图片
        images.show(img);
        
        // 保存到临时文件
        const tempPath = `/sdcard/screenshot_${Date.now()}.png`;
        images.save(img, tempPath);
        
        console.log(`截图已显示并保存到: ${tempPath}`);
        
        // 10秒后自动关闭
        setTimeout(function() {
            img.recycle();
            console.log("图片预览已关闭");
        }, 10000);
        
        return true;
    } catch (e) {
        console.error("显示截图失败:", e);
        return false;
    }
}

/**
 * 带重试的截图（全局函数）
 * @param {string} savePath 保存路径
 * @param {number} maxRetries 最大重试次数
 * @param {number} retryDelay 重试延迟（毫秒）
 * @returns {boolean} 是否成功
 */
function screenshotWithRetry(savePath, maxRetries, retryDelay) {
    savePath = savePath || "/sdcard/screenshot.png";
    maxRetries = maxRetries || 3;
    retryDelay = retryDelay || 1000;

    if (!initPanelClient()) {
        return false;
    }

    console.log(`开始截图（最大重试${maxRetries}次）`);

    for (let i = 0; i < maxRetries; i++) {
        const result = panelClient.screenshot(savePath);

        if (result.success) {
            console.log(`截图成功 (尝试 ${i + 1}/${maxRetries})`);
            return true;
        }

        console.error(`截图失败 (尝试 ${i + 1}/${maxRetries}):`, result.error);

        // 如果不是最后一次，等待后重试
        if (i < maxRetries - 1) {
            console.log(`等待 ${retryDelay}ms 后重试...`);
            sleep(retryDelay);
        }
    }

    console.error(`截图失败，已达到最大重试次数`);
    return false;
}

// ==================== 导出模块 ====================

module.exports = {
    PanelClient: PanelClient,
    screenshot: screenshot,
    screenshotToBase64: screenshotToBase64,
    screenshotAndSave: screenshotAndSave,
    screenshotAndShow: screenshotAndShow,
    screenshotWithRetry: screenshotWithRetry,
    setApiToken: function(token) {
        API_TOKEN = token || "";
        console.log("API token updated.");
    }
};

// ==================== 测试代码 ====================

/**
 * 运行测试
 */
function runTest() {
    console.log("========================================");
    console.log("Auto.js截图助手 - 测试模式");
    console.log("========================================");

    // 测试1：截图到设备
    console.log("\n测试1：截图到设备");
    if (screenshot("/sdcard/test_screenshot.png")) {
        toast("✓ 测试1通过");
    } else {
        toast("✗ 测试1失败");
    }

    sleep(2000);

    // 测试2：截图并获取base64
    console.log("\n测试2：截图并获取base64");
    const base64 = screenshotToBase64();
    if (base64) {
        console.log("Base64长度:", base64.length);
        toast("✓ 测试2通过");
    } else {
        toast("✗ 测试2失败");
    }

    sleep(2000);

    // 测试3：截图并显示
    console.log("\n测试3：截图并显示");
    if (screenshotAndShow()) {
        // 等待用户查看
        sleep(10000);
        toast("✓ 测试3通过");
    } else {
        toast("✗ 测试3失败");
    }

    sleep(2000);

    // 测试4：带重试的截图
    console.log("\n测试4：带重试的截图");
    if (screenshotWithRetry("/sdcard/retry_screenshot.png", 3, 1000)) {
        toast("✓ 测试4通过");
    } else {
        toast("✗ 测试4失败");
    }

    console.log("\n========================================");
    console.log("测试完成");
    console.log("========================================");
}

// 如果直接运行此脚本，执行测试
if (!context) {
    runTest();
}
