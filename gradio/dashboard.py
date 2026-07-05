"""兼容入口 — 原 dashboard.py 改为调用新包结构"""
from dashboard.app import create_app
from dashboard.style import CSS

if __name__ == "__main__":
    demo = create_app()
    demo.queue()
    demo.launch(server_name="0.0.0.0", server_port=7860, css=CSS)
