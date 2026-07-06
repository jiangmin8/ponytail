"""Gradio Dashboard — 主入口（加固版）"""
import os
import json
import time
import logging
import gradio as gr

from .config import (
    load_config, save_config, load_mcp_config, save_mcp_config,
    get_model_names, get_model_params, get_prompt_names, get_prompt_content,
    get_skill_names, get_skill_desc,
    validate_model_name, validate_url, validate_chat_params,
    CONFIG_PATH,
)
from .chat import chat
from .templates import (
    format_model_status, format_prompt_list, format_skills_list,
    format_mcp_status, render_stats, render_logs,
)
from .style import CSS
from .observability import (
    trace_performance, log_request, log_response, log_error,
    log_config_change, log_chat_event, render_metrics_html,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("dashboard")

# ---- Auth ----
AUTH_USER = os.environ.get("DASHBOARD_USER", "admin")
AUTH_PASS = os.environ.get("DASHBOARD_PASS", "")  # empty = no auth

# ---- Rate limiting ----
_rate = {"timestamps": [], "limit": 30, "window": 60}  # 30 requests per 60 seconds


def _check_rate():
    """Simple sliding-window rate limiter. Returns True if OK."""
    now = time.time()
    _rate["timestamps"] = [t for t in _rate["timestamps"] if now - t < _rate["window"]]
    if len(_rate["timestamps"]) >= _rate["limit"]:
        return False
    _rate["timestamps"].append(now)
    return True


def _backup_config():
    """Create a .bak of config.json before destructive operations."""
    try:
        if os.path.exists(CONFIG_PATH):
            bak = CONFIG_PATH + ".bak"
            with open(CONFIG_PATH, "r") as src, open(bak, "w") as dst:
                dst.write(src.read())
    except OSError as e:
        log.warning("Config backup failed: %s", e)


# ---- Model CRUD ----

@trace_performance("add_model")
def add_model(name, url, temp, max_tokens, top_p, freq, pres):
    log_request("add_model", {"name": name, "url": url})
    if not _check_rate():
        return "✗ 请求过于频繁，请稍后再试"
    if err := validate_model_name(name):
        return f"✗ {err}"
    if err := validate_url(url):
        return f"✗ {err}"
    temp, max_tokens, top_p, param_err = validate_chat_params(temp, max_tokens, top_p)
    config = load_config()
    config.setdefault("models", {})[name] = {
        "url": url, "temperature": temp, "max_tokens": max_tokens,
        "top_p": top_p, "frequency_penalty": freq, "presence_penalty": pres,
    }
    save_config(config)
    log_config_change("add", "model", {"name": name, "url": url})
    result = f"✓ 模型 '{name}' 已添加"
    if param_err:
        result += f"（注意: {param_err}）"
    return result


@trace_performance("delete_model")
def delete_model(name):
    log_request("delete_model", {"name": name})
    if not _check_rate():
        return "✗ 请求过于频繁，请稍后再试"
    config = load_config()
    if name in config.get("models", {}):
        _backup_config()
        del config["models"][name]
        save_config(config)
        log_config_change("delete", "model", {"name": name})
        return f"✓ 模型 '{name}' 已删除（备份已保存）"
    return f"✗ 模型 '{name}' 不存在"


def update_model_params(name, temp, max_tokens, top_p, freq, pres):
    if not _check_rate():
        return "✗ 请求过于频繁，请稍后再试"
    temp, max_tokens, top_p, param_err = validate_chat_params(temp, max_tokens, top_p)
    config = load_config()
    if name in config.get("models", {}):
        config["models"][name].update({
            "temperature": temp, "max_tokens": max_tokens,
            "top_p": top_p, "frequency_penalty": freq, "presence_penalty": pres,
        })
        save_config(config)
        result = f"✓ 模型 '{name}' 参数已更新"
        if param_err:
            result += f"（注意: {param_err}）"
        return result
    return f"✗ 模型 '{name}' 不存在"


# ---- Prompt CRUD ----

def add_prompt(name, content):
    if not _check_rate():
        return "✗ 请求过于频繁，请稍后再试"
    if not name or not name.strip():
        return "✗ 名称不能为空"
    if len(name) > 100:
        return "✗ 名称过长（最多100字符）"
    if not content or not content.strip():
        return "✗ 内容不能为空"
    if len(content) > 10000:
        return "✗ 内容过长（最多10000字符）"
    config = load_config()
    config.setdefault("prompts", {})[name] = content
    save_config(config)
    return f"✓ 提示词 '{name}' 已添加"


def delete_prompt(name):
    if not _check_rate():
        return "✗ 请求过于频繁，请稍后再试"
    config = load_config()
    if name in config.get("prompts", {}):
        _backup_config()
        del config["prompts"][name]
        save_config(config)
        return f"✓ 提示词 '{name}' 已删除（备份已保存）"
    return f"✗ 提示词 '{name}' 不存在"


# ---- Skill toggle ----

def toggle_skill(name, enabled):
    config = load_config()
    if name in config.get("skills", {}):
        config["skills"][name]["enabled"] = enabled
        save_config(config)
        return f"✓ 技能 '{name}' {'已启用' if enabled else '已禁用'}"
    return f"✗ 技能 '{name}' 不存在"


# ---- MCP CRUD ----

def add_mcp_server(name, url, transport, desc):
    if not name or not url:
        return "✗ 名称和地址不能为空"
    config = load_mcp_config()
    config.setdefault("mcp_servers", {})[name] = {
        "url": url, "transport": transport,
        "description": desc or f"{name} MCP 服务",
    }
    save_mcp_config(config)
    return f"✓ MCP 服务 '{name}' 已添加"


# ---- Chat helpers ----

def send_msg(message, history):
    if not _check_rate():
        history = history or []
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": "请求过于频繁，请稍后再试。"})
        return history, ""
    if not message.strip():
        return history, ""
    if len(message) > 50000:
        history = history or []
        history.append({"role": "user", "content": message[:100] + "..."})
        history.append({"role": "assistant", "content": "消息过长（最多50000字符）。"})
        return history, ""
    history = history or []
    history.append({"role": "user", "content": message})
    return history, ""


def bot_reply(history, model_name, system_prompt, temperature, max_tokens):
    if not history or history[-1].get("role") != "user":
        return history
    yield from chat(history[:-1], model_name, system_prompt, temperature, max_tokens)


# ---- Build UI ----

def create_app():
    with gr.Blocks(title="本地 LLM 控制面板") as demo:
        gr.Markdown("# ✦ 本地 LLM 控制面板")

        with gr.Tabs():
            # === 仪表盘 ===
            with gr.TabItem("仪表盘"):
                with gr.Row():
                    cpu_stat = gr.HTML()
                    mem_stat = gr.HTML()
                    disk_stat = gr.HTML()
                    gpu_stat = gr.HTML()

                with gr.Row():
                    with gr.Column():
                        gr.Markdown("**模型服务状态**")
                        model_status = gr.HTML()
                    with gr.Column():
                        gr.Markdown("**快捷操作**")
                        refresh_btn = gr.Button("刷新统计", variant="secondary")

                refresh_btn.click(render_stats, outputs=[cpu_stat, mem_stat, disk_stat, gpu_stat, model_status])
                demo.load(render_stats, outputs=[cpu_stat, mem_stat, disk_stat, gpu_stat, model_status])

            # === 聊天 ===
            with gr.TabItem("聊天"):
                with gr.Row():
                    with gr.Column(scale=1):
                        model_names = get_model_names()
                        default_model = model_names[0] if model_names else None
                        model_select = gr.Dropdown(choices=model_names, value=default_model, label="模型")
                        temp_slider = gr.Slider(minimum=0, maximum=2, step=0.1, value=0.7, label="温度")
                        max_tokens_slider = gr.Slider(minimum=256, maximum=8192, step=256, value=2048, label="最大 Token")

                        gr.Markdown("**预设提示词**")
                        prompt_template = gr.Dropdown(choices=get_prompt_names(), label="提示词模板")
                        system_prompt = gr.Textbox(label="系统提示词", lines=4, placeholder="输入系统提示词...")
                        prompt_template.change(get_prompt_content, inputs=[prompt_template], outputs=[system_prompt])

                    with gr.Column(scale=3):
                        chatbot = gr.Chatbot(height=550)
                        msg = gr.Textbox(label="消息", placeholder="输入消息...")
                        with gr.Row():
                            send_btn = gr.Button("发送", variant="primary")
                            clear_btn = gr.Button("清空", variant="secondary")

                msg.submit(send_msg, inputs=[msg, chatbot], outputs=[chatbot, msg]).then(
                    bot_reply, inputs=[chatbot, model_select, system_prompt, temp_slider, max_tokens_slider], outputs=[chatbot]
                )
                send_btn.click(send_msg, inputs=[msg, chatbot], outputs=[chatbot, msg]).then(
                    bot_reply, inputs=[chatbot, model_select, system_prompt, temp_slider, max_tokens_slider], outputs=[chatbot]
                )
                clear_btn.click(lambda: [], None, chatbot)

            # === 模型管理 ===
            with gr.TabItem("模型管理"):
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("### 已配置模型")
                        models_list = gr.HTML()
                        gr.Markdown("### 添加新模型")
                        new_model_name = gr.Textbox(label="模型名称")
                        new_model_url = gr.Textbox(label="API 地址", placeholder="http://localhost:8080/v1/chat/completions")
                        add_model_btn = gr.Button("添加模型", variant="primary")
                        add_result = gr.Textbox(label="操作结果", interactive=False, lines=1)

                    with gr.Column():
                        gr.Markdown("### 模型参数配置")
                        selected_model = gr.Dropdown(choices=get_model_names(), label="选择模型")
                        with gr.Row():
                            model_temp = gr.Slider(minimum=0, maximum=2, step=0.1, value=0.7, label="温度")
                            model_top_p = gr.Slider(minimum=0, maximum=1, step=0.05, value=0.9, label="Top P")
                        with gr.Row():
                            model_freq = gr.Slider(minimum=0, maximum=2, step=0.1, value=0.0, label="频率惩罚")
                            model_presence = gr.Slider(minimum=0, maximum=2, step=0.1, value=0.0, label="存在惩罚")
                        with gr.Row():
                            model_max_tokens = gr.Slider(minimum=256, maximum=8192, step=256, value=2048, label="最大 Token")
                        save_params_btn = gr.Button("保存参数", variant="primary")
                        delete_model_btn = gr.Button("删除模型", variant="secondary")
                        params_result = gr.Textbox(label="操作结果", interactive=False, lines=1)

                selected_model.change(get_model_params, inputs=[selected_model], outputs=[model_temp, model_max_tokens, model_top_p, model_freq, model_presence])
                add_model_btn.click(add_model, inputs=[new_model_name, new_model_url, model_temp, model_max_tokens, model_top_p, model_freq, model_presence], outputs=[add_result]).then(
                    format_model_status, outputs=[models_list]
                )
                save_params_btn.click(update_model_params, inputs=[selected_model, model_temp, model_max_tokens, model_top_p, model_freq, model_presence], outputs=[params_result])
                delete_model_btn.click(delete_model, inputs=[selected_model], outputs=[params_result]).then(
                    format_model_status, outputs=[models_list]
                )
                demo.load(format_model_status, outputs=[models_list])

            # === 提示词管理 ===
            with gr.TabItem("提示词管理"):
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("### 预设提示词")
                        preset_list = gr.HTML()
                        gr.Markdown("### 创建新提示词")
                        template_name = gr.Textbox(label="模板名称")
                        template_content = gr.Textbox(label="模板内容", lines=6)
                        create_btn = gr.Button("创建", variant="primary")
                        create_result = gr.Textbox(label="操作结果", interactive=False, lines=1)

                    with gr.Column():
                        gr.Markdown("### 提示词详情")
                        selected_template = gr.Dropdown(choices=get_prompt_names(), label="选择提示词")
                        template_display = gr.Textbox(label="内容", lines=8, interactive=False)
                        with gr.Row():
                            delete_btn = gr.Button("删除", variant="secondary")
                        delete_result = gr.Textbox(label="操作结果", interactive=False, lines=1)

                selected_template.change(get_prompt_content, inputs=[selected_template], outputs=[template_display])
                create_btn.click(add_prompt, inputs=[template_name, template_content], outputs=[create_result]).then(
                    format_prompt_list, outputs=[preset_list]
                )
                delete_btn.click(delete_prompt, inputs=[selected_template], outputs=[delete_result]).then(
                    format_prompt_list, outputs=[preset_list]
                )
                demo.load(format_prompt_list, outputs=[preset_list])

            # === 技能管理 ===
            with gr.TabItem("技能管理"):
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("### 技能列表")
                        skills_list = gr.HTML()
                    with gr.Column():
                        gr.Markdown("### 技能详情")
                        selected_skill = gr.Dropdown(choices=get_skill_names(), label="选择技能")
                        skill_desc = gr.Textbox(label="描述", lines=3, interactive=False)
                        with gr.Row():
                            enable_btn = gr.Button("启用", variant="primary")
                            disable_btn = gr.Button("禁用", variant="secondary")
                        skill_result = gr.Textbox(label="操作结果", interactive=False, lines=1)

                selected_skill.change(get_skill_desc, inputs=[selected_skill], outputs=[skill_desc])
                enable_btn.click(toggle_skill, inputs=[selected_skill, gr.State(True)], outputs=[skill_result]).then(
                    format_skills_list, outputs=[skills_list]
                )
                disable_btn.click(toggle_skill, inputs=[selected_skill, gr.State(False)], outputs=[skill_result]).then(
                    format_skills_list, outputs=[skills_list]
                )
                demo.load(format_skills_list, outputs=[skills_list])

            # === MCP 管理 ===
            with gr.TabItem("MCP 管理"):
                gr.Markdown("**MCP 服务器配置**")
                gr.Markdown("*配置文件: `/media/lz/baba/mcp_hub/config.yaml`*")
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("### MCP 服务状态")
                        mcp_status = gr.HTML()
                        refresh_mcp_btn = gr.Button("刷新状态", variant="secondary")
                    with gr.Column():
                        gr.Markdown("### 添加 MCP 服务")
                        mcp_name = gr.Textbox(label="服务名称", placeholder="如: github_mcp")
                        mcp_url = gr.Textbox(label="服务地址", placeholder="http://127.0.0.1:端口/sse")
                        mcp_transport = gr.Dropdown(choices=["sse", "stdio"], value="sse", label="传输方式")
                        mcp_desc = gr.Textbox(label="描述", placeholder="服务描述")
                        add_mcp_btn = gr.Button("添加 MCP", variant="primary")
                        mcp_add_result = gr.Textbox(label="添加结果", interactive=False, lines=1)

                refresh_mcp_btn.click(format_mcp_status, outputs=[mcp_status])
                add_mcp_btn.click(add_mcp_server, inputs=[mcp_name, mcp_url, mcp_transport, mcp_desc], outputs=[mcp_add_result]).then(
                    format_mcp_status, outputs=[mcp_status]
                )
                demo.load(format_mcp_status, outputs=[mcp_status])

            # === 日志 ===
            with gr.TabItem("日志"):
                gr.Markdown("**系统日志**")
                logs_text = gr.Textbox(label="日志内容", lines=20, interactive=False)
                refresh_logs_btn = gr.Button("刷新日志", variant="secondary")
                refresh_logs_btn.click(render_logs, outputs=[logs_text])
                demo.load(render_logs, outputs=[logs_text])

    return demo


def _get_auth():
    """Return auth tuple or None."""
    if AUTH_PASS:
        log.info("Auth enabled: user=%s", AUTH_USER)
        return (AUTH_USER, AUTH_PASS)
    log.warning("Auth disabled — set DASHBOARD_PASS to enable")
    return None


if __name__ == "__main__":
    demo = create_app()
    demo.queue()
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        css=CSS,
        auth=_get_auth(),
        share=False,  # never expose via Gradio tunnel
    )
