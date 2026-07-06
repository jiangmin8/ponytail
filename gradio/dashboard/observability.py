"""可观测性模块 — 结构化日志、性能指标、错误追踪"""
import time
import logging
import functools
import traceback
from collections import defaultdict
from typing import Optional, Callable, Any

log = logging.getLogger("observability")

# ---- 性能指标存储 ----
_metrics = {
    "requests": defaultdict(lambda: {"count": 0, "total_ms": 0, "errors": 0}),
    "chat": {"total": 0, "success": 0, "errors": 0, "total_ms": 0},
    "models": {"checks": 0, "online": 0, "offline": 0},
}


def get_metrics():
    """返回当前性能指标快照"""
    return {
        "requests": dict(_metrics["requests"]),
        "chat": dict(_metrics["chat"]),
        "models": dict(_metrics["models"]),
    }


def reset_metrics():
    """重置所有指标"""
    _metrics["requests"].clear()
    _metrics["chat"] = {"total": 0, "success": 0, "errors": 0, "total_ms": 0}
    _metrics["models"] = {"checks": 0, "online": 0, "offline": 0}


# ---- 装饰器：性能追踪 ----
def trace_performance(func_name: Optional[str] = None):
    """装饰器：记录函数执行时间"""
    def decorator(func: Callable) -> Callable:
        name = func_name or func.__name__

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                elapsed_ms = (time.perf_counter() - start) * 1000
                _metrics["requests"][name]["count"] += 1
                _metrics["requests"][name]["total_ms"] += elapsed_ms
                log.debug("✓ %s completed in %.1fms", name, elapsed_ms)
                return result
            except Exception as e:
                elapsed_ms = (time.perf_counter() - start) * 1000
                _metrics["requests"][name]["count"] += 1
                _metrics["requests"][name]["total_ms"] += elapsed_ms
                _metrics["requests"][name]["errors"] += 1
                log.error("✗ %s failed after %.1fms: %s", name, elapsed_ms, e)
                raise

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
                elapsed_ms = (time.perf_counter() - start) * 1000
                _metrics["requests"][name]["count"] += 1
                _metrics["requests"][name]["total_ms"] += elapsed_ms
                return result
            except Exception as e:
                elapsed_ms = (time.perf_counter() - start) * 1000
                _metrics["requests"][name]["count"] += 1
                _metrics["requests"][name]["total_ms"] += elapsed_ms
                _metrics["requests"][name]["errors"] += 1
                raise

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return wrapper
    return decorator


# ---- 结构化日志 ----
def log_request(endpoint: str, params: dict, user: str = "anonymous"):
    """记录请求详情"""
    log.info("→ %s | user=%s | params=%s", endpoint, user, _sanitize(params))


def log_response(endpoint: str, status: str, elapsed_ms: float):
    """记录响应详情"""
    log.info("← %s | status=%s | %.1fms", endpoint, status, elapsed_ms)


def log_error(context: str, error: Exception, extra: Optional[dict] = None):
    """记录错误详情（带堆栈）"""
    log.error(
        "✗ %s | %s: %s | extra=%s\n%s",
        context, type(error).__name__, error,
        _sanitize(extra) if extra else "{}",
        traceback.format_exc()
    )


def log_chat_event(event: str, model: str, tokens: int = 0, elapsed_ms: float = 0):
    """记录聊天事件"""
    if event == "start":
        _metrics["chat"]["total"] += 1
        log.info("💬 Chat start | model=%s", model)
    elif event == "success":
        _metrics["chat"]["success"] += 1
        _metrics["chat"]["total_ms"] += elapsed_ms
        log.info("💬 Chat success | model=%s | tokens=%d | %.1fms", model, tokens, elapsed_ms)
    elif event == "error":
        _metrics["chat"]["errors"] += 1
        log.warning("💬 Chat error | model=%s", model)


def log_model_check(model: str, url: str, is_online: bool, elapsed_ms: float):
    """记录模型健康检查"""
    _metrics["models"]["checks"] += 1
    if is_online:
        _metrics["models"]["online"] += 1
    else:
        _metrics["models"]["offline"] += 1
    status = "✓ online" if is_online else "✗ offline"
    log.debug("Model check | %s | %s | %s | %.1fms", model, url, status, elapsed_ms)


def log_config_change(action: str, target: str, details: Optional[dict] = None):
    """记录配置变更"""
    log.info("⚙ Config %s | target=%s | details=%s", action, target, _sanitize(details) if details else "{}")


# ---- 工具函数 ----
def _sanitize(data: dict) -> dict:
    """脱敏敏感字段"""
    if not isinstance(data, dict):
        return data
    sensitive_keys = {"password", "token", "secret", "key", "auth", "api_key"}
    return {
        k: "***" if any(s in k.lower() for s in sensitive_keys) else v
        for k, v in data.items()
    }


# ---- 渲染指标为 HTML（给 dashboard 用）----
def render_metrics_html() -> str:
    """渲染性能指标为 HTML"""
    m = get_metrics()
    chat = m["chat"]
    models = m["models"]

    chat_avg = (chat["total_ms"] / chat["success"]) if chat["success"] > 0 else 0
    success_rate = (chat["success"] / chat["total"] * 100) if chat["total"] > 0 else 0

    return f"""
    <div style="padding:12px;background:#1a1a18;border-radius:8px;">
        <h4 style="margin:0 0 8px 0;color:#f54e00;">性能指标</h4>
        <div style="font-size:13px;color:#a09c92;">
            <b>聊天统计</b><br>
            总请�: {chat['total']} | 成功: {chat['success']} | 失败: {chat['errors']}<br>
            成功率: {success_rate:.1f}% | 平均耗时: {chat_avg:.0f}ms<br><br>
            <b>模型检查</b><br>
            检查次数: {models['checks']} | 在线: {models['online']} | 离线: {models['offline']}
        </div>
    </div>
    """
