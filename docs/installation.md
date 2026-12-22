# 安装与测试

按[快速开始](../README.md)准备根目录虚拟环境。也可以使用 Python 3.12 的 venv 和 pip。网页和 Skill 默认读取仓库根目录的 .env。若指定 TRIPMATE_HOME，则优先读取该目录下的 .env。不要把密钥放在技能文件夹。

| 配置 | 用途 |
|---|---|
| DEEPSEEK_API_KEY | 行程生成与修改 |
| Qianwen_API_KEY | 千问需求分析与审查，使用北京地域配置 |
| QWEN_MODEL | 默认 qwen-plus |
| AMAP_KEY | 可选，高德 Web 服务 Key |
| MEITUAN_TRAVEL_TOKEN | 可选，美团旅行助手 |

美团功能还需安装 Node.js 和 CLI。Windows 可执行 `npm.cmd install --global @meituan-travel/travel-cli`。自定义安装位置可配置 NODE_EXE 和 NPM_CONFIG_PREFIX。天气使用 Open-Meteo，非商业免费接口无需密钥。

在未配置真实凭据的干净副本中，从根目录运行测试。

```powershell
Push-Location web
..\.venv\Scripts\python.exe -m unittest discover
Pop-Location
.\.venv\Scripts\python.exe -m unittest discover -s tests
```
