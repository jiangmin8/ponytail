"""聊天逻辑 — 流式 SSE 对话"""
import json
import logging
import time

import requests

from .config import load_config
from .observability import log_chat_event, log_error

log = logging.getLogger(__name__)


def chat(history, model_name, system_prompt, temperature, max_tokens):
    """Stream chat completion. Yields updated history on each chunk."""
    config = load_config()
    model = config.get("models", {}).get(model_name)
    if not model:
        history = history or []
        history.append({
            "role": "assistant",
            "content": f"错误: 模型 '{model_name}' 不存在。请在「模型管理」标签中添加模型。",
        })
        yield history
        return

    url = model["url"]
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    for h in (history or []):
        if isinstance(h, dict) and "role" in h and "content" in h:
            messages.append({"role": h["role"], "content": h["content"]})

    payload = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }

    history = history or []
    history.append({"role": "assistant", "content": ""})

    start_time = time.perf_counter()
    log_chat_event("start", model_name)
    token_count = 0

    try:
        with requests.post(url, json=payload, stream=True, timeout=120) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line:
                    continue
                line_str = line.decode("utf-8")
                if not line_str.startswith("data: "):
                    continue
                data = line_str[6:]
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    choices = chunk.get("choices", [])
                    if choices:
                        content = choices[0].get("delta", {}).get("content", "")
                        if content:
                            history[-1]["content"] += content
                            token_count += 1
                            yield history
                except json.JSONDecodeError:
                    continue

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        log_chat_event("success", model_name, token_count, elapsed_ms)

    except requests.HTTPError as e:
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        log_chat_event("error", model_name)
        log_error("chat_http", e, {"url": url, "status": e.response.status_code})
        log.warning("Chat HTTP error: %s %s", e.response.status_code, url)
        history[-1]["content"] = f"模型服务返回错误（HTTP {e.response.status_code}）。请检查模型服务是否正常运行。"
        yield history
    except requests.ConnectionError as e:
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        log_chat_event("error", model_name)
        log_error("chat_connection", e, {"url": url})
        log.warning("Chat connection failed: %s", url)
        history[-1]["content"] = "无法连接到模型服务。请检查服务是否启动。"
        yield history
    except requests.Timeout as e:
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        log_chat_event("error", model_name)
        log_error("chat_timeout", e, {"url": url})
        log.warning("Chat timeout: %s", url)
        history[-1]["content"] = "请求超时（120秒）。模型可能正在加载或响应过慢。"
        yield history
    except Exception as e:
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        log_chat_event("error", model_name)
        log_error("chat_unexpected", e, {"url": url, "model": model_name})
        log.error("Chat unexpected error: %s: %s", type(e).__name__, e)
        history[-1]["content"] = "发生内部错误，请查看日志获取详情。"
        yield history
