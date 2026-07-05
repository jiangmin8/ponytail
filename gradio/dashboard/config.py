"""配置管理 — 读写 + 缓存 + 验证 + 加固"""
import json
import os
import re
import stat
import logging
from urllib.parse import urlparse
from ipaddress import ip_address, ip_network

log = logging.getLogger(__name__)

CONFIG_PATH = os.environ.get(
    "DASHBOARD_CONFIG", "/media/lz/baba/ponytail/gradio/config.json"
)
MCP_CONFIG_PATH = os.environ.get(
    "DASHBOARD_MCP_CONFIG", "/media/lz/baba/mcp_hub/config.yaml"
)

# In-memory cache
_cache = {"config": None, "mtime": 0}

# ---- SSRF protection ----

_PRIVATE_NETS = [
    ip_network("127.0.0.0/8"),
    ip_network("10.0.0.0/8"),
    ip_network("172.16.0.0/12"),
    ip_network("192.168.0.0/16"),
    ip_network("169.254.0.0/16"),
    ip_network("::1/128"),
    ip_network("fc00::/7"),
    ip_network("fe80::/10"),
]

# Allowlist: these hosts are expected local services
_ALLOWED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}


def _is_safe_url(url):
    """Check URL is not SSRF-safe (blocks private IPs except allowlisted)."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if host in _ALLOWED_HOSTS:
            return True  # allowlisted local services
        try:
            addr = ip_address(host)
            return not any(addr in net for net in _PRIVATE_NETS)
        except ValueError:
            # hostname, not IP — allow (DNS resolution happens at request time)
            return True
    except Exception:
        return False


def load_config(force=False):
    """Load config with file-mtime-based caching."""
    try:
        st = os.stat(CONFIG_PATH)
        if not force and _cache["config"] and _cache["mtime"] == st.st_mtime:
            return _cache["config"]
        with open(CONFIG_PATH) as f:
            config = json.load(f)
        _cache["config"] = config
        _cache["mtime"] = st.st_mtime
        return config
    except FileNotFoundError:
        log.warning("Config not found: %s", CONFIG_PATH)
        return {"models": {}, "prompts": {}, "skills": {}}
    except json.JSONDecodeError as e:
        log.error("Config parse error: %s", e)
        return {"models": {}, "prompts": {}, "skills": {}}


def save_config(config):
    """Save config and update cache. Sets file permissions to 600."""
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)
    try:
        os.chmod(CONFIG_PATH, stat.S_IRUSR | stat.S_IWUSR)  # 600
    except OSError:
        pass
    _cache["config"] = config
    _cache["mtime"] = os.path.getmtime(CONFIG_PATH)
    log.info("Config saved")


def load_mcp_config():
    """Load MCP config from YAML."""
    try:
        import yaml
        with open(MCP_CONFIG_PATH) as f:
            return yaml.safe_load(f) or {"mcp_servers": {}}
    except FileNotFoundError:
        return {"mcp_servers": {}}
    except Exception as e:
        log.error("MCP config error: %s", e)
        return {"mcp_servers": {}}


def save_mcp_config(config):
    """Save MCP config."""
    try:
        import yaml
        with open(MCP_CONFIG_PATH, "w") as f:
            yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
    except ImportError:
        with open(MCP_CONFIG_PATH, "w") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)


# ---- Input validation ----

def validate_model_name(name):
    """Validate model name. Returns error string or None."""
    if not name or not name.strip():
        return "模型名称不能为空"
    if len(name) > 100:
        return "模型名称过长（最多100字符）"
    return None


def validate_url(url):
    """Validate URL format + SSRF protection. Returns error string or None."""
    if not url or not url.strip():
        return "URL 不能为空"
    if not url.startswith(("http://", "https://")):
        return "URL 必须以 http:// 或 https:// 开头"
    if len(url) > 500:
        return "URL 过长"
    if not _is_safe_url(url):
        return "URL 指向私有网络，出于安全考虑被拒绝"
    return None


def validate_chat_params(temperature, max_tokens, top_p):
    """Clamp and validate chat parameters. Returns (temp, max_t, top_p, error)."""
    errors = []
    try:
        temperature = float(temperature)
        temperature = max(0.0, min(2.0, temperature))
    except (TypeError, ValueError):
        temperature = 0.7
        errors.append("temperature 无效，已重置为 0.7")

    try:
        max_tokens = int(max_tokens)
        max_tokens = max(1, min(32768, max_tokens))
    except (TypeError, ValueError):
        max_tokens = 2048
        errors.append("max_tokens 无效，已重置为 2048")

    try:
        top_p = float(top_p)
        top_p = max(0.0, min(1.0, top_p))
    except (TypeError, ValueError):
        top_p = 0.9
        errors.append("top_p 无效，已重置为 0.9")

    return temperature, max_tokens, top_p, "; ".join(errors) if errors else None


# ---- Accessors (read-only, cached) ----

def get_model_names():
    return list(load_config().get("models", {}).keys())


def get_model_params(name):
    model = load_config().get("models", {}).get(name, {})
    return (
        model.get("temperature", 0.7),
        model.get("max_tokens", 2048),
        model.get("top_p", 0.9),
        model.get("frequency_penalty", 0.0),
        model.get("presence_penalty", 0.0),
    )


def get_prompt_names():
    return list(load_config().get("prompts", {}).keys())


def get_prompt_content(name):
    return load_config().get("prompts", {}).get(name, "")


def get_skill_names():
    return list(load_config().get("skills", {}).keys())


def get_skill_desc(name):
    return load_config().get("skills", {}).get(name, {}).get("description", "")
