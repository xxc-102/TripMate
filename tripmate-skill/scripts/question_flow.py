"""Stateless validation of the answers for one trip. No I/O."""
from datetime import date, timedelta
import re


def opt(label, description):
    return dict(label=label, description=description)


def make_question(title, text, values, multi=False):
    return dict(header=title, question=text, multiSelect=multi,
                options=[opt(*v) if isinstance(v, tuple) else opt(v, v) for v in values])


def ask(stage, missing, prompts):
    return {"status":stage, "missing_fields":list(missing), "questions":list(missing.values()),
            "native_prompts":[{"questions":prompts}] if prompts else []}


def collect(data):
    data = dict(data)
    req = {k: (data.get(k) or "").strip() for k in ("origin","destination","start_date","end_date")}
    solo = data.get("action") == "meituan"
    if data.get("action","plan") not in ("plan","meituan"):
        return {"error":"不支持的操作"}
    missing = {}
    if not req["destination"]:
        missing["destination"] = "想去哪里？"
    if not req["origin"] and (not solo or (data.get("round_trip_mode") != "自驾" and not data.get("hotel_only"))):
        missing["origin"] = "从哪里出发？"
    days = data.get("days")
    if not (req["start_date"] and req["end_date"]) and (type(days) is not int or not 1 <= days <= 60):
        missing["days"] = "计划旅行几天（1–60 天）？"
    if missing:
        return ask("NEED_TRIP_INFO",missing,[])

    if type(days) is int and not 1 <= days <= 60 and not req["start_date"]:
        return ask("NEED_TRIP_INFO",{"days":"请填写 1–60 天。"},[])
    answer = req["start_date"]
    status = {"稍后再填":"skipped","暂未确定日期":"undecided","未确定日期":"undecided"}.get(
        answer, data.get("date_status","unconfirmed"))
    if answer in ("稍后再填","暂未确定日期","未确定日期"):
        req["start_date"] = ""
    flexible = not solo and not req["start_date"] and status in ("undecided","skipped")
    start = end = None
    if flexible:
        req["end_date"] = ""
    else:
        msg = "请在末尾输入框填写出发日期（yyyy-mm-dd）。"
        try:
            start = date.fromisoformat(req["start_date"])
            if start.isoformat() != req["start_date"]:
                raise ValueError
            if req["end_date"]:
                end = date.fromisoformat(req["end_date"])
                span = (end-start).days+1
                if not 1 <= span <= 60 or days is not None and days != span:
                    return ask("NEED_TRIP_INFO",{"days":"请核对日期与天数，含往返当天，限 1–60 天。"},[])
                days = span
            else:
                end = start + timedelta(days=days-1)
            req["end_date"] = end.isoformat()
            status = "confirmed"
        except (ValueError,OverflowError):
            if req["start_date"]:
                msg = "日期无效，请核对起止日期并按 yyyy-mm-dd 填写。"
            q = make_question("出发日期",msg,[("暂未确定日期","继续规划，暂缓天气和机酒"),
                                          ("稍后再填","先规划，后续可补日期")])
            return ask("NEED_DATE",{"start_date":msg},[] if solo else [q])

    prompts = []
    def need(field, title, text, values, multi=False):
        missing[field] = text
        prompts.append(make_question(title,text,values,multi))

    people = data.get("people")
    if type(people) is not int or not 1 <= people <= 50:
        need("people","出行人数","几人出行？其他人数直接填写（1–50）。",["1人","2人","3人","4人"])
    budget = 0 if solo else data.get("budget")
    if budget is None and type(data.get("total_budget")) is int and "people" not in missing:
        budget = data["total_budget"] // people
    if type(budget) is not int or budget < 0:
        if not ("people" in missing and type(data.get("total_budget")) is int):
            need("budget","人均预算","人均预算多少元？也可直接填写。",["1000元","2000元","3000元","5000元"])
    transport = data.get("round_trip_mode")
    if transport == "其他":
        transport = data.get("other_transport")
    transport = {"飞机":"机票","高铁":"高铁/火车","火车":"高铁/火车"}.get(transport,transport)
    if not isinstance(transport,str) or not transport.strip():
        need("round_trip_mode","往返交通","如何往返？其他方式请在末尾填写。",["飞机","高铁","自驾"])
    city = data.get("city_transport")
    city = {"公交或地铁":"公交","地铁":"公交","打车或驾车":"驾车","打车":"驾车","系统推荐":"由系统推荐"}.get(city,city)
    if not solo and city not in ("公交","驾车","步行","由系统推荐"):
        need("city_transport","市内交通","市内主要怎样出行？",["公交或地铁","打车或驾车","步行","由系统推荐"])
    if missing:
        return ask("NEED_TRAVEL_INFO",missing,prompts)
    req.update(days=days,people=people,budget=budget,round_trip_mode=transport,
               include_round_trip=data.get("include_round_trip") is True)
    if solo:
        if data.get("meituan") is not True:
            return ask("NEED_SERVICES",{"meituan":"是否授权美团查询？"},[make_question("美团查询","是否授权本次查询？",["授权查询","取消"])])
        if data.get("hotel_only"):
            req["origin"] = ""
        return {"status":"READY","solo":True,"request":req}
    if type(data.get("include_round_trip")) is not bool:
        fee = {"机票":"机票","高铁/火车":"高铁票","自驾":"燃油、充电及过路费"}.get(transport,"交通费用")
        need("include_round_trip","预算范围",f"人均{budget}元包含往返{fee}吗？",["包含","不包含"])
        return ask("NEED_BUDGET_SCOPE",missing,prompts)

    def values(key):
        raw = data.get(key)
        return [v.strip() for v in (raw if isinstance(raw,list) else [raw]) if isinstance(v,str) and v.strip()]
    pref, special = values("preference"), values("special")
    pace, lodging = values("pace"), values("lodging")
    if not pref:
        need("preference","旅行偏好","喜欢哪些体验？可自填或填不限。",["自然风光","历史人文","当地美食","拍照打卡"],True)
    if not pace and not re.search("轻松|慢游|慢节奏|适中|均衡|紧凑|充实|休闲|不赶", " ".join(pref+special)):
        need("pace","旅行节奏","希望怎样安排行程？",["轻松休闲","适中均衡","紧凑充实","由系统推荐"])
    if not special or ("无特殊要求" in special and len(special)>1):
        need("special","特殊要求","有哪些限制？无特殊要求只能单选。",["不希望早起","避免爬山或长距离步行","尽量减少景点之间的往返","无特殊要求"],True)
    if not lodging and not re.search("民宿|酒店|住宿|青旅"," ".join(pref+special)):
        need("lodging","住宿偏好","偏好哪类住宿？",["经济实惠","舒适型酒店","高品质酒店","无特殊偏好"])
    if missing:
        return ask("NEED_PREFERENCES",missing,prompts)
    if city=="由系统推荐":
        city="驾车" if re.search("少走|轻松|爬山|步行受限|打车"," ".join(pref+special+pace)) else "公交"
    req.update(preference="、".join(pref+pace+lodging+["市内交通偏好："+city]),special="、".join(special))
    data["city_transport"]=city
    conflict = False
    choices={"天气":"weather","机票酒店":"meituan","高德路线":"amap"}
    if "external_services" in data:
        aliases={"天气预报":"天气","高德地图路线":"高德路线","往返机票及酒店":"机票酒店",
                 "往返高铁票及酒店":"机票酒店","酒店查询":"机票酒店"}
        selected=[aliases.get(x,x) for x in values("external_services")]
        conflict=not selected or any(x not in (*choices,"不查询") for x in selected) or ("不查询" in selected and len(selected)>1)
        if not conflict:
            for name,key in choices.items():
                data[key]=name in selected
    if flexible:
        data["weather"]=data["meituan"]=False
    today = date.today()
    covered = 0 if flexible else max(0,(min(end or date.fromisoformat(req["end_date"]),today+timedelta(days=15))-max(today,start)).days+1)
    offers = {}
    notes = []
    if covered:
        offers["天气"] = opt("天气预报",f"预计覆盖 {covered}/{days} 天，以当地实际预报为准")
    else:
        data["weather"] = False
        notes.append("日期未定或超出预报范围，暂缓天气。")
    if not flexible:
        title = {"机票":"往返机票及酒店","高铁/火车":"往返高铁票及酒店"}.get(transport,"酒店查询")
        offers["机票酒店"] = opt(title,"将行程发送给美团，实际报价以服务返回为准")
    else:
        data["meituan"] = False
        notes.append("日期未定，暂缓机酒。")
    if data.get("mainland",True):
        offers["高德路线"] = opt("高德地图路线","查询每日市内交通")
    else:
        data["amap"] = False
    pending = [v for k,v in offers.items() if conflict or type(data.get(choices[k])) is not bool]
    if pending:
        multi = len(pending)>1
        question = "需要哪些外部查询？" + ("可多选，不查询只能单选。" if multi else "")
        q = dict(header="外部查询",question=question+"".join(notes),multiSelect=multi,
                 options=pending+[opt("不查询","不启用本题中的服务")])
        return ask("NEED_SERVICES",{"external_services":q["question"]},[q])
    return {"status":"READY","request":req,"data":data,"date_status":status}
