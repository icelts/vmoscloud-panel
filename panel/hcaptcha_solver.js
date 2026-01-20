/**
 * hCaptcha图像识别与滑动脚本
 * 
 * 功能说明：
 * - 读取本地图片并通过API识别hCaptcha验证
 * - 获取识别结果的坐标
 * - 根据坐标执行滑动操作
 * 
 * 使用方法：
 * 1. 配置API密钥和参数
 * 2. 调用solveHCaptcha()函数进行识别
 * 3. 系统自动根据坐标滑动
 * 
 * API参考：http://api2.cap.guru/
 */

// ==================== 配置区域 ====================

// hCaptcha识别API地址
const API_SUBMIT_URL = "http://api2.cap.guru/in.php";  // 提交任务
const API_RESULT_URL = "http://api2.cap.guru/res.php";  // 获取结果

// API密钥（需要从https://docs.cap.guru/获取）
const API_KEY = "8e70d653ac826c3583d282246c3afd35";

// 代理配置（可选，如果API访问需要代理）
const PROXY = {
    enabled: false,
    host: "",
    port: 8080,
    username: "",
    password: ""
};

// 滑动配置
const SWIPE_CONFIG = {
    duration: 500,          // 滑动持续时间（毫秒）
    startOffset: 0,         // 起始偏移量（像素）
    endOffset: 0,           // 结束偏移量（像素）
    randomDelay: true,      // 是否添加随机延迟
    randomDuration: 100     // 随机持续时间范围（毫秒）
};

// 调试模式
const DEBUG_MODE = true;

// ==================== HTTP客户端 ====================

const HttpClient = {
    /**
     * POST表单请求
     */
    postForm: function(url, data) {
        try {
            const options = {
                url: url,
                headers: {},
                body: data,
                timeout: 60000
            };

            if (PROXY.enabled) {
                options.proxy = {
                    host: PROXY.host,
                    port: PROXY.port,
                    username: PROXY.username,
                    password: PROXY.password
                };
            }

            const response = http.post(options);
            return response;
        } catch (e) {
            logError("HTTP请求失败:", e);
            return { statusCode: -1, body: { ok: false, error: e.toString() } };
        }
    },

    /**
     * GET请求
     */
    get: function(url) {
        try {
            const options = {
                url: url,
                headers: {},
                timeout: 60000
            };

            if (PROXY.enabled) {
                options.proxy = {
                    host: PROXY.host,
                    port: PROXY.port,
                    username: PROXY.username,
                    password: PROXY.password
                };
            }

            const response = http.get(options);
            return response;
        } catch (e) {
            logError("HTTP请求失败:", e);
            return { statusCode: -1, body: { ok: false, error: e.toString() } };
        }
    }
};

// ==================== hCaptcha求解器 ====================

const HcaptchaSolver = {
    /**
     * 提交图片识别任务
     * @param {string} imagePath 本地图片路径
     * @param {string} textInstructions 指令文本（如"Please click each image containing a ladybug"）
     * @param {string} clickType 点击类型（hcap 或 hcap2）
     * @returns {object} 识别结果
     */
    submitTask: function(imagePath, textInstructions, clickType) {
        if (DEBUG_MODE) {
            logInfo("开始提交hCaptcha识别任务");
            logInfo("图片路径:", imagePath);
            logInfo("指令:", textInstructions);
            logInfo("点击类型:", clickType);
        }

        // 检查图片文件是否存在
        if (!files.exists(imagePath)) {
            logError("图片文件不存在:", imagePath);
            return { success: false, error: "图片文件不存在" };
        }

        // 读取图片并转换为base64
        let base64Image;
        try {
            const img = images.read(imagePath);
            base64Image = images.toBase64(img);
            img.recycle();
            logInfo("图片读取成功，大小:", base64Image.length, "字节");
        } catch (e) {
            logError("读取图片失败:", e);
            return { success: false, error: "读取图片失败: " + e };
        }

        // 构造表单数据
        const formData = `textinstructions=${encodeURIComponent(textInstructions)}&click=${clickType}&key=${API_KEY}&method=base64&body=${base64Image}`;

        // 发送请求
        logInfo("正在向API发送请求...");
        const response = HttpClient.postForm(API_SUBMIT_URL, formData);

        if (DEBUG_MODE) {
            logInfo("API响应状态:", response.statusCode);
            logInfo("API响应内容:", response.body.string());
        }

        // 解析响应
        const responseBody = response.body.string();
        
        // 检查结果（格式：OK|taskId 或 ERROR_xxx）
        if (responseBody.indexOf("OK|") === 0) {
            const taskId = responseBody.split("|")[1];
            logInfo("任务提交成功，任务ID:", taskId);
            return {
                success: true,
                taskId: taskId,
                data: responseBody
            };
        } else {
            logError("任务提交失败:", responseBody);
            return {
                success: false,
                error: responseBody || "未知错误"
            };
        }
    },

    /**
     * 获取任务结果
     * @param {string} taskId 任务ID
     * @param {boolean} useJson 是否使用JSON格式响应
     * @param {number} maxAttempts 最大尝试次数
     * @param {number} interval 检查间隔（毫秒）
     * @returns {object} 任务结果
     */
    getTaskResult: function(taskId, useJson, maxAttempts, interval) {
        maxAttempts = maxAttempts || 30;  // 最多30次，每次2秒，总共60秒
        interval = interval || 2000;

        logInfo("开始获取任务结果，任务ID:", taskId, "JSON格式:", useJson);

        for (let attempt = 1; attempt <= maxAttempts; attempt++) {
            const url = `${API_RESULT_URL}?key=${API_KEY}&action=get&id=${taskId}&json=${useJson ? 1 : 0}`;
            
            logInfo(`检查任务状态 (尝试 ${attempt}/${maxAttempts})...`);

            const response = HttpClient.get(url);
            const responseBody = response.body.string();

            if (DEBUG_MODE) {
                logInfo("任务状态:", responseBody);
            }

            // 解析响应
            let result;
            try {
                // 尝试解析为JSON
                result = JSON.parse(responseBody);
                logInfo("JSON响应:", result);
                
                if (result.status === 1) {
                    // 任务完成
                    const request = result.request;
                    
                    let coordinates = [];
                    
                    // 格式1: coordinate:x=44,y=32;x=143,y=11
                    if (request.indexOf("coordinate:") === 0) {
                        const coordsStr = request.substring(11); // 去掉 "coordinate:"
                        const coords = coordsStr.split(";");
                        
                        for (let i = 0; i < coords.length; i++) {
                            const coord = coords[i];
                            if (coord.indexOf("x=") === 0) {
                                const parts = coord.split(",");
                                coordinates.push({
                                    x: parseInt(parts[0].substring(2)),  // 去掉 "x="
                                    y: parseInt(parts[1])  // 去掉 "y="
                                });
                            }
                        }
                    }
                    // 格式2: OK|1,2,6,9
                    else if (/^\d+(,\d+)+$/.test(request)) {
                        const coords = request.split(",");
                        for (let i = 0; i < coords.length; i += 2) {
                            if (i + 1 < coords.length) {
                                coordinates.push({
                                    x: parseInt(coords[i]),
                                    y: parseInt(coords[i + 1])
                                });
                            }
                        }
                    }
                    
                    logInfo("任务完成！坐标数量:", coordinates.length);
                    logInfo("坐标数据:", JSON.stringify(coordinates));
                    
                    return {
                        success: true,
                        coordinates: coordinates,
                        data: result,
                        rawRequest: request
                    };
                } else {
                    // 任务失败或处理中
                    if (result.status === 0 && result.request === "CAPCHA_NOT_READY") {
                        logInfo("任务处理中，等待", interval, "ms...");
                    } else {
                        logError("任务失败:", result);
                        return {
                            success: false,
                            error: result.request || "任务失败"
                        };
                    }
                }
            } catch (e) {
                // JSON解析失败，尝试解析纯文本
                logInfo("JSON解析失败，尝试纯文本解析:", responseBody);
                
                // 纯文本格式：OK|coordinate:x=44,y=32;x=143,y=11
                if (responseBody.indexOf("OK|coordinate:") === 0) {
                    const coordsStr = responseBody.substring(14); // 去掉 "OK|coordinate:"
                    const coords = coordsStr.split(";");
                    
                    const coordinates = [];
                    for (let i = 0; i < coords.length; i++) {
                        const coord = coords[i];
                        if (coord.indexOf("x=") === 0) {
                            const parts = coord.split(",");
                            coordinates.push({
                                x: parseInt(parts[0].substring(2)),  // 去掉 "x="
                                y: parseInt(parts[1])  // 去掉 "y="
                            });
                        }
                    }
                    
                    logInfo("任务完成！坐标数量:", coordinates.length);
                    logInfo("坐标数据:", JSON.stringify(coordinates));
                    
                    return {
                        success: true,
                        coordinates: coordinates,
                        data: responseBody
                    };
                }
                // 纯文本格式：OK|1,2,6,9
                else if (responseBody.indexOf("OK|") === 0) {
                    const coordinatesData = responseBody.split("|")[1];
                    const coords = coordinatesData.split(",");
                    
                    const coordinates = [];
                    for (let i = 0; i < coords.length; i += 2) {
                        if (i + 1 < coords.length) {
                            coordinates.push({
                                x: parseInt(coords[i]),
                                y: parseInt(coords[i + 1])
                            });
                        }
                    }
                    
                    logInfo("任务完成！坐标数量:", coordinates.length);
                    logInfo("坐标数据:", JSON.stringify(coordinates));
                    
                    return {
                        success: true,
                        coordinates: coordinates,
                        data: responseBody
                    };
                }
                // 错误响应
                else if (responseBody.indexOf("ERROR") === 0) {
                    logError("任务失败:", responseBody);
                    return {
                        success: false,
                        error: responseBody
                    };
                }
                // 处理中
                else if (responseBody === "CAPCHA_NOT_READY") {
                    logInfo("任务处理中，等待", interval, "ms...");
                }
                // 未知的响应
                else {
                    logError("未知响应:", responseBody);
                    return {
                        success: false,
                        error: "未知响应: " + responseBody
                    };
                }
            }

            // 还在处理中
            if (attempt < maxAttempts) {
                logInfo(`等待 ${interval}ms 后再次检查...`);
                sleep(interval);
            }
        }

        logError("获取任务结果超时");
        return {
            success: false,
            error: "获取任务结果超时"
        };
    },

    /**
     * 完整的求解流程
     * @param {string} imagePath 图片路径
     * @param {string} textInstructions 指令文本
     * @param {string} clickType 点击类型（hcap 或 hcap2）
     * @param {boolean} useJson 是否使用JSON格式响应
     * @returns {object} 求解结果
     */
    solve: function(imagePath, textInstructions, clickType, useJson) {
        logInfo("========================================");
        logInfo("开始hCaptcha识别流程");
        logInfo("========================================");

        // 提交任务
        const submitResult = this.submitTask(imagePath, textInstructions, clickType);
        if (!submitResult.success) {
            logError("提交任务失败:", submitResult.error);
            return submitResult;
        }

        // 获取结果
        const result = this.getTaskResult(submitResult.taskId, useJson);
        if (!result.success) {
            logError("获取结果失败:", result.error);
            return result;
        }

        logInfo("识别成功！");
        return result;
    }
};

// ==================== 滑动操作 ====================

const SwipeHandler = {
    /**
     * 根据坐标执行滑动
     * @param {Array} coordinates 坐标数组 [{x, y}, ...]
     * @param {object} config 滑动配置
     * @returns {boolean} 是否成功
     */
    swipeToCoordinates: function(coordinates, config) {
        config = config || SWIPE_CONFIG;

        if (!coordinates || coordinates.length === 0) {
            logError("无效的坐标数据");
            return false;
        }

        logInfo("开始滑动操作，坐标数量:", coordinates.length);

        // 获取屏幕尺寸
        const width = device.width;
        const height = device.height;
        logInfo("屏幕尺寸:", width, "x", height);

        let successCount = 0;

        for (let i = 0; i < coordinates.length; i++) {
            const coord = coordinates[i];
            
            // 验证坐标
            if (typeof coord.x !== 'number' || typeof coord.y !== 'number') {
                logError(`无效坐标 [${i}]:`, coord);
                continue;
            }

            // 检查坐标是否在屏幕范围内
            if (coord.x < 0 || coord.x > width || coord.y < 0 || coord.y > height) {
                logError(`坐标 [${i}] 超出屏幕范围:`, coord);
                continue;
            }

            try {
                // 计算滑动参数
                const startX = coord.x;
                const startY = coord.y - 100 + config.startOffset;  // 从上方开始
                const endX = coord.x;
                const endY = coord.y + 100 + config.endOffset;      // 滑动到下方

                // 计算持续时间（添加随机性）
                let duration = config.duration;
                if (config.randomDelay) {
                    duration += Math.random() * config.randomDuration - config.randomDuration / 2;
                }

                logInfo(`滑动 [${i + 1}/${coordinates.length}]:`, 
                       `(${Math.round(startX)}, ${Math.round(startY)}) -> (${Math.round(endX)}, ${Math.round(endY)})`,
                       `持续时间: ${Math.round(duration)}ms`);

                // 执行滑动
                swipe(startX, startY, endX, endY, Math.round(duration));
                
                // 短暂延迟
                sleep(200 + Math.random() * 100);
                
                successCount++;
                logInfo(`滑动 [${i + 1}] 完成`);
            } catch (e) {
                logError(`滑动 [${i + 1}] 失败:`, e);
            }
        }

        logInfo(`滑动操作完成，成功: ${successCount}/${coordinates.length}`);
        return successCount > 0;
    },

    /**
     * 点击多个坐标（替代滑动）
     * @param {Array} coordinates 坐标数组 [{x, y}, ...]
     * @param {number} clickDelay 点击间隔（毫秒）
     * @returns {boolean} 是否成功
     */
    clickCoordinates: function(coordinates, clickDelay) {
        clickDelay = clickDelay || 300;

        if (!coordinates || coordinates.length === 0) {
            logError("无效的坐标数据");
            return false;
        }

        logInfo("开始点击操作，坐标数量:", coordinates.length);

        // 获取屏幕尺寸
        const width = device.width;
        const height = device.height;

        let successCount = 0;

        for (let i = 0; i < coordinates.length; i++) {
            const coord = coordinates[i];
            
            // 验证坐标
            if (typeof coord.x !== 'number' || typeof coord.y !== 'number') {
                logError(`无效坐标 [${i}]:`, coord);
                continue;
            }

            // 检查坐标是否在屏幕范围内
            if (coord.x < 0 || coord.x > width || coord.y < 0 || coord.y > height) {
                logError(`坐标 [${i}] 超出屏幕范围:`, coord);
                continue;
            }

            try {
                logInfo(`点击 [${i + 1}/${coordinates.length}]: (${Math.round(coord.x)}, ${Math.round(coord.y)})`);
                
                // 执行点击
                click(coord.x, coord.y);
                
                // 延迟
                sleep(clickDelay + Math.random() * 100);
                
                successCount++;
            } catch (e) {
                logError(`点击 [${i + 1}] 失败:`, e);
            }
        }

        logInfo(`点击操作完成，成功: ${successCount}/${coordinates.length}`);
        return successCount > 0;
    }
};

// ==================== 主函数 ====================

/**
 * 求解hCaptcha并执行滑动
 * @param {string} imagePath 图片路径
 * @param {string} textInstructions 指令文本（如"Please click each image containing a ladybug"）
 * @param {object} options 选项
 * @returns {object} 结果对象
 */
function solveHCaptcha(imagePath, textInstructions, options) {
    options = options || {};

    // 点击类型：hcap 返回 coordinate:x=44,y=32;x=143,y=11
    //          hcap2 返回 OK|1,2,6,9
    const clickType = options.clickType || "hcap2";
    const useJson = options.useJson !== undefined ? options.useJson : true;

    // 求解
    const result = HcaptchaSolver.solve(imagePath, textInstructions, clickType, useJson);
    if (!result.success) {
        return result;
    }

    // 获取坐标
    const coordinates = result.coordinates;
    
    if (!coordinates || coordinates.length === 0) {
        logError("未从解决方案中找到坐标数据");
        return {
            success: false,
            error: "未找到坐标数据"
        };
    }

    logInfo("提取到坐标:", JSON.stringify(coordinates));

    // 执行操作
    if (options.action === 'click') {
        const swipeSuccess = SwipeHandler.clickCoordinates(coordinates, options.clickDelay);
        return {
            success: true,
            actionSuccess: swipeSuccess,
            coordinates: coordinates,
            data: result
        };
    } else {
        // 默认使用滑动
        const swipeSuccess = SwipeHandler.swipeToCoordinates(coordinates, options.swipeConfig);
        return {
            success: true,
            actionSuccess: swipeSuccess,
            coordinates: coordinates,
            data: result
        };
    }
}

// ==================== 辅助函数 ====================

/**
 * 记录信息
 */
function logInfo() {
    const message = Array.prototype.slice.call(arguments).join(' ');
    console.log("[INFO] " + message);
    if (DEBUG_MODE) {
        toast(message);
    }
}

/**
 * 记录错误
 */
function logError() {
    const message = Array.prototype.slice.call(arguments).join(' ');
    console.error("[ERROR] " + message);
    toast("错误: " + message);
}

/**
 * 截图并求解
 * @param {string} screenshotPath 截图保存路径
 * @param {string} textInstructions 指令文本
 * @param {object} options 选项
 * @returns {object} 结果对象
 */
function screenshotAndSolve(screenshotPath, textInstructions, options) {
    screenshotPath = screenshotPath || `/sdcard/hcaptcha_${Date.now()}.png`;

    logInfo("开始截图...");
    
    // 截图
    if (!captureScreen(screenshotPath)) {
        logError("截图失败");
        return { success: false, error: "截图失败" };
    }

    logInfo("截图成功:", screenshotPath);

    // 求解
    return solveHCaptcha(screenshotPath, textInstructions, options);
}

// ==================== 导出模块 ====================

module.exports = {
    solveHCaptcha: solveHCaptcha,
    screenshotAndSolve: screenshotAndSolve,
    HcaptchaSolver: HcaptchaSolver,
    SwipeHandler: SwipeHandler,
    setApiKey: function(key) {
        API_KEY = key || "";
        logInfo("API密钥已更新");
    },
    setProxy: function(proxyConfig) {
        if (proxyConfig && typeof proxyConfig === 'object') {
            Object.assign(PROXY, proxyConfig);
            logInfo("代理配置已更新:", PROXY.enabled ? "已启用" : "已禁用");
        }
    },
    setSwipeConfig: function(config) {
        if (config && typeof config === 'object') {
            Object.assign(SWIPE_CONFIG, config);
            logInfo("滑动配置已更新");
        }
    },
    setDebugMode: function(enabled) {
        DEBUG_MODE = !!enabled;
        logInfo("调试模式:", DEBUG_MODE ? "已启用" : "已禁用");
    }
};

// ==================== 示例代码 ====================

/**
 * 示例1：基本使用 - 读取本地图片并求解
 */
function example1() {
    logInfo("========================================");
    logInfo("示例1：基本使用");
    logInfo("========================================");

    const imagePath = "/sdcard/hcaptcha_image.png";
    const textInstructions = "Please click each image containing a ladybug";
    
    // 使用默认参数：hcap2点击类型，JSON响应格式
    const result = solveHCaptcha(imagePath, textInstructions);

    if (result.success) {
        logInfo("hCaptcha求解成功！");
        logInfo("坐标数量:", result.coordinates.length);
        toast("✓ 识别成功");
    } else {
        logError("hCaptcha求解失败:", result.error);
        toast("✗ 识别失败");
    }
}

/**
 * 示例1a：使用hcap点击类型
 */
function example1a() {
    logInfo("========================================");
    logInfo("示例1a：使用hcap点击类型");
    logInfo("========================================");

    const imagePath = "/sdcard/hcaptcha_image.png";
    const textInstructions = "Please click each image containing a ladybug";
    
    // 使用hcap点击类型，返回格式：coordinate:x=44,y=32;x=143,y=11
    const result = solveHCaptcha(imagePath, textInstructions, {
        clickType: "hcap",
        useJson: true
    });

    if (result.success) {
        logInfo("hCaptcha求解成功！");
        logInfo("原始请求:", result.data.rawRequest);
        logInfo("坐标数量:", result.coordinates.length);
        toast("✓ 识别成功");
    } else {
        logError("hCaptcha求解失败:", result.error);
        toast("✗ 识别失败");
    }
}

/**
 * 示例1b：使用纯文本响应格式
 */
function example1b() {
    logInfo("========================================");
    logInfo("示例1b：使用纯文本响应格式");
    logInfo("========================================");

    const imagePath = "/sdcard/hcaptcha_image.png";
    const textInstructions = "Please click each image containing a ladybug";
    
    // 使用纯文本响应格式，不使用JSON
    const result = solveHCaptcha(imagePath, textInstructions, {
        useJson: false
    });

    if (result.success) {
        logInfo("hCaptcha求解成功！");
        logInfo("原始数据:", result.data);
        logInfo("坐标数量:", result.coordinates.length);
        toast("✓ 识别成功");
    } else {
        logError("hCaptcha求解失败:", result.error);
        toast("✗ 识别失败");
    }
}

/**
 * 示例2：使用点击而不是滑动
 */
function example2() {
    logInfo("========================================");
    logInfo("示例2：使用点击操作");
    logInfo("========================================");

    const imagePath = "/sdcard/hcaptcha_image.png";
    const textInstructions = "Select all bicycles";
    const result = solveHCaptcha(imagePath, textInstructions, {
        action: 'click',
        clickDelay: 500
    });

    if (result.success) {
        logInfo("hCaptcha求解成功！");
        logInfo("执行操作:", result.actionSuccess ? "成功" : "失败");
        toast("✓ 完成");
    } else {
        logError("hCaptcha求解失败:", result.error);
        toast("✗ 失败");
    }
}

/**
 * 示例3：截图并求解
 */
function example3() {
    logInfo("========================================");
    logInfo("示例3：截图并求解");
    logInfo("========================================");

    // 确保AutoJS有截图权限
    if (!requestScreenCapture()) {
        logError("无法获取截图权限");
        return;
    }

    sleep(1000);

    const textInstructions = "Select all traffic lights";
    const result = screenshotAndSolve("/sdcard/screenshot_hcaptcha.png", textInstructions);

    if (result.success) {
        logInfo("hCaptcha求解成功！");
        toast("✓ 完成");
    } else {
        logError("hCaptcha求解失败:", result.error);
        toast("✗ 失败");
    }
}

/**
 * 示例4：自定义配置
 */
function example4() {
    logInfo("========================================");
    logInfo("示例4：自定义配置");
    logInfo("========================================");

    // 设置自定义滑动配置
    setSwipeConfig({
        duration: 800,
        startOffset: -50,
        endOffset: 50,
        randomDelay: true,
        randomDuration: 200
    });

    // 设置API密钥
    setApiKey("YOUR_API_KEY");

    const imagePath = "/sdcard/hcaptcha_image.png";
    const textInstructions = "Select all images with traffic lights";
    const result = solveHCaptcha(imagePath, textInstructions, {
        swipeConfig: {
            duration: 600,
            randomDelay: false
        }
    });

    if (result.success) {
        logInfo("hCaptcha求解成功！");
        toast("✓ 完成");
    } else {
        logError("hCaptcha求解失败:", result.error);
        toast("✗ 失败");
    }
}

// ==================== 主程序入口 ====================

/**
 * 主程序
 */
function main() {
    logInfo("========================================");
    logInfo("hCaptcha求解器脚本");
    logInfo("========================================");
    logInfo("提交API:", API_SUBMIT_URL);
    logInfo("结果API:", API_RESULT_URL);
    logInfo("调试模式:", DEBUG_MODE);
    logInfo("========================================");

    // 检查API密钥
    if (API_KEY === "YOUR_API_KEY_HERE") {
        logError("请先配置API_KEY！");
        logError("访问 https://docs.cap.guru/ 获取API密钥");
        return;
    }

    // 运行示例（取消注释以运行）
    // example1();  // 基本使用
    // example2();  // 点击操作
    // example3();  // 截图并求解
    // example4();  // 自定义配置

    logInfo("\n请取消注释main()函数中的示例代码以运行");
    logInfo("或者直接调用 solveHCaptcha() 函数");
}

// 如果直接运行此脚本，执行main()
if (!context) {
    main();
}
