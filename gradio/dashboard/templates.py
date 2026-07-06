"""HTML 模板 — 所有 HTML 生成集中管理，自动转义防 XSS"""
import html as _html
import time

import requests

from .config import load_config, load_mcp_config
from .services import check_service, check_services_parallel, get_gpu_stats, get_system_stats, stat_color


def esc(text):
    """HTML-escape user input to prevent XSS."""
    return _html.escape(str(text), quote=True)


def format_model_status():
    """Render model status cards (parallel health checks)."""
    config = load_config()
    models = config.get("models", {})
    if not models:
        return '<div style="text-align:center;padding:40px;color:#6b6860;">暂无模型配置</div>'

    urls = [m["url"] for m in models.values()]
    health = check_services_parallel(urls)

    cards = []
    for name, model in models.items():
        is_online = health.get(model["url"], False)
        status_cls = "status-online" if is_online else "status-offline"
        badge_cls = "badge-success" if is_online else "badge-error"
        status_txt = "在线" if is_online else "离线"
        cards.append(f"""
        <div style="padding:12px;background:#1a1a18;border-radius:8px;margin-bottom:8px;">
            <span class="status-dot {status_cls}"></span>
            <strong>{esc(name)}</strong>
            <div style="font-size:13px;color:#6b6860;margin-top:2px;">{esc(model["url"])}</div>
            <span class="badge {badge_cls}" style="float:right;">{status_txt}</span>
        </div>""")
    return "".join(cards)


def format_prompt_list():
    """Render prompt template list."""
    prompts = load_config().get("prompts", {})
    if not prompts:
        return '<div style="text-align:center;padding:40px;color:#6b6860;">暂无提示词</div>'
    items = []
    for name, content in prompts.items():
        preview = esc(content[:50] + "..." if len(content) > 50 else content)
        items.append(f"""
        <div class="skill-item">
            <div>
                <div class="skill-name">{esc(name)}</div>
                <div class="skill-desc">{preview}</div>
            </div>
        </div>""")
    return "".join(items)


def format_skills_list():
    """Render skills list with toggle checkboxes."""
    skills = load_config().get("skills", {})
    if not skills:
        return '<div style="text-align:center;padding:40px;color:#6b6860;">暂无技能</div>'
    items = []
    for name, skill in skills.items():
        enabled = skill.get("enabled", False)
        desc = esc(skill.get("description", ""))
        checked = "checked" if enabled else ""
        items.append(f"""
        <div class="skill-item">
            <div>
                <div class="skill-name">{esc(name)}</div>
                <div class="skill-desc">{desc}</div>
            </div>
            <label style="cursor:pointer;">
                <input type="checkbox" {checked} style="accent-color:#f54e00;">
            </label>
        </div>""")
    return "".join(items)


def format_mcp_status():
    """Render MCP server status."""
    config = load_mcp_config()
    servers = config.get("mcp_servers", {})
    if not servers:
        return '<div style="text-align:center;padding:40px;color:#6b6860;">暂无 MCP 服务配置</div>'

    items = []
    for key, srv in servers.items():
        transport = srv.get("transport", "sse")
        url = srv.get("url", "")
        command = srv.get("command", "")
        description = esc(srv.get("description", "未描述"))

        is_online = False
        if transport == "sse" and url:
            try:
                r = requests.get(url.replace("/sse", "/health"), timeout=2)
                is_online = r.status_code == 200
            except Exception:
                pass
        elif transport == "stdio" and command:
            is_online = True

        status_cls = "status-online" if is_online else "status-offline"
        badge_cls = "badge-success" if is_online else "badge-error"
        status_txt = "在线" if is_online else "离线"
        transport_txt = "SSE" if transport == "sse" else "stdio"
        endpoint = esc(url or command)

        items.append(f"""
        <div class="mcp-item">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <span class="status-dot {status_cls}"></span>
                <span class="mcp-name">{esc(key)}</span>
                <span class="badge" style="background:#3a3832;color:#a09c92;margin-right:8px;">{transport_txt}</span>
                <span class="badge {badge_cls}">{status_txt}</span>
            </div>
            <div class="mcp-url">{endpoint}</div>
            <div class="mcp-tools">{description}</div>
        </div>""")
    return "".join(items)


def render_stats():
    """Render all dashboard stat cards. Returns tuple of 5 HTML strings."""
    cpu, mem, disk, mem_avail = get_system_stats()
    cpu_c = stat_color(cpu)
    mem_c = stat_color(mem)
    disk_c = stat_color(disk)

    gpus = get_gpu_stats()
    if gpus:
        parts = []
        for g in gpus:
            c = stat_color(g["util"])
            parts.append(
                f'<div style="margin-bottom:4px;">'
                f'<span style="color:{c};font-size:22px;font-weight:400;">{g["util"]}%</span><br>'
                f'<span style="font-size:11px;color:#6b6860;">'
                f'GPU {esc(g["idx"])}: {esc(g["name"])} ({g["mem_used"]}MB/{g["mem_total"]}MB)'
                f'</span></div>'
            )
        gpu_html = "".join(parts)
    else:
        gpu_html = '<span style="color:#6b6860;">nvidia-smi 不可用</span>'

    return (
        f'<div class="card" style="text-align:center;">'
        f'<div class="stat-value" style="color:{cpu_c};">{cpu}%</div>'
        f'<div class="stat-label">CPU 使用率</div></div>',

        f'<div class="card" style="text-align:center;">'
        f'<div class="stat-value" style="color:{mem_c};">{mem}%</div>'
        f'<div class="stat-label">内存 ({mem_avail}GB)</div></div>',

        f'<div class="card" style="text-align:center;">'
        f'<div class="stat-value" style="color:{disk_c};">{disk}%</div>'
        f'<div class="stat-label">磁盘使用率</div></div>',

        f'<div class="card" style="text-align:center;">'
        f'{gpu_html}<div class="stat-label">GPU</div></div>',

        format_model_status(),
    )


def render_logs():
    """Generate system log entries."""
    config = load_config()
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    entries = [
        f"[{ts}] INFO - 系统启动",
        f"[{ts}] INFO - 加载 {len(config.get('models', {}))} 个模型",
        f"[{ts}] INFO - 加载 {len(config.get('prompts', {}))} 个提示词模板",
        f"[{ts}] INFO - 加载 {len(config.get('skills', {}))} 个技能",
    ]

    # 并行检查所有模型状态
    models = config.get("models", {})
    if models:
        urls = {name: m["url"] for name, m in models.items()}
        health = check_services_parallel(list(urls.values()))
        url_to_name = {v: k for k, v in urls.items()}
        for url, is_online in health.items():
            name = url_to_name.get(url, url)
            if is_online:
                entries.append(f"[{ts}] INFO - 模型 {name} 在线")
            else:
                entries.append(f"[{ts}] WARN - 模型 {name} 离线")

    return "\n".join(entries)
