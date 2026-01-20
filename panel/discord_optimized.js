/**
 * Discord 账号自动注册脚本 - 优化版
 * 作者：Auto.js
 * 版本：2.0
 */

// ==================== 配置区域 ====================
const CONFIG = {
    // API 配置
    BASE_URL: "https://discord.manyaccs.com",
    API_TOKEN: "a3a3ffe3cab667d451b20c1bdb692f718646f6e34cc4735e",
    CONFIG_PATH: "/sdcard/autoo_config.json",
    LOG_WRAP: {
        ENABLED: true,
        MAX_LEN: 120
    },
    
    // 时间配置（毫秒）
    DELAYS: {
        LAUNCH: 13000,
        SHORT: 1000,
        MEDIUM: 1500,
        LONG: 3000,
        VERIFICATION: 10000,
        UI_ACTION: 500
    },
    
    // 查找超时配置（毫秒）
    TIMEOUTS: {
        UI_ELEMENT: 1000,
        EMAIL_API: 15000,
        SCREENSHOT: 30000,
        CHALLENGE: 1000
    },
    
    // 随机范围
    RANDOM_RANGES: {
        SHORT_SLEEP: [1000, 3500],
        LONG_SLEEP: [1500, 3000],
        VERIFICATION_SLEEP: [5000, 13000],
        CLICK_OFFSET: [-5, 5]
    },
    
    // 年龄范围
    AGE_RANGE: {
        MIN: 16,
        MAX: 35
    },
    
    // 重试配置
    RETRY: {
        MAX_EMAIL_RETRIES: 5,      // 邮箱API最大重试次数
        EMAIL_RETRY_DELAY: 3000,    // 邮箱API重试间隔（毫秒）
        MAX_CHALLENGE_SKIP: 20,    // 人机验证最大跳过次数
        MAX_TRIES: 20              // 其他操作最大尝试次数
    }
};

// ==================== 工具函数 ====================

auto.waitFor();
const screenWidth = device.width;
const screenHeight = device.height;

/**
 * 通用验证码处理函数
 * @param {string} type - 验证码类型: 'click' (点选) 或 'drag' (拖动)
 * @param {Array} coords - 百分比坐标数组
 *   - 点击类型: [[x1,y1], [x2,y2], ...] 支持多个点击点
 *   - 拖动类型: [[startX, startY], [endX, endY]] 起点和终点
 * @param {number} [duration=500] - 拖动持续时间(毫秒)，仅拖动类型有效
 */
function handleCaptcha(type, coords, duration) {
    duration = duration || 500;

    // 坐标转换：百分比 → 像素
    const convertToPixel = (percentX, percentY) => {
        return [
            percentX * screenWidth,
            percentY * screenHeight
        ];
    };

    switch (type) {
        case "click":
            // 处理多点点选
            coords.forEach((point) => {
                const [x, y] = convertToPixel(point[0], point[1]);
                click(x, y);
                sleep(300); // 点完一个等一下，避免操作太快
            });
            break;

        case "drag":
            // 处理拖动验证
            if (!coords || coords.length !== 2) {
                consoleErrorWrap("拖动类型需要传入起点和终点两个坐标");
                return;
            }
            const [startX, startY] = convertToPixel(coords[0][0], coords[0][1]);
            const [endX, endY] = convertToPixel(coords[1][0], coords[1][1]);
            gesture(duration, [startX, startY], [endX, endY]);
            break;

        default:
            consoleErrorWrap(`不支持的验证码类型: ${type}`);
    }
}

/**
 * 随机延迟
 * @param {number} min - 最小毫秒数
 * @param {number} max - 最大毫秒数
 */
function randomSleep(min, max) {
    sleep(random(min, max));
}

/**
 * 随机点击坐标
 * @param {object} bounds - 元素边界对象
 * @param {number} offsetX - X轴偏移量范围
 * @param {number} offsetY - Y轴偏移量范围
 */
function randomClick(bounds, offsetX, offsetY) {
    offsetX = offsetX || CONFIG.RANDOM_RANGES.CLICK_OFFSET;
    offsetY = offsetY || CONFIG.RANDOM_RANGES.CLICK_OFFSET;
    
    const x = bounds.centerX() + random(offsetX[0], offsetX[1]);
    const y = bounds.centerY() + random(offsetY[0], offsetY[1]);
    
    click(x, y);
    sleep(CONFIG.DELAYS.UI_ACTION);
}

/**
 * 安全查找并点击元素
 * @param {object} selector - 选择器对象
 * @param {string} errorMsg - 未找到时的错误提示
 * @returns {boolean} - 是否成功点击
 */
function safeFindAndClick(selector, errorMsg) {
    const element = selector.findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    if (element) {
        element.clickCenter();
        sleep(CONFIG.DELAYS.UI_ACTION);
        return true;
    } else {
        if (errorMsg) toastLogWrap(errorMsg);
        return false;
    }
}

/**
 * 安全查找元素并返回
 * @param {object} selector - 选择器对象
 * @param {string} errorMsg - 未找到时的错误提示
 * @returns {object|null} - 元素对象或 null
 */
function safeFindElement(selector, errorMsg) {
    const element = selector.findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    if (!element && errorMsg) {
        toastLogWrap(errorMsg);
    }
    return element;
}

function formatLogArgs(args) {
    const parts = [];
    for (let i = 0; i < args.length; i++) {
        const value = args[i];
        if (value === null || value === undefined) {
            parts.push(String(value));
        } else if (typeof value === "string") {
            parts.push(value);
        } else if (typeof value === "object") {
            if (typeof value.stack === "string") {
                parts.push(value.stack);
            } else if (typeof value.message === "string") {
                parts.push(value.message);
            } else {
                try {
                    parts.push(JSON.stringify(value));
                } catch (e) {
                    parts.push(String(value));
                }
            }
        } else {
            parts.push(String(value));
        }
    }
    return parts.join(" ");
}

function wrapLogMessage(message) {
    if (!CONFIG.LOG_WRAP || !CONFIG.LOG_WRAP.ENABLED) return String(message);
    const maxLen = Math.max(1, CONFIG.LOG_WRAP.MAX_LEN || 120);
    const text = String(message);
    if (text.length <= maxLen && text.indexOf("\n") === -1) return text;

    const lines = text.split("\n");
    const wrapped = [];
    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        if (line.length <= maxLen) {
            wrapped.push(line);
            continue;
        }
        for (let j = 0; j < line.length; j += maxLen) {
            wrapped.push(line.slice(j, j + maxLen));
        }
    }
    return wrapped.join("\n");
}

function logWrap() {
    log(wrapLogMessage(formatLogArgs(arguments)));
}

function toastLogWrap() {
    toastLog(wrapLogMessage(formatLogArgs(arguments)));
}

function consoleLogWrap() {
    console.log(wrapLogMessage(formatLogArgs(arguments)));
}

function consoleErrorWrap() {
    console.error(wrapLogMessage(formatLogArgs(arguments)));
}

// ==================== API 函数 ====================

/**
 * 发送任务完成回调
 * @param {string} padCode - 设备 padCode
 * @param {string} status - 状态：done（成功）或 failed（失败）
 * @returns {object} - 返回结果
 */
function sendTaskCallback(padCode, status) {
    const url = `${CONFIG.BASE_URL}/api/trigger`;
    const payload = {
        padCode: padCode,
        event: status,
        token: CONFIG.API_TOKEN
    };

    try {
        logWrap(`📤 发送任务回调：${status}`);
        
        const res = http.postJson(url, payload, {
            timeout: CONFIG.TIMEOUTS.EMAIL_API,
            headers: {
                "accept": "application/json",
                "Content-Type": "application/json",
                "X-Api-Token": CONFIG.API_TOKEN
            }
        });

        if (!res || res.statusCode !== 200) {
            consoleErrorWrap(`❌ 回调请求失败，状态码: ${res ? res.statusCode : "无响应"}`);
            return { ok: false, error: "request failed" };
        }

        const bodyStr = res.body.string();
        if (!bodyStr || !bodyStr.trim()) {
            consoleErrorWrap("❌ 回调响应体为空");
            return { ok: false, error: "empty response" };
        }

        const json = JSON.parse(bodyStr);
        logWrap(`✅ 回调发送成功：${JSON.stringify(json)}`);

        return json;

    } catch (e) {
        consoleErrorWrap(`❌ 回调请求异常: ${e}`);
        return { ok: false, error: String(e) };
    }
}

/**
 * 请求截图
 * @param {string} deviceId - 设备 ID
 * @returns {object} - 返回结果
 */
function requestScreenshot(deviceId) {
    const url = `${CONFIG.BASE_URL}/api/devices/${encodeURIComponent(deviceId)}/screenshot`;
    const payload = {
        save_path: "/sdcard/screenshot.png",
        return_base64: false,
        timeout_s: 30
    };

    try {
        const res = http.request(url, {
            method: "POST",
            headers: {
                "accept": "application/json",
                "Content-Type": "application/json",
                "X-Api-Token": CONFIG.API_TOKEN
            },
            body: JSON.stringify(payload)
        });

        if (!res) return { ok: false, error: "no response" };
        
        const text = res.body.string();
        toastLogWrap(`status: ${res.statusCode}`);
        toastLogWrap(`body: ${text}`);

        try {
            return JSON.parse(text);
        } catch (e) {
            return { ok: false, error: "invalid json", raw: text };
        }
    } catch (e) {
        toastLogWrap(`exception: ${e}`);
        return { ok: false, error: String(e) };
    }
}

/**
 * 获取下一个邮箱账号（带重试机制）
 * @param {string} apiToken - API Token
 * @returns {object|null} - 邮箱账号对象或 null
 */
function getNextEmailAuto(apiToken) {
    const url = `${CONFIG.BASE_URL}/api/email/next`;
    const payload = {
        provider: "auto",
        include_raw: false,
        additionalProp1: {}
    };

    for (let attempt = 1; attempt <= CONFIG.RETRY.MAX_EMAIL_RETRIES; attempt++) {
        try {
            logWrap(`📨 第 ${attempt} 次尝试获取邮箱账号...`);

            const res = http.postJson(url, payload, {
                timeout: CONFIG.TIMEOUTS.EMAIL_API,
                headers: {
                    "accept": "application/json",
                    "Content-Type": "application/json",
                    "X-Api-Token": apiToken
                }
            });

            if (!res) {
                consoleErrorWrap(`❌ 第 ${attempt} 次尝试：无响应`);
                if (attempt < CONFIG.RETRY.MAX_EMAIL_RETRIES) {
                    logWrap(`等待 ${CONFIG.RETRY.EMAIL_RETRY_DELAY / 1000} 秒后重试...`);
                    sleep(CONFIG.RETRY.EMAIL_RETRY_DELAY);
                    continue;
                }
                return null;
            }

            if (res.statusCode !== 200) {
                consoleErrorWrap(`❌ 第 ${attempt} 次尝试：HTTP 状态码 ${res.statusCode}`);
                if (attempt < CONFIG.RETRY.MAX_EMAIL_RETRIES) {
                    logWrap(`等待 ${CONFIG.RETRY.EMAIL_RETRY_DELAY / 1000} 秒后重试...`);
                    sleep(CONFIG.RETRY.EMAIL_RETRY_DELAY);
                    continue;
                }
                return null;
            }

            const bodyStr = res.body.string();
            if (!bodyStr || !bodyStr.trim()) {
                consoleErrorWrap(`❌ 第 ${attempt} 次尝试：响应体为空`);
                if (attempt < CONFIG.RETRY.MAX_EMAIL_RETRIES) {
                    logWrap(`等待 ${CONFIG.RETRY.EMAIL_RETRY_DELAY / 1000} 秒后重试...`);
                    sleep(CONFIG.RETRY.EMAIL_RETRY_DELAY);
                    continue;
                }
                return null;
            }

            const json = JSON.parse(bodyStr);

            if (!json.ok) {
                consoleErrorWrap(`❌ 第 ${attempt} 次尝试：接口返回失败`, json);
                if (attempt < CONFIG.RETRY.MAX_EMAIL_RETRIES) {
                    logWrap(`等待 ${CONFIG.RETRY.EMAIL_RETRY_DELAY / 1000} 秒后重试...`);
                    sleep(CONFIG.RETRY.EMAIL_RETRY_DELAY);
                    continue;
                }
                return null;
            }

            toastLogWrap(`✅ 获取成功：${json.email}`);

            return {
                accountId: json.account_id,
                email: json.email,
                username: json.username,
                password: json.password,
                provider: json.provider,
                providerId: json.provider_id
            };

        } catch (e) {
            consoleErrorWrap(`❌ 第 ${attempt} 次尝试：请求异常`, e);
            if (attempt < CONFIG.RETRY.MAX_EMAIL_RETRIES) {
                logWrap(`等待 ${CONFIG.RETRY.EMAIL_RETRY_DELAY / 1000} 秒后重试...`);
                sleep(CONFIG.RETRY.EMAIL_RETRY_DELAY);
                continue;
            }
            return null;
        }
    }

    consoleErrorWrap(`❌ 已尝试 ${CONFIG.RETRY.MAX_EMAIL_RETRIES} 次，均失败`);
    toast(`获取邮箱失败，已重试 ${CONFIG.RETRY.MAX_EMAIL_RETRIES} 次`);
    return null;
}

// ==================== 配置文件函数 ====================

/**
 * 读取配置文件中的 padCode
 * @param {string} configPath - 配置文件路径
 * @returns {string} - padCode
 */
function readPadCode(configPath) {
    configPath = configPath || CONFIG.CONFIG_PATH;
    
    if (!files.exists(configPath)) {
        throw new Error(`config not found: ${configPath}`);
    }
    
    const text = files.read(configPath);
    if (!text) {
        throw new Error(`config empty: ${configPath}`);
    }
    
    let payload;
    try {
        payload = JSON.parse(text);
    } catch (e) {
        throw new Error(`config json parse failed: ${e}`);
    }
    
    const padCode = payload.padCode || payload.pad_code || payload.padcode;
    if (!padCode) {
        throw new Error("padCode not found in config");
    }
    
    return String(padCode);
}

// ==================== UI 操作函数 ====================

/**
 * 滑动选择日期/月份
 * @param {string} type - 类型：day 或 month
 * @param {number} times - 滑动次数
 */
function swipeToNext(type, times) {
    times = times || 1;
    let nextText = null;
    let nextEle = null;

    if (type === "day") {
        let now = new Date();
        const today = now.getDate();
        const tomorrow = today + 1;

        const todayStr = today < 10 ? "0" + today : today.toString();
        const tomorrowStr = tomorrow < 10 ? "0" + tomorrow : tomorrow.toString();

        logWrap(`今天: ${todayStr} → 下一个: ${tomorrowStr}`);

        nextEle = className("android.widget.Button").text(tomorrowStr).findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
        if (nextEle) nextText = tomorrowStr;

    } else if (type === "month") {
        const monthNames = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"
        ];

        let now = new Date();
        const currentMonthStr = monthNames[now.getMonth()];
        const nextMonthStr = monthNames[(now.getMonth() + 1) % 12];

        logWrap(`当前月份: ${currentMonthStr} → 下一个: ${nextMonthStr}`);

        nextEle = className("android.widget.Button").text(nextMonthStr).findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
        if (nextEle) nextText = nextMonthStr;
    }

    if (!nextText || !nextEle) {
        toastLogWrap(`未找到下一个 ${type}`);
        return;
    }

    const rect = nextEle.bounds();
    const x = rect.centerX();
    const startY = rect.top + 5;
    const endY = rect.bottom - 5;

    for (let i = 0; i < times; i++) {
        swipe(x, startY, x, endY, 500);
        sleep(600);
    }

    logWrap(`已滑动 ${times} 次，到 ${type}: ${nextText}`);
}

/**
 * 在元素范围内滑动
 * @param {object} ele - 元素对象
 * @param {string} direction - 方向：up 或 down
 * @param {number} times - 滑动次数
 */
function swipeElement(ele, direction, times) {
    if (!ele) {
        toastLogWrap("元素不存在");
        return;
    }
    
    const rect = ele.bounds();
    const x = rect.centerX();

    for (let i = 0; i < times; i++) {
        if (direction === "up") {
            swipe(x, rect.bottom - 5, x, rect.top + 5, 500);
        } else if (direction === "down") {
            swipe(x, rect.top + 5, x, rect.bottom - 5, 500);
        }
        sleep(800);
    }
}

// ==================== 主要业务逻辑 ====================

/**
 * 步骤 1: 启动 Discord 并点击注册
 */
function step1_LaunchAndRegister() {
    launchPackage("com.discord");
    sleep(CONFIG.DELAYS.LAUNCH);
    
    const registerBtn = selector()
        .className("android.widget.TextView")
        .text("Register")
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (registerBtn) {
        const success = registerBtn.clickCenter();
        consoleLogWrap(`clickCenter: ${success}`);
    } else {
        toastLogWrap("未找到 Register 按钮");
    }
}

/**
 * 步骤 2: 输入邮箱
 * @param {string} email - 邮箱地址
 */
function step2_InputEmail(email) {
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    const emailInput = text("Email").className("android.widget.EditText")
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (emailInput) {
        emailInput.clickCenter();
        sleep(CONFIG.DELAYS.SHORT);
    } else {
        toastLogWrap("未找到邮箱输入框");
    }
    
    const emailLabel = selector().text("Email")
        .className("android.widget.TextView")
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (emailLabel) {
        randomClick(emailLabel.bounds());
        sleep(CONFIG.DELAYS.SHORT);
    }
    
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    // 输入邮箱
    setText(0, email);
}

/**
 * 步骤 3: 点击 Next 按钮
 */
function step3_ClickNext() {
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    safeFindAndClick(
        text("Next").className("android.widget.TextView"),
        "未找到 Next 按钮"
    );
}

/**
 * 步骤 4: 跳过 Display Name
 */
function step4_SkipDisplayName() {
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    const displayName = selector().text("Display Name")
        .clickable(false)
        .visibleToUser(true)
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (displayName) {
        const skipBtn = selector().text("Skip")
            .clickable(false)
            .visibleToUser(true)
            .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
        
        if (skipBtn) {
            randomClick(skipBtn.bounds(), [-2, 2], [-2, 2]);
        } else {
            toastLogWrap("未找到 Skip 按钮");
        }
    }
}

/**
 * 步骤 5: 输入用户名和密码
 * @param {object} account - 账号对象
 */
function step5_InputCredentials(account) {
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    const usernameLabel = selector().text("Username")
        .clickable(false)
        .visibleToUser(true)
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (usernameLabel) {
        sleep(CONFIG.DELAYS.SHORT);
        setText(0, account.username);
        sleep(CONFIG.DELAYS.SHORT);
        setText(1, account.password);
    } else {
        toastLogWrap("未找到用户名输入框");
    }
}

/**
 * 步骤 6: 点击 Next 按钮
 */
function step6_ClickNext() {
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    const nextBtn = selector().text("Next")
        .clickable(false)
        .visibleToUser(true)
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (nextBtn) {
        randomClick(nextBtn.bounds());
    } else {
        toastLogWrap("未找到 Next 按钮");
    }
}

/**
 * 步骤 7: 取消个性化邮件选项
 */
function step7_UncheckPersonalizedEmail() {
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    const checkbox = selector()
        .text("Receive personalized emails with product announcements and offers designed around how you use Discord! (Optional)")
        .clickable(false)
        .visibleToUser(true)
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (checkbox) {
        randomClick(checkbox.bounds());
    } else {
        toastLogWrap("未找到个性化邮件选项");
    }
}

/**
 * 步骤 8: 选择生日
 */
function step8_SelectBirthday() {
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    const birthDateBtn = selector()
        .clickable(true)
        .visibleToUser(true)
        .desc("Date of Birth")
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (birthDateBtn) {
        randomClick(birthDateBtn.bounds());
    } else {
        toastLogWrap("未找到生日选择按钮");
    }
    
    randomSleep(CONFIG.RANDOM_RANGES.SHORT_SLEEP[0], CONFIG.RANDOM_RANGES.SHORT_SLEEP[1]);
    
    // 选择日期
    const dayCount = random(1, 25);
    swipeToNext("day", dayCount);
    
    // 选择月份
    const monthCount = random(1, 12);
    swipeToNext("month", monthCount);
    
    // 选择年份（找到第一个可用的年份按钮并滑动 birthYear 次）
    const birthYear = random(CONFIG.AGE_RANGE.MIN, CONFIG.AGE_RANGE.MAX);
    
    let yearFound = false;
    for (let year of ["2025", "2024", "2023"]) {
        const yearBtn = className("android.widget.Button")
            .text(year)
            .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
        
        if (yearBtn) {
            swipeElement(yearBtn, "down", birthYear);
            sleep(CONFIG.DELAYS.SHORT);
            yearFound = true;
            break; // 找到后立即退出，不要在其他年份上滑动
        }
    }
    
    if (!yearFound) {
        toastLogWrap("未找到年份选择按钮");
    }
    
    randomSleep(CONFIG.RANDOM_RANGES.LONG_SLEEP[0], CONFIG.RANDOM_RANGES.LONG_SLEEP[1]);
    
    // 点击确认
    safeFindAndClick(
        id("android:id/button1").text("CONFIRM").className("android.widget.Button"),
        "未找到 CONFIRM 按钮"
    );
}

/**
 * 步骤 9: 同意服务条款
 */
function step9_AgreeToTerms() {
    randomSleep(CONFIG.RANDOM_RANGES.LONG_SLEEP[0], CONFIG.RANDOM_RANGES.LONG_SLEEP[1]);
    
    // 点击复选框
    const checkbox = desc("I have read and agree to Discord's Terms of Service and Privacy Policy.")
        .className("android.widget.CheckBox")
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (checkbox) {
        checkbox.clickCenter();
        sleep(CONFIG.DELAYS.UI_ACTION);
    } else {
        toastLogWrap("未找到服务条款复选框");
    }
    
    // 点击文本
    const termsText = selector()
        .text("I have read and agree to Discord's Terms of Service and Privacy Policy.")
        .className("android.widget.TextView")
        .packageName("com.discord")
        .selected(false)
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (termsText) {
        randomClick(termsText.bounds(), [0, 0], [0, 0]);
        sleep(CONFIG.DELAYS.SHORT);
    } else {
        toastLogWrap("未找到服务条款文本");
    }
}

/**
 * 步骤 10: 点击创建账号
 */
function step10_CreateAccount() {
    randomSleep(CONFIG.RANDOM_RANGES.LONG_SLEEP[0], CONFIG.RANDOM_RANGES.LONG_SLEEP[1]);
    
    const createBtn = selector().text("Create Account")
        .className("android.widget.TextView")
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (createBtn) {
        randomClick(createBtn.bounds());
    } else {
        toastLogWrap("未找到 Create Account 按钮");
    }
}

/**
 * 步骤 11: 点击 Confirm
 */
function step11_VerifyEmail() {
    randomSleep(CONFIG.RANDOM_RANGES.VERIFICATION_SLEEP[0], CONFIG.RANDOM_RANGES.VERIFICATION_SLEEP[1]);
    
    safeFindAndClick(
        text("Confirm").className("android.widget.TextView"),
        "未找到 Confirm 按钮"
    );
}

/**
 * 步骤 12: 处理人机验证（带题目筛选）
 * @param {string} padCode - 设备 padCode
 * @returns {boolean} - 是否找到并处理了目标验证题目
 */
function step12_HandleChallenge(padCode) {
    // 目标验证题目
    const TARGET_QUESTION = "please drag the shape half on the right to complete the shape";
    
    let found = false;
    let question = "";
    let skipCount = 0;

    for (let i = 0; i < CONFIG.RETRY.MAX_TRIES; i++) {
        logWrap(`第 ${i + 1} 次检查...`);

        const skipChallengeBtn = selector()
            .packageName("com.discord")
            .className("android.widget.Button")
            .text("Skip Challenge")
            .selected(false)
            .findOne(CONFIG.TIMEOUTS.CHALLENGE);

        if (skipChallengeBtn) {
            logWrap("找到 Skip Challenge 按钮");

            const textView = selector()
                .className("android.widget.TextView")
                .findOnce(1);

            if (textView) {
                question = textView.text();
                logWrap(`题目是：${question}`);
                
                // 检查是否为目标题目（不区分大小写）
                if (question.toLowerCase().includes(TARGET_QUESTION.toLowerCase())) {
                    logWrap(`✅ 找到目标题目：${TARGET_QUESTION}`);
                    toast(`成功找到目标题目`);
                    
                    found = true;
                    
                    // 截图
                    const result = requestScreenshot(padCode);
                    toastLogWrap(`截图结果：${JSON.stringify(result)}`);
                    
                    break;
                } else {
                    logWrap(`❌ 不是目标题目，点击 Skip Challenge 切换（第 ${skipCount + 1} 次跳过）`);
                    toast(`非目标题目，切换中...`);
                    
                    // 点击 Skip Challenge 按钮切换验证图片
                    skipChallengeBtn.clickCenter();
                    sleep(CONFIG.DELAYS.SHORT);
                    
                    skipCount++;
                    
                    if (skipCount >= CONFIG.RETRY.MAX_CHALLENGE_SKIP) {
                        logWrap(`⚠️ 已跳过 ${CONFIG.RETRY.MAX_CHALLENGE_SKIP} 次非目标题目，停止尝试`);
                        toast(`跳过次数过多，停止尝试`);
                        break;
                    }
                    
                    // 继续循环，等待新题目加载
                    sleep(2000);
                }
            } else {
                logWrap("未找到题目文本，继续重试...");
                sleep(CONFIG.DELAYS.SHORT);
            }
        } else {
            logWrap(`未找到 Skip Challenge 按钮，等待${CONFIG.DELAYS.VERIFICATION / 1000}秒后重试...`);
            sleep(CONFIG.DELAYS.VERIFICATION);
        }
    }

    if (!found) {
        toast(`失败：${CONFIG.RETRY.MAX_TRIES}次未找到目标题目`);
        logWrap(`失败：${CONFIG.RETRY.MAX_TRIES}次未找到目标题目`);
        return false;
    }
    
    return true;
}

/**
 * 步骤 13: 验证答案
 */
function step13_VerifyAnswers() {
    const verifyBtn = selector().text("Verify Answers")
        .className("android.widget.Button")
        .findOne(CONFIG.TIMEOUTS.UI_ELEMENT);
    
    if (verifyBtn) {
        randomClick(verifyBtn.bounds());
    } else {
        toastLogWrap("未找到 Verify Answers 按钮");
    }
}

// ==================== 主函数 ====================

/**
 * 主执行函数
 */
function main() {
    // 读取配置
    let padCode;
    try {
        padCode = readPadCode();
        toastLogWrap(`padCode: ${padCode}`);
    } catch (e) {
        consoleErrorWrap(`❌ 读取配置失败: ${e}`);
        toastLogWrap(`读取配置失败: ${e}`);
        exit();
    }

    try {
        // 获取邮箱账号
        const emailAccount = getNextEmailAuto(CONFIG.API_TOKEN);
        
        if (!emailAccount) {
            logWrap("⚠️ 获取邮箱失败");
            sendTaskCallback(padCode, "failed");
            exit();
        }

        logWrap(`📧 Email: ${emailAccount.email}`);
        logWrap(`👤 Username: ${emailAccount.username}`);
        logWrap(`🔐 Password: ${emailAccount.password}`);
        logWrap(`🆔 Account ID: ${emailAccount.accountId}`);
        logWrap(`🏷 Provider: ${emailAccount.provider}`);
        logWrap(`🔑 Provider ID: ${emailAccount.providerId}`);

        // 执行注册流程
        step1_LaunchAndRegister();
        step2_InputEmail(emailAccount.email);
        step3_ClickNext();
        step4_SkipDisplayName();
        step5_InputCredentials(emailAccount);
        step6_ClickNext();
        step7_UncheckPersonalizedEmail();
        step8_SelectBirthday();
        step9_AgreeToTerms();
        step10_CreateAccount();
        step11_VerifyEmail();
        
        // 处理人机验证
        const challengeFound = step12_HandleChallenge(padCode);
        if (!challengeFound) {
            toast("人机验证查找失败，脚本终止");
            sendTaskCallback(padCode, "failed");
            exit();
        }
        
        step13_VerifyAnswers();
        
        toast("✅ 注册流程完成");
        sendTaskCallback(padCode, "done");

    } catch (e) {
        consoleErrorWrap(`❌ 脚本执行异常: ${e}`);
        toastLogWrap(`错误: ${e}`);
        sendTaskCallback(padCode, "failed");
        exit();
    }
}

// ==================== 执行入口 ====================
main();
