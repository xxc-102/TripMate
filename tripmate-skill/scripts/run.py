"""TripMate 对话入口。仅显式运行时载入服务。"""
import json
import sys
from datetime import date, timedelta

from workflow import run_trip_workflow
from weather_agent import cities, label, WeatherError
from amap_agent import plan_routes, MODES
from meituan_agent import SERVICES, query_meituan


from question_flow import collect


def run(data):
    step = collect(data)
    if step.get("status") != "READY" or data.get("check_only") is True:
        return step
    req = step["request"]
    if step.get("solo"):
        return query_meituan(req)
    data = step["data"]
    mode = data["city_transport"] if data.get("amap") is True else ""
    data = dict(data, weather_city=(data.get("weather_city") or req["destination"]) if data.get("weather") is True else "")
    previous, feedback = data.get("previous"), data.get("feedback", [])
    if (not isinstance(feedback, list) or not all(isinstance(x, str) for x in feedback)
            or bool(previous) != bool(feedback)):
        return {"error": "请同时提供上一版行程和修改意见列表"}
    place = None
    warning = ""
    if data.get("weather_city"):
        if not req["start_date"]:
            return {"error": "查询天气需要出发日期"}
        try:
            choices = cities(data["weather_city"])
            idx = data.get("weather_index", 1 if len(choices) == 1 else None)
            if not choices:
                warning = "未匹配天气城市，已跳过天气"
            elif type(idx) is not int or not 1 <= idx <= len(choices):
                return {"weather_choices": {i: label(p) for i, p in enumerate(choices, 1)}}
            else:
                place = choices[idx-1]
        except WeatherError:
            warning = "天气服务不可用，已跳过天气"
    result = run_trip_workflow(req, search_meituan=data.get("meituan") is True,
                               weather_place=place, previous=previous, feedback=feedback)
    if warning:
        result["weather_warning"] = warning
    if mode:
        try:
            routes, reason = plan_routes(req, result["final"], mode)
            result["routes"] = [{k: d[k] for k in ("day","city","rows","count","km","minutes","suggestion") if k in d}
                                for d in routes]
            if reason:
                result["route_warning"] = "部分路线无法获取，请核对城市和服务权限"
        except Exception:
            result["route_warning"] = "路线查询失败，保留原行程"
    result["status"] = "COMPLETED"
    result["request"] = req
    return result


if __name__ == "__main__":
    try:
        output = json.dumps(run(json.load(sys.stdin)), ensure_ascii=False)
    except (ValueError, TypeError, AttributeError):
        sys.exit("输入或响应格式异常，请检查 JSON、日期和字段类型。")
    except Exception as error:
        sys.exit("行程生成失败，请检查本地环境及服务连接。错误类型：" + type(error).__name__)
    print(output)
