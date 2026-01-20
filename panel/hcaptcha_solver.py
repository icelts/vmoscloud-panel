import base64
import json
import os
import random
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

API_SUBMIT_URL = "http://api2.cap.guru/in.php"
API_RESULT_URL = "http://api2.cap.guru/res.php"

# Replace with your API key or set via set_api_key().
API_KEY = "8e70d653ac826c3583d282246c3afd35"

PROXY = {
    "enabled": False,
    "host": "",
    "port": 8080,
    "username": "",
    "password": "",
}

SWIPE_CONFIG = {
    "duration": 500,
    "startOffset": 0,
    "endOffset": 0,
    "randomDelay": True,
    "randomDuration": 100,
}

DEBUG_MODE = True


def _log_info(*args: Any) -> None:
    message = " ".join(str(arg) for arg in args)
    print(f"[INFO] {message}")


def _log_error(*args: Any) -> None:
    message = " ".join(str(arg) for arg in args)
    print(f"[ERROR] {message}")


def _build_proxies() -> Optional[Dict[str, str]]:
    if not PROXY.get("enabled") or not PROXY.get("host"):
        return None
    auth = ""
    username = PROXY.get("username", "")
    password = PROXY.get("password", "")
    if username or password:
        auth = f"{username}:{password}@"
    host = PROXY.get("host")
    port = PROXY.get("port")
    host_port = f"{host}:{port}" if port else host
    proxy_url = f"http://{auth}{host_port}"
    return {"http": proxy_url, "https": proxy_url}


def _post_form(url: str, data: Dict[str, str]) -> Dict[str, Any]:
    try:
        response = requests.post(
            url,
            data=data,
            proxies=_build_proxies(),
            timeout=60,
        )
        return {"status_code": response.status_code, "text": response.text, "error": None}
    except requests.RequestException as exc:
        return {"status_code": -1, "text": "", "error": str(exc)}


def _get(url: str) -> Dict[str, Any]:
    try:
        response = requests.get(
            url,
            proxies=_build_proxies(),
            timeout=60,
        )
        return {"status_code": response.status_code, "text": response.text, "error": None}
    except requests.RequestException as exc:
        return {"status_code": -1, "text": "", "error": str(exc)}


def _parse_coordinates(request_str: str) -> List[Dict[str, int]]:
    coordinates: List[Dict[str, int]] = []
    if not request_str:
        return coordinates

    # 处理 "move:" 或 "coordinate:" 开头的格式
    if request_str.startswith("move:") or request_str.startswith("coordinate:"):
        # 移除前缀
        if request_str.startswith("move:"):
            coords_str = request_str[len("move:") :]
        else:
            coords_str = request_str[len("coordinate:") :]
        
        coords = coords_str.split(";")
        for coord in coords:
            if not coord:
                continue
            if coord.startswith("x="):
                parts = coord.split(",")
                if len(parts) < 2:
                    continue
                x_str = parts[0][2:]
                y_str = parts[1]
                if y_str.startswith("y="):
                    y_str = y_str[2:]
                try:
                    coordinates.append({"x": int(x_str), "y": int(y_str)})
                except ValueError:
                    continue
    elif re.match(r"^\d+(,\d+)+$", request_str):
        numbers = request_str.split(",")
        for index in range(0, len(numbers), 2):
            if index + 1 >= len(numbers):
                break
            try:
                coordinates.append(
                    {"x": int(numbers[index]), "y": int(numbers[index + 1])}
                )
            except ValueError:
                continue

    return coordinates


class HcaptchaSolver:
    @staticmethod
    def submit_task(
        image_path: str,
        text_instructions: str,
        click_type: str,
    ) -> Dict[str, Any]:
        if DEBUG_MODE:
            _log_info("Submitting hCaptcha task")
            _log_info("Image path:", image_path)
            _log_info("Instructions:", text_instructions)
            _log_info("Click type:", click_type)

        if not os.path.exists(image_path):
            return {"success": False, "error": "image file not found"}

        try:
            with open(image_path, "rb") as image_file:
                base64_image = base64.b64encode(image_file.read()).decode("ascii")
        except OSError as exc:
            return {"success": False, "error": f"failed to read image: {exc}"}

        if DEBUG_MODE:
            _log_info("Image loaded, base64 length:", len(base64_image))

        form_data = {
            "textinstructions": text_instructions,
            "click": click_type,
            "key": API_KEY,
            "method": "base64",
            "body": base64_image,
        }

        response = _post_form(API_SUBMIT_URL, form_data)
        if response["error"]:
            return {"success": False, "error": response["error"]}

        response_text = response["text"].strip()
        if DEBUG_MODE:
            _log_info("Submit status:", response["status_code"])
            _log_info("Submit response:", response_text)

        if response_text.startswith("OK|"):
            task_id = response_text.split("|", 1)[1].strip()
            return {"success": True, "taskId": task_id, "data": response_text}

        return {"success": False, "error": response_text or "unknown error"}

    @staticmethod
    def get_task_result(
        task_id: str,
        use_json: bool = True,
        max_attempts: int = 30,
        interval_ms: int = 2000,
    ) -> Dict[str, Any]:
        if DEBUG_MODE:
            _log_info(
                "Polling task",
                task_id,
                "json:",
                use_json,
                "max_attempts:",
                max_attempts,
            )

        for attempt in range(1, max_attempts + 1):
            url = (
                f"{API_RESULT_URL}?key={API_KEY}&action=get&id={task_id}"
                f"&json={1 if use_json else 0}"
            )
            response = _get(url)
            if response["error"]:
                return {"success": False, "error": response["error"]}

            response_text = response["text"].strip()
            if DEBUG_MODE:
                _log_info(f"Attempt {attempt}/{max_attempts} ->", response_text)

            parsed = None
            if use_json:
                try:
                    parsed = json.loads(response_text)
                except json.JSONDecodeError:
                    parsed = None

            if isinstance(parsed, dict):
                if parsed.get("status") == 1:
                    request_value = parsed.get("request", "")
                    coordinates = _parse_coordinates(request_value)
                    return {
                        "success": True,
                        "coordinates": coordinates,
                        "data": parsed,
                        "rawRequest": request_value,
                    }

                if parsed.get("status") == 0 and parsed.get("request") == "CAPCHA_NOT_READY":
                    time.sleep(interval_ms / 1000.0)
                    continue

                request_value = parsed.get("request")
                if request_value:
                    return {"success": False, "error": request_value}
                return {"success": False, "error": "unknown response"}

            if response_text == "CAPCHA_NOT_READY":
                time.sleep(interval_ms / 1000.0)
                continue

            if response_text.startswith("OK|"):
                request_value = response_text.split("|", 1)[1].strip()
                if request_value.startswith("coordinate:"):
                    request_value = request_value[len("coordinate:") :]
                    request_value = f"coordinate:{request_value}"
                coordinates = _parse_coordinates(request_value)
                return {
                    "success": True,
                    "coordinates": coordinates,
                    "data": response_text,
                    "rawRequest": request_value,
                }

            if response_text.startswith("ERROR"):
                return {"success": False, "error": response_text}

            return {"success": False, "error": f"unknown response: {response_text}"}

        return {"success": False, "error": "timeout waiting for result"}

    @staticmethod
    def solve(
        image_path: str,
        text_instructions: str,
        click_type: str = "hcap2",
        use_json: bool = True,
        max_attempts: int = 30,
        interval_ms: int = 2000,
    ) -> Dict[str, Any]:
        submit_result = HcaptchaSolver.submit_task(
            image_path,
            text_instructions,
            click_type,
        )
        if not submit_result.get("success"):
            return submit_result

        return HcaptchaSolver.get_task_result(
            submit_result["taskId"],
            use_json=use_json,
            max_attempts=max_attempts,
            interval_ms=interval_ms,
        )


class SwipeHandler:
    @staticmethod
    def build_swipe_actions(
        coordinates: List[Dict[str, int]],
        config: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        config = {**SWIPE_CONFIG, **(config or {})}
        actions: List[Dict[str, Any]] = []

        for coord in coordinates:
            x = coord.get("x")
            y = coord.get("y")
            if not isinstance(x, int) or not isinstance(y, int):
                continue

            start_x = x
            start_y = y - 100 + config["startOffset"]
            end_x = x
            end_y = y + 100 + config["endOffset"]

            duration = config["duration"]
            if config.get("randomDelay"):
                duration += random.uniform(
                    -config["randomDuration"] / 2, config["randomDuration"] / 2
                )
            duration = max(0, int(round(duration)))

            actions.append(
                {
                    "type": "swipe",
                    "startX": int(round(start_x)),
                    "startY": int(round(start_y)),
                    "endX": int(round(end_x)),
                    "endY": int(round(end_y)),
                    "durationMs": duration,
                }
            )

        return actions

    @staticmethod
    def build_click_actions(
        coordinates: List[Dict[str, int]],
        click_delay_ms: int = 300,
    ) -> List[Dict[str, Any]]:
        actions: List[Dict[str, Any]] = []
        for coord in coordinates:
            x = coord.get("x")
            y = coord.get("y")
            if not isinstance(x, int) or not isinstance(y, int):
                continue
            actions.append(
                {
                    "type": "click",
                    "x": int(round(x)),
                    "y": int(round(y)),
                    "delayMs": click_delay_ms,
                }
            )
        return actions

    @staticmethod
    def run_actions(
        actions: List[Dict[str, Any]],
        action_func: Callable[[Dict[str, Any]], bool],
    ) -> bool:
        success_count = 0
        for action in actions:
            try:
                if action_func(action):
                    success_count += 1
            except Exception as exc:  # pylint: disable=broad-except
                _log_error("Action failed:", exc)
        return success_count == len(actions)


def solve_hcaptcha(
    image_path: str,
    text_instructions: str,
    options: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    options = options or {}
    click_type = options.get("clickType", options.get("click_type", "hcap2"))
    use_json = options.get("useJson", options.get("use_json", True))
    max_attempts = options.get("maxAttempts", options.get("max_attempts", 30))
    interval_ms = options.get("intervalMs", options.get("interval_ms", 2000))

    result = HcaptchaSolver.solve(
        image_path,
        text_instructions,
        click_type=click_type,
        use_json=use_json,
        max_attempts=max_attempts,
        interval_ms=interval_ms,
    )
    if not result.get("success"):
        return result

    coordinates = result.get("coordinates", [])
    if not coordinates:
        return {"success": False, "error": "no coordinates returned"}

    action = options.get("action", "swipe")
    action_func = options.get("actionFunc", options.get("action_func"))
    swipe_config = options.get("swipeConfig", options.get("swipe_config"))
    click_delay = options.get("clickDelay", options.get("click_delay", 300))

    if action == "click":
        actions = SwipeHandler.build_click_actions(coordinates, click_delay_ms=click_delay)
    else:
        actions = SwipeHandler.build_swipe_actions(coordinates, config=swipe_config)

    action_success = None
    action_error = None
    if action_func:
        action_success = SwipeHandler.run_actions(actions, action_func)
    else:
        action_error = "action_func not provided; actions returned only"

    return {
        "success": True,
        "actionSuccess": action_success,
        "actionError": action_error,
        "action": action,
        "actions": actions,
        "coordinates": coordinates,
        "data": result,
    }


def screenshot_and_solve(
    screenshot_path: str,
    text_instructions: str,
    options: Optional[Dict[str, Any]] = None,
    capture_func: Optional[Callable[[str], bool]] = None,
) -> Dict[str, Any]:
    if capture_func is None:
        return {"success": False, "error": "capture_func is required for screenshots"}

    if not capture_func(screenshot_path):
        return {"success": False, "error": "screenshot capture failed"}

    return solve_hcaptcha(screenshot_path, text_instructions, options=options)


def set_api_key(key: str) -> None:
    global API_KEY
    API_KEY = key or ""
    _log_info("API key updated")


def set_proxy(proxy_config: Dict[str, Any]) -> None:
    if isinstance(proxy_config, dict):
        PROXY.update(proxy_config)
        _log_info("Proxy updated:", "enabled" if PROXY.get("enabled") else "disabled")


def set_swipe_config(config: Dict[str, Any]) -> None:
    if isinstance(config, dict):
        SWIPE_CONFIG.update(config)
        _log_info("Swipe config updated")


def set_debug_mode(enabled: bool) -> None:
    global DEBUG_MODE
    DEBUG_MODE = bool(enabled)
    _log_info("Debug mode:", "enabled" if DEBUG_MODE else "disabled")


def main() -> None:
    if API_KEY == "YOUR_API_KEY_HERE":
        _log_error("Please configure API_KEY before running.")
        return

    image_path = os.environ.get("HCAPTCHA_IMAGE", "")
    text_instructions = os.environ.get("HCAPTCHA_TEXT", "")

    if not image_path or not text_instructions:
        _log_error(
            "Missing HCAPTCHA_IMAGE or HCAPTCHA_TEXT environment variables.",
        )
        return

    result = solve_hcaptcha(image_path, text_instructions)
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
