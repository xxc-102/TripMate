# TripMate · 智能旅行规划助手

通过 Streamlit 网页或腾讯 WorkBuddy 对话制定逐日旅行计划。千问提取需求并独立审查，DeepSeek 生成行程并根据反馈最多修订两次。

| 入口 | 适用场景 |
|---|---|
| [网页版](web/app.py) | 填写表单、查看预算、比较行程版本、重算路线和导出 HTML |
| [WorkBuddy Skill](tripmate-skill/SKILL.md) | 用自然语言提交需求，通过五阶段问答补全信息，按需单独查询机酒 |

## 快速开始

在仓库根目录打开 Windows PowerShell，准备 Python 3.12 和 uv。

```powershell
uv venv .venv --python 3.12
uv pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

填写本机配置后运行网页。

```powershell
.\.venv\Scripts\python.exe -m streamlit run web/app.py
```

[安装与测试](docs/installation.md) · [WorkBuddy 导入与使用](docs/skill-guide.md) · [架构和服务边界](docs/architecture.md)

## 数据与限制

请勿提交密钥、聊天记录或私人行程。生成行程会把需求发给模型服务，可能消耗额度。按需查询会将城市、地点或行程发送给对应服务。天气、路线和报价仅供参考，实际价格以预订页为准。系统不执行预订或支付。
