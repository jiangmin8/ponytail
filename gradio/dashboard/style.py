"""样式 — Cursor 风格暗色主题"""

CSS = """
:root {
    --cursor-orange: #f54e00;
    --cursor-orange-active: #d04200;
    --cursor-ink: #f5f5f0;
    --cursor-body: #a09c92;
    --cursor-muted: #6b6860;
    --cursor-hairline: #3a3832;
    --cursor-canvas: #121210;
    --cursor-canvas-soft: #1a1a18;
    --cursor-surface-card: #1f1f1d;
    --cursor-on-primary: #ffffff;
    --cursor-semantic-success: #4ade80;
    --cursor-semantic-error: #f87171;
    --cursor-semantic-warning: #fbbf24;
}

body { background-color: var(--cursor-canvas); font-family: 'Inter', system-ui, sans-serif; color: var(--cursor-ink); }
.gradio-container { background-color: var(--cursor-canvas); }

.card {
    background-color: var(--cursor-surface-card);
    border-radius: 12px;
    border: 1px solid var(--cursor-hairline);
    padding: 20px;
    box-shadow: none;
}

.tab-btn {
    border-radius: 8px !important;
    padding: 10px 18px !important;
    font-size: 14px !important;
    font-weight: 500 !important;
    border: 1px solid var(--cursor-hairline) !important;
    background-color: var(--cursor-canvas-soft) !important;
    color: var(--cursor-body) !important;
}

.tab-btn:hover { background-color: var(--cursor-surface-card) !important; color: var(--cursor-ink) !important; }
.tab-btn[data-active="true"] { background-color: var(--cursor-orange) !important; color: var(--cursor-on-primary) !important; border-color: var(--cursor-orange) !important; }

button { border-radius: 8px !important; }
button.primary { background-color: var(--cursor-orange) !important; color: var(--cursor-on-primary) !important; border: none !important; padding: 10px 18px !important; font-weight: 500 !important; }
button.primary:hover { background-color: var(--cursor-orange-active) !important; }
button.secondary { background-color: var(--cursor-surface-card) !important; color: var(--cursor-ink) !important; border: 1px solid var(--cursor-hairline) !important; padding: 9px 17px !important; font-weight: 500 !important; }

input, textarea, select {
    border-radius: 8px !important;
    border: 1px solid var(--cursor-hairline) !important;
    padding: 12px 16px !important;
    background-color: var(--cursor-canvas-soft) !important;
    color: var(--cursor-ink) !important;
}

input:focus, textarea:focus, select:focus { border-color: var(--cursor-orange) !important; box-shadow: none !important; }

.chatbot { border-radius: 12px !important; border: 1px solid var(--cursor-hairline) !important; background-color: var(--cursor-surface-card) !important; }
.message { border-radius: 8px !important; padding: 12px 16px !important; }
.message.user { background-color: var(--cursor-orange) !important; color: var(--cursor-on-primary) !important; }
.message.bot { background-color: var(--cursor-canvas-soft) !important; color: var(--cursor-ink) !important; }

.status-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 8px; }
.status-online { background-color: var(--cursor-semantic-success); }
.status-offline { background-color: var(--cursor-semantic-error); }

.badge { display: inline-block; padding: 4px 10px; border-radius: 9999px; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.88px; }
.badge-success { background-color: var(--cursor-semantic-success); color: #121210; }
.badge-error { background-color: var(--cursor-semantic-error); color: white; }

.stat-value { font-size: 28px; font-weight: 400; color: var(--cursor-ink); line-height: 1.2; }
.stat-label { font-size: 13px; color: var(--cursor-muted); margin-top: 4px; }

.skill-item, .mcp-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 12px;
    background: var(--cursor-canvas-soft);
    border-radius: 8px;
    margin-bottom: 8px;
}

.skill-name, .mcp-name { font-weight: 500; color: var(--cursor-ink); }
.skill-desc, .mcp-url, .mcp-tools { font-size: 13px; color: var(--cursor-muted); }
"""
