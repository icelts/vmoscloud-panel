/**
 * 从 manyaccs 接口获取下一个邮箱账号
 * @param {string} token - anymessage 的 token
 * @returns {object|null} - 成功返回账号对象，失败返回 null
 */
/**
 * 获取下一个邮箱账号（auto provider）
 * @param {string} apiToken - X-Api-Token
 * @returns {object|null}
 */
const BASE_URL = "https://discord.manyaccs.com";
const API_TOKEN = "a3a3ffe3cab667d451b20c1bdb692f718646f6e34cc4735e";

function requestScreenshot(deviceId) {
  var url = BASE_URL + "/api/devices/" + encodeURIComponent(deviceId) + "/screenshot";
  var payload = {
    save_path: "/sdcard/screenshot.png",
    return_base64: false,
    timeout_s: 30
  };

  try {
    var res = http.request(url, {
      method: "POST",
      headers: {
        "accept": "application/json",
        "Content-Type": "application/json",
        "X-Api-Token": API_TOKEN
      },
      body: JSON.stringify(payload)
    });

    if (!res) return { ok: false, error: "no response" };
    var text = res.body.string();
    toastLog("status: " + res.statusCode);
    toastLog("body: " + text);

    try { return JSON.parse(text); }
    catch (e) { return { ok: false, error: "invalid json", raw: text }; }
  } catch (e) {
    toastLog("exception: " + e);
    return { ok: false, error: String(e) };
  }
}
function getNextEmailAuto(apiToken) {
    var url = "https://discord.manyaccs.com/api/email/next";

    var payload = {
        provider: "auto",
        include_raw: false,
        additionalProp1: {}
    };

    try {
        toastLog("📨 请求邮箱账号中...");

        var res = http.postJson(url, payload, {
            timeout: 15000,
            headers: {
                "accept": "application/json",
                "Content-Type": "application/json",
                "X-Api-Token": apiToken
            }
        });

        if (!res || res.statusCode !== 200) {
            console.error("❌ HTTP 请求失败，状态码:", res ? res.statusCode : "无响应");
            return null;
        }

        var bodyStr = res.body.string();
        if (!bodyStr || !bodyStr.trim()) {
            console.error("❌ 响应体为空");
            return null;
        }

        var json = JSON.parse(bodyStr);

        if (!json.ok) {
            console.error("❌ 接口返回失败:", json);
            return null;
        }

        toastLog("✅ 获取成功：" + json.email);

        return {
            accountId: json.account_id,
            email: json.email,
            username: json.username,
            password: json.password,
            provider: json.provider,
            providerId: json.provider_id
        };

    } catch (e) {
        console.error("❌ 请求异常:", e);
        return null;
    }
}

// Auto.js: 读取 /sdcard/autoo_config.json 里的 padCode（用 toastLog 输出）
function readPadCode(configPath) {
    configPath = configPath || "/sdcard/autoo_config.json";
    if (!files.exists(configPath)) {
        throw new Error("config not found: " + configPath);
    }
    const text = files.read(configPath);
    if (!text) {
        throw new Error("config empty: " + configPath);
    }
    let payload;
    try {
        payload = JSON.parse(text);
    } catch (e) {
        throw new Error("config json parse failed: " + e);
    }
    const padCode = payload.padCode || payload.pad_code || payload.padcode;
    if (!padCode) {
        throw new Error("padCode not found in config");
    }
    return String(padCode);
}

// 使用示例
try {
    const padCode = readPadCode();
    toastLog("padCode: " + padCode);
} catch (e) {
    toastLog(String(e));
}
readPadCode();
launchPackage("com.discord");
sleep(13000);
var uiObject = selector().className("android.widget.TextView").text("Register").findOne(1000);
if (uiObject) {

  var success = uiObject.clickCenter();
  console.log("clickCenter:" + success);

} else {
  toastLog("未找到符合条件的控件");
}
sleep(random(1000,3500));
var returned = text("Email").className("android.widget.EditText").findOne(500);
if (returned) {
  returned.clickCenter();
  sleep(500);
} else {
  toastLog("未找到符合条件的控件");
}
var uiObject = selector().text("Email").className("android.widget.TextView").findOne(1000);
if (uiObject) {

  click(uiObject.bounds().centerX() + random(-5, 5), uiObject.bounds().centerY() + random(-5, 5));
  sleep(1000);

} else {
  toastLog("未找到符合条件的控件");
}
sleep(random(1000,3500));
var apiToken = "a3a3ffe3cab667d451b20c1bdb692f718646f6e34cc4735e";

var emailAccount = getNextEmailAuto(apiToken);

if (emailAccount) {
    log("📧 Email:", emailAccount.email);
    log("👤 Username:", emailAccount.username);
    log("🔐 Password:", emailAccount.password);
    log("🆔 Account ID:", emailAccount.accountId);
    log("🏷 Provider:", emailAccount.provider);
    log("🔑 Provider ID:", emailAccount.providerId);
} else {
    log("⚠️ 获取邮箱失败");
}
setText(0,emailAccount.email);
sleep(random(1000,3500));
var returned = text("Next").className("android.widget.TextView").findOne(500);
if (returned) {
  returned.clickCenter();
  sleep(500);
} else {
  toastLog("未找到符合条件的控件");
}
sleep(random(1000,3500));
var uiObject = selector().text("Display Name").clickable(false).visibleToUser(true).findOne(1000);
if (uiObject) {
    var uiObject = selector().text("Skip").clickable(false).visibleToUser(true).findOne(1000);
        if (uiObject) {

        click(uiObject.bounds().centerX() + random(-2, 2), uiObject.bounds().centerY() + random(-2, 2));

} else {
  toastLog("未找到符合条件的控件");
}
}

sleep(random(1000,3500));
var uiObject = selector().text("Username").clickable(false).visibleToUser(true).findOne(1000);
if (uiObject) {
  sleep(1000);
  setText(0,emailAccount.username);
  sleep(1000);
  setText(1,emailAccount.password);
} else {
  toastLog("未找到用户名输入框");
}

sleep(random(1000,3500));
var uiObject = selector().text("Next").clickable(false).visibleToUser(true).findOne(1000);
if (uiObject) {

  click(uiObject.bounds().centerX() + random(-5, 5), uiObject.bounds().centerY() + random(-5, 5));
  sleep(1000);

} else {
  toastLog("未找到符合条件的Next控件");
}
sleep(random(1000,3500));

var uiObject = selector().text("Receive personalized emails with product announcements and offers designed around how you use Discord! (Optional)").clickable(false).visibleToUser(true).findOne(1000);
if (uiObject) {

  click(uiObject.bounds().centerX() + random(-5, 5), uiObject.bounds().centerY() + random(-5, 5));
  sleep(1000);

} else {
  toastLog("未找到符合条件的控件");
}
sleep(random(1000,3500));
var uiObject = selector().clickable(true).visibleToUser(true).desc("Date of Birth").findOne(1000);
if (uiObject) {

  click(uiObject.bounds().centerX() + random(-5, 5), uiObject.bounds().centerY() + random(-5, 5));
  sleep(1000);
} else {
  toastLog("未找到符合条件的生日控件");
}
sleep(random(1000,3500));
function swipeToNext(type, times) {
    times = times || 1; // 默认滑动 1 次

    var nextText = null;

    if (type === "day") {
        var now = new Date();
        var today = now.getDate();
        var tomorrow = today + 1;

        var todayStr = today < 10 ? "0" + today : today.toString();
        var tomorrowStr = tomorrow < 10 ? "0" + tomorrow : tomorrow.toString();

        log("今天: " + todayStr + " → 下一个: " + tomorrowStr);

        var nextEle = className("android.widget.Button").text(tomorrowStr).findOne(1000);
        if (nextEle) nextText = tomorrowStr;

    } else if (type === "month") {
        var monthNames = ["January","February","March","April","May","June",
                          "July","August","September","October","November","December"];

        var now = new Date();
        var currentMonthStr = monthNames[now.getMonth()];
        var nextMonthStr = monthNames[(now.getMonth() + 1) % 12];

        log("当前月份: " + currentMonthStr + " → 下一个: " + nextMonthStr);

        var nextEle = className("android.widget.Button").text(nextMonthStr).findOne(1000);
        if (nextEle) nextText = nextMonthStr;
    }

    if (!nextText || !nextEle) {
        toastLog("未找到下一个 " + type);
        return;
    }

    // 获取目标元素坐标
    var rect = nextEle.bounds();
    var x = rect.centerX();
    var startY = rect.top + 5;
    var endY = rect.bottom - 5;

    // 循环滑动
    for (var i = 0; i < times; i++) {
        swipe(x, startY, x, endY, 500);
        sleep(600);
    }

    log("已滑动 " + times + " 次，到 " + type + ": " + nextText);
}
var daytime = random(1,25);
swipeToNext("day", daytime);
var monthtime = random(1,12);
swipeToNext("month", monthtime);
// 在某个元素范围内滑动
function swipeElement(ele, direction, times) {
    if (!ele) {
        toastLog("元素不存在");
        return;
    }
    var rect = ele.bounds();
    var x = rect.centerX();

    for (var i = 0; i < times; i++) {
        if (direction == "up") {
            // 从下往上滑动
            swipe(x, rect.bottom - 5, x, rect.top + 5, 500);
        } else if (direction == "down") {
            // 从上往下滑动
            swipe(x, rect.top + 5, x, rect.bottom - 5, 500);
        }
        sleep(800); // 等待动画完成
    }
}
//开始选择年份
var birthyear = random(16,35);
var returned = className("android.widget.Button").text("2025").findOne(500);
if (returned) {
  swipeElement(returned, "down", birthyear);
  sleep(1000);
}
sleep(random(1500,3000));
var returned = className("android.widget.Button").text("2024").findOne(500);
if (returned) {
  swipeElement(returned, "down", birthyear);
  sleep(1000);
}
sleep(random(1500,3000));
var returned = className("android.widget.Button").text("2023").findOne(500);
if (returned) {
  swipeElement(returned, "down", birthyear);
  sleep(1000);
}
sleep(random(1500,3000));
var returned = id("android:id/button1").text("CONFIRM").className("android.widget.Button").findOne(500);
if (returned) {
  returned.clickCenter();
  sleep(500);
} else {
  toastLog("未找到符合条件的控件");
}
sleep(random(1500,3000));
var returned = desc("I have read and agree to Discord's Terms of Service and Privacy Policy.").className("android.widget.CheckBox").findOne(500);
if (returned) {
  returned.clickCenter();
  sleep(500);
} else {
  toastLog("未找到符合条件的控件");
}
var uiObject = selector().text("I have read and agree to Discord's Terms of Service and Privacy Policy.").className("android.widget.TextView").packageName("com.discord").selected(false).findOne(1000);
if (uiObject) {

  click(uiObject.bounds().centerX(), uiObject.bounds().centerY());
  sleep(1000);

} else {
  toastLog("未找到符合条件的控件");
}
sleep(random(1500,3000));
var uiObject = selector().text("Create Account").className("android.widget.TextView").findOne(1000);
if (uiObject) {

  click(uiObject.bounds().centerX() + random(-5, 5), uiObject.bounds().centerY() + random(-5, 5));
  sleep(1000);

} else {
  toastLog("未找到符合条件的控件");
}
sleep(random(5000,13000));

var returned = text("Confirm").className("android.widget.TextView").findOne(500);
if (returned) {
  returned.clickCenter();
  sleep(500);
} else {
  toastLog("未找到符合条件的控件");
}
// 最大循环次数
// 最大循环次数
const MAX_TRIES = 20;

let found = false;
let question = "";

// 循环查找
for (let i = 0; i < MAX_TRIES; i++) {
    log("第 " + (i + 1) + " 次检查...");

    // 查找第一个控件：Skip Challenge 按钮
    let btn = selector()
        .className("android.widget.Button")
        .text("Skip Challenge")
        .findOne(1000);

    if (btn) {
        log("找到第一个控件：Skip Challenge");

        // 找第二个控件：TextView（索引 1）
        let txtObj = selector()
            .className("android.widget.TextView")
            .findOnce(1);

        if (txtObj) {
            question = txtObj.text();
            log("第二个控件的文本是：" + question);
            toast("成功：" + question);

            found = true;
            break; // 找到后跳出循环
        } else {
            log("未找到第二个控件，继续重试...");
            // 这里不 exit，避免偶发没加载出来就直接结束
            sleep(1000);
        }
    } else {
        log("未找到第一个控件，等待10秒后重试...");
        sleep(10000);
    }
}

// 循环结束后：按结果分支处理
if (found) {
    // 找到 question 以后调用截图
    var result = requestScreenshot(padCode);
    toastLog("截图结果：" + JSON.stringify(result));

    // 如果你还需要把 question 带进截图流程，这里也可以继续处理
    // toastLog("question=" + question);

    // 结束脚本（可选）
    // exit();
} else {
    // 20 次都没找到：退出脚本执行
    toast("失败：" + MAX_TRIES + "次未找到目标控件");
    log("失败：" + MAX_TRIES + "次未找到目标控件");
    exit();
}


var uiObject = selector().text("Verify Answers").className("android.widget.Button").findOne(1000);
if (uiObject) {

  click(uiObject.bounds().centerX() + random(-5, 5), uiObject.bounds().centerY() + random(-5, 5));
  sleep(1000);

} else {
  toastLog("未找到符合条件的控件");
}