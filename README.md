# TripMate｜AI 智能旅行规划助手

千问提取旅行需求，Python 估算预算，DeepSeek 生成行程。千问逐轮审查，DeepSeek 根据意见最多修订两次。最后一轮仍有问题时，页面提示人工确认。

## 本地运行

需要安装 Python 3.10 或更新版本。

```powershell
python -m pip install -r requirements.txt
```

首次使用时将 `.env.example` 复制为 `.env`。已有 `.env` 时保留原有内容，只补充缺少的配置。千问使用阿里云百炼北京地域的 API Key。

```text
DEEPSEEK_API_KEY=
Qianwen_API_KEY=
QWEN_MODEL=qwen-plus
```

保存后重启 Streamlit。表单和行程会发送给两家模型服务，请勿填写敏感信息。一次生成通常调用千问 2 次、DeepSeek 1 次，每轮修订各增加 1 次。可选美团查询仍在行程生成后执行。

启动网页：

```powershell
python -m streamlit run app.py
```

浏览器访问 <http://localhost:8501>。

启动 Streamlit 的终端已有 `Qianwen_API_KEY` 时，无需在 `.env` 重复填写。该变量为空或未设置时，兼容旧名称 `DASHSCOPE_API_KEY`。

## 高德市内路线（可选）

在[高德开放平台](https://lbs.amap.com/api/webservice/create-project-and-key)创建应用，添加“Web 服务”类型的 Key。
在现有 `.env` 另起一行填写 `AMAP_KEY=你的密钥`，重启 Streamlit。
勾选高德路线，选择驾车、公交或步行。千问从定稿提取城市和站点，高德按原顺序查相邻站点。
只统计查询成功的路段，不跨过缺失站点。公交方案按查询时刻估算。长行程会增加等待时间与配额用量。
默认关闭，不影响原有行程生成。驾车或步行有 4–12 个站点且全部查到时，固定首尾，按直线距离筛选一个减少折返的候选顺序。
仅高德估算至少节省一分钟时展示建议，不自动改变预约或原行程，不保证全局最优。

## 按天气调整行程

填写出发日期和旅行天数，勾选“结合天气预报自动调整行程”。核对城市和地区，必要时输入英文地名。
一次仅查询一个城市。返程日期可留空，填写时按首尾日期都计入天数计算。
城市名称和坐标分别提交给 Open-Meteo 地名搜索和天气接口，无需额外密钥。
来源 [Open-Meteo](https://open-meteo.com/) 和 GeoNames。免费接口用于非商业用途。
预报最多覆盖当地今天起 16 天。生成时由 DeepSeek 参考已有预报安排活动，千问复核。
未覆盖日期不推断天气。查询异常时继续生成，预报变化后需重新点击生成，不会后台更新。

## 安全提示

不要把 `.env`、API Key 或其他密钥提交到 Git 仓库。`.gitignore` 已忽略 `.env`。团队成员应使用自己的 API Key。

## 项目文件

- `app.py`：Streamlit 网页和 Agent 调度
- `planner_agent.py`：调用 DeepSeek 生成行程
- `budget_agent.py`：预算分类和估算
- `review_agent.py`：千问提取结构化需求并审查每版行程
- `meituan_agent.py`：通过美团旅行助手 CLI 查询机票和酒店价格
- `requirements.txt`：Python 依赖
- `.env.example`：环境变量模板
