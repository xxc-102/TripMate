"""旅行规划工作流：需求分析 → 预算工具 → 规划 Agent → 审查 Agent → 结果评估。"""

from budget_agent import BudgetAgent
from planner_agent import TripPlannerAgent
from review_agent import ItineraryReviewAgent, RequirementAgent
from meituan_agent import MeituanTravelAgent
from weather_agent import trip_weather


def evaluate_itinerary(request: dict, text: str) -> dict:
    """对模型结果做可复现的完整性检查，不声称验证事实正确性。"""
    checks = {
        "目的地已提及": request["destination"].casefold() in text.casefold(),
        "有逐日安排": any(token in text for token in ("第 1 天", "第1天", "Day 1", "第一天")),
        "包含餐饮建议": any(token in text for token in ("餐", "美食", "早餐", "午餐", "晚餐")),
        "包含交通建议": any(token in text for token in ("交通", "地铁", "公交", "打车", "步行")),
        "包含优化说明": "优化说明" in text or "调整" in text,
    }
    passed = sum(checks.values())
    return {"checks": checks, "score": round(passed / len(checks) * 100),
            "passed": passed, "total": len(checks)}


def run_trip_workflow(request: dict, search_meituan: bool = False, weather_place=None) -> dict:
    """编排 Agent 和工具，保留各阶段输出供 UI 展示和评价。"""
    budget = BudgetAgent().estimate(request)  # 本地工具调用
    requirements = RequirementAgent().analyze(request)
    weather, weather_warning = None, ""
    if weather_place:
        weather, weather_warning = trip_weather(request, weather_place)
        requirements["天气"] = weather or {"逐日预报": []}
    planner = TripPlannerAgent()
    reviewer = ItineraryReviewAgent()
    draft = planner.plan(request, budget, requirements=requirements)
    final = draft
    reviews = []
    handoff = ["千问提取需求及本地预算估算 → DeepSeek 生成初稿"]
    if weather:
        handoff.insert(0, "Open-Meteo 逐日预报 → DeepSeek 规划与千问审查")
    max_revisions = 2
    for index in range(max_revisions + 1):
        issues = reviewer.review(request, budget, final, requirements)
        reviews.append(issues)
        handoff.append(f"千问第 {index + 1} 次审查，提出 {len(issues)} 条意见")
        if not issues or index == max_revisions:
            break
        final = planner.plan(request, budget, requirements=requirements,
                             previous=final, issues=issues)
        handoff.append(f"DeepSeek 第 {index + 1} 次修订")
    evaluation = evaluate_itinerary(request, final)
    meituan_result = None
    meituan_error = None
    if search_meituan:
        try:
            meituan_result = MeituanTravelAgent().search(request)
        except Exception as error:
            meituan_error = f"{type(error).__name__}: {error}"
    return {"budget": budget, "draft": draft, "final": final,
            "evaluation": evaluation,
            "weather": weather, "weather_warning": weather_warning,
            "meituan_result": meituan_result, "meituan_error": meituan_error,
            "requirements": requirements, "reviews": reviews,
            "handoff": handoff + ["最终行程 → 本地完整性检查"]}
