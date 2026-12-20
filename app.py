import streamlit as st
from amap_agent import MODES, plan_routes
from workflow import run_trip_workflow
from weather_agent import WeatherError, cities, label

st.set_page_config(page_title="TripMate｜AI 智能旅行规划助手", page_icon="✈️", layout="wide")

st.markdown("""
<style>
.stApp { background: linear-gradient(135deg, #f5f8ff 0%, #f8fbf8 55%, #fffaf2 100%); }
.block-container { max-width: 1100px; padding-top: 2.5rem; }
.hero { padding: 2.2rem 2.5rem; border-radius: 24px; color: white; background: linear-gradient(115deg,#174c62,#287b79 65%,#55a88d); margin-bottom: 1.4rem; }
.hero h1 { color: white; font-size: 2.4rem; margin: .25rem 0; }
.hero p { color: #e2f4ef; font-size: 1.05rem; margin-bottom: 0; }
.card { background: white; border: 1px solid #e8edf0; border-radius: 18px; padding: 1.2rem 1.4rem; }
</style>
<div class="hero"><div>✈️ &nbsp;把期待，交给一场好旅程</div><h1>TripMate｜AI 智能旅行规划助手</h1><p>告诉我们你想去哪里，和谁同行，以及心中的旅行节奏。</p></div>
""", unsafe_allow_html=True)

st.markdown("### 🧭 你的旅行灵感")
st.caption("填写几项简单信息，先整理好你的旅行需求。")
with st.container(border=True):
    c1, c2 = st.columns([2, 1])
    destination = c1.text_input("旅行目的地", placeholder="例如：云南大理")
    c_origin, c_start, c_end = st.columns(3)
    origin = c_origin.text_input("出发城市（查询机票时填写）", placeholder="例如：上海")
    start_date = c_start.date_input("出发日期", value=None, format="YYYY-MM-DD")
    end_date = c_end.date_input("返程日期", value=None, format="YYYY-MM-DD")
    date_error = ""
    if start_date and end_date:
        days = (end_date - start_date).days + 1
        if days < 1:
            date_error = "返程日期不能早于出发日期。"
        elif days > 60:
            date_error = "行程最多支持 60 天，请缩短日期范围。"
        c2.metric("旅行天数（含出发和返程当天）", "—" if date_error else f"{days} 天")
    else:
        days = c2.number_input("旅行天数", min_value=1, max_value=60, value=3, step=1,
                               help="选好出发和返程日期后自动计算。")
        if end_date:
            date_error = "已选择返程日期，请补充出发日期。"
    if date_error:
        st.warning(date_error)
    c3, c4 = st.columns(2)
    people = c3.number_input("出行人数", min_value=1, max_value=50, value=2, step=1)
    budget = c4.number_input("人均预算（元）", min_value=0, value=5000, step=500)
    preference = st.text_input("旅行偏好", placeholder="例如：自然风光、慢节奏、亲子游")
    special = st.text_area("特殊要求", placeholder="例如：希望住在交通方便的地方，避免早起", height=100)
    weather_place = None
    if st.checkbox("结合天气预报自动调整行程"):
        st.caption("请填写出发日期。Open-Meteo 最多提供含今天在内的 16 天预报，一次选一个城市。")
        query = st.text_input("天气查询城市（可单独填写城市名或英文名）",
                              placeholder=destination or "例如：大理").strip() or destination.strip()
        if query:
            try:
                options = st.cache_data(ttl=3600, show_spinner=False)(cities)(query)
                if options:
                    weather_place = st.selectbox("请核对天气预报地点", options,
                                                 format_func=lambda p: f"{label(p)} ({p['latitude']:.2f}, {p['longitude']:.2f})")
                else:
                    st.warning("没有匹配城市，可尝试英文名。继续生成将跳过天气。")
            except WeatherError as error:
                st.warning(f"{error} 继续生成将跳过天气。")
    search_meituan = st.checkbox("同时查询美团机票与酒店价格（可能需要约 1–2 分钟）")
    st.caption("旅行需求将发送给千问和 DeepSeek。千问审查后，DeepSeek 最多自动修订两次，按实际调用计费。")
    use_amap = st.checkbox("使用高德规划每日市内路线")
    if use_amap:
        mode = st.radio("交通方式", list(MODES), horizontal=True)
        st.caption("额外调用千问提取站点，再向高德查询城市、地点和路线。天数较多时查询可能较慢。")
    submitted = st.button("✨ 生成我的旅行计划", type="primary", use_container_width=True,
                          disabled=bool(date_error))

if submitted:
    if not destination.strip():
        st.warning("请先填写旅行目的地。")
    else:
        request = {"destination": destination.strip(), "days": int(days),
                   "people": int(people), "budget": int(budget),
                   "preference": preference.strip(), "special": special.strip(),
                   "origin": origin.strip(), "start_date": start_date.isoformat() if start_date else "",
                   "end_date": end_date.isoformat() if end_date else ""}
        st.markdown("### 📋 你的旅行需求")
        with st.container(border=True):
            st.markdown(f"**📍 目的地：** {request['destination']}　　**🗓️ 天数：** {request['days']} 天　　**👥 人数：** {request['people']} 人")
            st.markdown(f"**💰 人均预算：** ¥{request['budget']:,}")
            st.markdown(f"**💛 旅行偏好：** {request['preference'] or '暂未填写'}")
            st.markdown(f"**📝 特殊要求：** {request['special'] or '暂无'}")

        try:
            with st.spinner("工作流运行中：千问分析 → DeepSeek 规划 → 千问审查与按需修订 → 评价…"):
                result = run_trip_workflow(request, search_meituan=search_meituan, weather_place=weather_place)
        except Exception as error:
            st.error(f"行程生成失败：{type(error).__name__}: {error}")
            st.stop()

        if result["weather_warning"]:
            st.warning(result["weather_warning"])
        if result["weather"]:
            report = result["weather"]
            st.subheader("🌤️ " + report["城市"] + " · 每日天气与出行建议")
            st.dataframe(report["逐日预报"], hide_index=True)
            st.caption("来源 [Open-Meteo](https://open-meteo.com/) · 地名数据 GeoNames · "
                       "当地时间，降水概率为每日最大小时概率。预报会变化，临行前请重新查询。")
        st.markdown("### 💰 预算 Agent 估算")
        st.caption("按人均预算 × 人数计算总额，并按参考比例拆分；实际花费会因目的地和季节变化。")
        metric1, metric2, metric3 = st.columns(3)
        metric1.metric("团队总预算", f"¥{result['budget']['total']:,}")
        metric2.metric("人均每日预算", f"¥{result['budget']['per_day']:,}")
        metric3.metric("出行人数", f"{request['people']} 人")
        st.write("　 · 　".join(f"**{name}** ¥{amount:,}" for name, amount in result["budget"]["categories"].items()))

        st.markdown("### 🗺️ AI 每日行程")
        with st.expander("千问提取的旅行需求"):
            for key, label in (("preferences", "偏好"), ("constraints", "约束"), ("conflicts", "待确认")):
                st.text(label + "：" + "；".join(result["requirements"][key] or ["无"]))
        try:
            reviews = result["reviews"]
            if len(reviews) > 1:
                with st.expander("查看 DeepSeek 初稿"):
                    st.markdown(result["draft"])
            with st.expander(f"千问审查记录（{len(reviews)} 轮）", expanded=bool(reviews[-1])):
                for number, issues in enumerate(reviews, 1):
                    st.text(f"第 {number} 轮")
                    for issue in issues or ["未发现需要修订的问题"]:
                        st.text("• " + issue)
            if reviews[-1]:
                st.warning("已达到两次修订上限，仍有待确认的问题，请查看最后一轮审查意见。")
            else:
                st.success(f"千问审查通过，DeepSeek 共修订 {len(reviews) - 1} 次。")
            st.markdown("#### 🧭 DeepSeek 最终行程")
            st.markdown(result["final"])
            if use_amap:
                st.markdown(f"#### 🧭 高德地图 · {mode}路线")
                st.caption("按最终行程顺序查询。用时为查询时估算，不含游览与停留。请核对匹配的地点名称。")
                with st.spinner("正在提取站点并查询高德路线…"):
                    routes, warning = plan_routes(request, result["final"], mode)
                for day in routes:
                    st.write(f"第 {day['day']} 天 · {day['city']}")
                    if not day["rows"]:
                        st.caption("缺少两个明确的同城站点，未计算路线。")
                        continue
                    st.table(day["rows"])
                    if day["suggestion"]:
                        st.info("可选顺序（请自行核对预约及开放时间）：" + day["suggestion"])
                    if day["count"]:
                        st.caption(f"已查到 {day['count']}/{len(day['rows'])} 段，"
                                   f"仅已查路段合计 {day['km']:.2f} km，约 {day['minutes']} 分钟。")
                if warning:
                    st.warning(warning)
            st.markdown("#### 🧪 工作流评价")
            evaluation = result["evaluation"]
            st.metric("完整性检查", f"{evaluation['score']} 分 ({evaluation['passed']}/{evaluation['total']})")
            for label, passed in evaluation["checks"].items():
                st.write(f"{'✅' if passed else '⚠️'} {label}")
            st.caption("评价只检查输出是否包含关键内容，不代表景点和事实已核实。AI 建议仅供参考。")
            with st.expander("查看任务交接记录"):
                for handoff in result["handoff"]:
                    st.write(f"→ {handoff}")
            if search_meituan:
                st.markdown("#### 🏨 美团机酒价格查询")
                if result["meituan_result"]:
                    meituan_markdown = (
                        result["meituan_result"]
                        .replace("<answer>", "")
                        .replace("</answer>", "")
                        .strip()
                    )
                    st.markdown(meituan_markdown, unsafe_allow_html=False)
                elif result["meituan_error"]:
                    st.error(f"美团查询未完成：{result['meituan_error']}")
        except Exception as error:
            st.error(f"行程生成失败：{type(error).__name__}: {error}")
