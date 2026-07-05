"""TDD 测试 — 重构后的 Dashboard 模块"""
import sys
import os
import json
import tempfile

TEST_DIR = tempfile.mkdtemp()
TEST_CONFIG = os.path.join(TEST_DIR, "config.json")

os.environ["DASHBOARD_CONFIG"] = TEST_CONFIG
os.environ["DASHBOARD_MCP_CONFIG"] = os.path.join(TEST_DIR, "mcp.yaml")

sys.path.insert(0, "/media/lz/baba/ponytail/gradio")

import pytest


@pytest.fixture(autouse=True)
def clean():
    if os.path.exists(TEST_CONFIG):
        os.remove(TEST_CONFIG)
    yield
    if os.path.exists(TEST_CONFIG):
        os.remove(TEST_CONFIG)


@pytest.fixture
def sample_config():
    cfg = {
        "models": {"TestModel": {"url": "http://localhost:9999/v1/chat/completions", "temperature": 0.7, "max_tokens": 2048, "top_p": 0.9, "frequency_penalty": 0.0, "presence_penalty": 0.0}},
        "prompts": {"test_prompt": "You are a test assistant."},
        "skills": {"test_skill": {"enabled": True, "description": "A test skill"}},
    }
    with open(TEST_CONFIG, "w") as f:
        json.dump(cfg, f)
    return cfg


# ---- Config module ----

class TestConfig:
    def test_load_missing(self):
        from dashboard.config import load_config
        cfg = load_config(force=True)
        assert cfg == {"models": {}, "prompts": {}, "skills": {}}

    def test_load_valid(self, sample_config):
        from dashboard.config import load_config, get_model_names
        assert "TestModel" in get_model_names()

    def test_save_preserves_unicode(self):
        from dashboard.config import save_config, load_config
        save_config({"models": {}, "prompts": {"中文": "你好"}, "skills": {}})
        assert "中文" in load_config(force=True).get("prompts", {})

    def test_validate_model_name(self):
        from dashboard.config import validate_model_name
        assert validate_model_name("") == "模型名称不能为空"
        assert validate_model_name("x" * 101) == "模型名称过长（最多100字符）"
        assert validate_model_name("GPT-4") is None

    def test_validate_url(self):
        from dashboard.config import validate_url
        assert validate_url("") == "URL 不能为空"
        assert validate_url("ftp://x") == "URL 必须以 http:// 或 https:// 开头"
        assert validate_url("http://localhost:8080/v1") is None

    def test_get_model_params(self, sample_config):
        from dashboard.config import get_model_params
        temp, max_t, top_p, freq, pres = get_model_params("TestModel")
        assert temp == 0.7
        assert max_t == 2048

    def test_get_prompt_content(self, sample_config):
        from dashboard.config import get_prompt_content
        assert get_prompt_content("test_prompt") == "You are a test assistant."
        assert get_prompt_content("nonexistent") == ""


# ---- Services module ----

class TestServices:
    def test_stat_color(self):
        from dashboard.services import stat_color
        assert stat_color(10) == "#4ade80"
        assert stat_color(60) == "#fbbf24"
        assert stat_color(90) == "#f87171"
        assert stat_color(50) == "#4ade80"  # boundary: 50 is NOT > 50
        assert stat_color(80) == "#fbbf24"  # boundary: 80 is NOT > 80

    def test_stat_color_independence(self):
        """Verify mem/disk colors don't depend on cpu."""
        from dashboard.services import stat_color
        cpu, mem, disk = 90, 20, 30
        assert stat_color(cpu) == "#f87171"
        assert stat_color(mem) == "#4ade80"
        assert stat_color(disk) == "#4ade80"

    def test_get_system_stats(self):
        from dashboard.services import get_system_stats
        cpu, mem, disk, mem_gb = get_system_stats()
        assert 0 <= cpu <= 100
        assert 0 <= mem <= 100
        assert 0 <= disk <= 100
        assert mem_gb > 0

    def test_get_gpu_stats(self):
        from dashboard.services import get_gpu_stats
        gpus = get_gpu_stats()
        assert isinstance(gpus, list)
        for g in gpus:
            assert 0 <= g["util"] <= 100

    def test_check_service_unreachable(self):
        from dashboard.services import check_service
        assert check_service("http://localhost:19999/v1/models") == False


# ---- Templates module ----

class TestTemplates:
    def test_format_model_status_empty(self):
        from dashboard.config import save_config
        save_config({"models": {}, "prompts": {}, "skills": {}})
        from dashboard.templates import format_model_status
        html = format_model_status()
        assert "暂无模型配置" in html

    def test_format_model_status_escapes_xss(self):
        """P0: XSS prevention test."""
        from dashboard.config import save_config
        save_config({"models": {"<script>alert('xss')</script>": {"url": "http://localhost:1/v1"}}, "prompts": {}, "skills": {}})
        from dashboard.templates import format_model_status
        html = format_model_status()
        assert "<script>" not in html
        assert "&lt;script&gt;" in html

    def test_format_prompt_list_empty(self):
        from dashboard.config import save_config
        save_config({"models": {}, "prompts": {}, "skills": {}})
        from dashboard.templates import format_prompt_list
        assert "暂无提示词" in format_prompt_list()

    def test_format_mcp_status_empty(self):
        from dashboard.templates import format_mcp_status
        html = format_mcp_status()
        assert "暂无 MCP" in html

    def test_esc_function(self):
        from dashboard.templates import esc
        assert esc("<b>bold</b>") == "&lt;b&gt;bold&lt;/b&gt;"
        assert esc('"quoted"') == "&quot;quoted&quot;"
        assert esc("normal") == "normal"


# ---- Chat module ----

class TestChat:
    def test_chat_nonexistent_model(self):
        from dashboard.config import save_config
        save_config({"models": {}, "prompts": {}, "skills": {}})
        from dashboard.chat import chat
        history = list(chat([], "NonExistent", "", 0.7, 100))
        assert len(history) == 1
        assert "不存在" in history[0][-1]["content"]


# ---- App module ----

class TestApp:
    def test_create_app_returns_blocks(self):
        from dashboard.app import create_app
        import gradio as gr
        app = create_app()
        assert isinstance(app, gr.Blocks)


# ---- Security hardening tests ----

class TestSecurity:
    def test_validate_chat_params_clamps_values(self):
        from dashboard.config import validate_chat_params
        t, m, p, err = validate_chat_params(999, 999999, -1)
        assert t == 2.0
        assert m == 32768
        assert p == 0.0
        # Clamping is silent — no error for out-of-range (only for invalid types)

    def test_validate_chat_params_good_values(self):
        from dashboard.config import validate_chat_params
        t, m, p, err = validate_chat_params(0.7, 2048, 0.9)
        assert t == 0.7
        assert m == 2048
        assert p == 0.9
        assert err is None

    def test_validate_chat_params_invalid_types(self):
        from dashboard.config import validate_chat_params
        t, m, p, err = validate_chat_params("abc", "xyz", None)
        assert t == 0.7
        assert m == 2048
        assert p == 0.9

    def test_ssrf_blocks_private_ip(self):
        from dashboard.config import _is_safe_url
        assert _is_safe_url("http://10.0.0.1:8080/v1") == False
        assert _is_safe_url("http://192.168.1.1:8080/v1") == False
        assert _is_safe_url("http://172.16.0.1:8080/v1") == False

    def test_ssrf_allows_localhost(self):
        from dashboard.config import _is_safe_url
        assert _is_safe_url("http://localhost:8080/v1") == True
        assert _is_safe_url("http://127.0.0.1:8080/v1") == True

    def test_ssrf_allows_public_urls(self):
        from dashboard.config import _is_safe_url
        assert _is_safe_url("http://api.openai.com/v1") == True

    def test_prompt_length_validation(self):
        from dashboard.config import save_config
        save_config({"models": {}, "prompts": {}, "skills": {}})
        from dashboard.app import add_prompt
        result = add_prompt("test", "x" * 10001)
        assert "过长" in result

    def test_config_backup_before_delete(self):
        import os
        from dashboard.config import save_config, CONFIG_PATH
        save_config({"models": {"M1": {"url": "http://x"}}, "prompts": {}, "skills": {}})
        from dashboard.app import delete_model
        delete_model("M1")
        assert os.path.exists(CONFIG_PATH + ".bak")
