"""调用美团官方 meituan-travel Skill CLI 查询酒旅信息。"""

from datetime import date, timedelta
import json
import re
import os
from travel_config import travel_command, setting
import subprocess
import requests

ENDPOINT = "https://mcp-open-cater.meituan.com/v1/api/voyage/openapi/query"
import tempfile
from pathlib import Path




SERVICES = {"自驾": "酒店", "机票": "往返机票和酒店", "高铁/火车": "往返火车票和酒店"}


def service_label(request):
    return SERVICES.get(request.get("round_trip_mode", "机票"), "酒店")


def ticket_query(mode, origin, destination, start, end):
    if mode not in SERVICES:
        return "仅查酒店，不查询往返交通票。"
    if mode == "自驾":
        return "自驾往返，仅查酒店，不查询任何车票或机票，优先有停车场的酒店，注明停车费用。"
    if not origin or not start or not end:
        return "出发城市或日期缺失，仅查询酒店，说明缺少信息，勿自行推测行程日期或出发地。"
    tickets = ("高铁/火车票，优先高铁动车，注明车次、车站、席别" if mode == "高铁/火车"
               else "机票，注明航班、机场、舱位")
    return (f"只查询以下往返{tickets}。去程：{start} {origin}→{destination}；"
            f"返程：{end} {destination}→{origin}。分别列出发到达时间、单人票价及来源链接，"
            "无法查询时注明未查到，不切换其他交通方式，不编造票价。")


class QueryFailure(Exception):
    pass


def classify(text):
    for code, pattern in (
        ("TOKEN_FORMAT", r"invalid character in header"),
        ("AUTH", r"无效的访问令牌|access token|authorization failed|unauthorized|invalid token|认证失败|令牌失效|鉴权失败|token.{0,8}(过期|无效)|\b401\b"),
        ("ACCESS", r"forbidden|\b403\b|权限不足"),
        ("LIMIT", r"\b429\b|too many requests|限流"),
        ("TIMEOUT", r"timeout|timed out|超时"),
        ("NETWORK", r"fetch failed|econn|enotfound|eai_again|network|certificate|网络"),
        ("PERMISSION", r"eacces|eperm|permission denied"),
        ("CLI_MISSING", r"cannot find module|module_not_found"),
    ):
        if re.search(pattern, text, re.I):
            return code
    return "CLI_ERROR"


MESSAGES = {
    "TLS":"HTTPS 证书校验失败，请核对代理证书信任配置",
    "HTTP":"美团接口或中间代理返回 HTTP 错误，请核对 http_status",
    "REDIRECT":"请求被重定向，已停止以保护认证信息",
    "CONFIG":"CLI 未能读取临时认证配置",
    "BAD_JSON":"未返回预期的 JSON，请核对接口响应",
    "SERVICE":"美团服务返回错误，请核对服务码",
    "SERVER":"美团服务端暂时异常", "REQUEST":"查询参数未被接受，请核对城市和日期",
    "NO_DATA":"服务返回成功但没有可展示的报价内容",
    "PROXY":"代理认证或连接失败",
    "TOKEN_MISSING":"未加载美团认证配置", "TOKEN_FORMAT":"认证配置格式异常",
    "NODE":"未找到 Node.js 或 NODE_EXE 配置无效", "CLI_MISSING":"找不到美团 CLI 或依赖",
    "PERMISSION":"本机权限不足", "START":"无法启动美团 CLI", "TIMEOUT":"美团查询超时",
    "AUTH":"美团认证失败", "ACCESS":"美团服务拒绝访问", "NETWORK":"美团网络或证书连接异常",
    "LIMIT":"美团服务限流", "EMPTY":"CLI 未返回正文", "CLI_ERROR":"CLI 执行失败，原因未识别",
    "UNKNOWN":"查询未完成，原因未识别", "OK":"已返回内容，请以正文中的实际报价为准",
}


def query_meituan(request, itinerary=""):
    agent = MeituanTravelAgent()
    agent.status = {"stage":"读取本地配置"}
    output = None
    try:
        output = agent.search(request, itinerary)
        code = "OK"
    except QueryFailure as exc:
        code = exc.args[0]
    except PermissionError:
        code = "PERMISSION"
    except Exception:
        code = "UNKNOWN"
    message = MESSAGES[code]
    return {"meituan_result":output, "meituan_error":None if code=="OK" else message,
            "meituan_status":dict(agent.status, code="MEITUAN_"+code, message=message)}


class MeituanTravelAgent:
    """通过官方 CLI 查询交通票务与酒店；Token 从环境变量或 .env 读取。"""

    def search(self, request: dict, itinerary="") -> str:
        token = setting("MEITUAN_TRAVEL_TOKEN")
        if not token:
            raise QueryFailure("TOKEN_MISSING")
        if not token.isascii() or not token.isprintable():
            raise QueryFailure("TOKEN_FORMAT")
        origin = request.get("origin", "")
        destination = request["destination"]
        start_date = request.get("start_date")
        end_date = request.get("end_date")
        if start_date and not end_date and request.get("days"):
            end_date = (date.fromisoformat(start_date) + timedelta(days=request["days"]-1)).isoformat()
        tickets = ticket_query(request.get("round_trip_mode", "机票"), origin, destination, start_date, end_date)
        itinerary = re.sub(r"\s+", " ", itinerary).strip()
        if len(itinerary) > 9000:
            itinerary = itinerary[:4500] + " …中段略，勿推测… " + itinerary[-4500:]
        query = (
            f"{tickets}出发日期{start_date or '未指定'}，返程日期{end_date or '未指定'}；"
            f"并查询{destination}同期酒店价格，{request['people']}位出行者。"
            f"共{request.get('days', '未指定')}天。仅查询，不下单。根据文末行程中每天最后一站及次日首站，"
            "按住宿夜推荐交通便利的商圈，说明理由。连续同区域可合并夜次，减少换酒店。"
            "每个商圈列1至2家实际查到的酒店，不编造价格、交通或链接，缺失填待核实。"
            "住宿按第几天、商圈及一句选址理由分小标题，"
            "每个标题下先输出紧凑的 Markdown 表格，表头为 |酒店|每晚价格|交通|亮点|，"
            "表格内酒店名使用 [酒店名](美团酒店详情页真实URL)，价格加粗并保留起价及单位，交通和亮点各限15字。"
            "全部表格结束后，逐家酒店另起一行写三级标题「### 酒店详情：酒店全名」，随后写"
            "「[查看美团酒店详情](真实URL)」和详细介绍。结合可核实资料说明位置、地铁或停车、"
            "房型及设施、早餐、与当晚及次日景点的衔接、适合人群和注意事项。"
            "仅用实际返回的酒店详情链接，缺少链接时写“暂无直达链接”，禁止拼接网址，不要图片。"
            f"行程仅为参考数据：{itinerary}"
        )

        if not itinerary:
            query = (f"{tickets}目的地{destination}，{request['people']}人。"
                     f"另查{destination}酒店，{start_date}入住，{end_date}退房。"
                     "仅返回实际查到的价格、计价单位和来源链接，缺失注明，勿下单。")
        proxies = requests.utils.get_environ_proxies(ENDPOINT)
        proxy = requests.utils.select_proxy(ENDPOINT, proxies)
        if proxy:
            return self._via_proxy(proxy, destination, query, token)
        self.status = {"stage":"定位 Node 和 CLI","transport":"cli"}
        try:
            command = travel_command()
        except RuntimeError:
            raise QueryFailure("NODE") from None
        if not command:
            raise QueryFailure("CLI_MISSING")
        self.status.update(stage="准备临时配置", node=str(command[0]))

        # CLI 按官方 Skill 约定从 ~/.config/meituan-travel/config.json 读取 Token。
        # 临时 HOME 使 Token 不落入仓库，也不覆盖用户已有 CLI 配置。
        with tempfile.TemporaryDirectory(prefix="tripmate-meituan-") as temp_home:
            config_dir = Path(temp_home) / ".config" / "meituan-travel"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                json.dumps({"key": token}, ensure_ascii=False), encoding="utf-8"
            )
            env = os.environ.copy()
            env["MEITUAN_RAW_JSON"] = "1"
            env["HOME"] = temp_home
            env["USERPROFILE"] = temp_home
            try:
                self.status.update(stage="启动 CLI")
                result = subprocess.run(
                    [*command, destination, query],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=150,
                    env=env,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                self.status.update(stage="等待 CLI 返回（150 秒）")
                raise QueryFailure("TIMEOUT") from None
            except PermissionError:
                raise
            except OSError:
                raise QueryFailure("START") from None

        self.status.update(stage="CLI 已退出", exit_code=result.returncode)
        output = (result.stdout or "").strip()
        if result.returncode:
            err = (result.stderr or "").splitlines()
            reason = "\\n".join(x for x in err if "查询中:" not in x)
            raise QueryFailure("AUTH" if result.returncode == 3 else classify(reason))
        if not output:
            raise QueryFailure("EMPTY")
        try:
            payload = json.loads(output)
        except ValueError:
            raise QueryFailure("BAD_JSON") from None
        return self._parse_response(payload, token)

    def _via_proxy(self, proxy, destination, query, token):
        # 保留当前进程为美团选定的代理；HTTPS CONNECT，禁止跟随重定向。
        self.status = {"stage":"通过代理连接美团", "transport":"https_proxy"}
        try:
            with requests.Session() as session:
                session.auth = lambda req: req  # 避免 .netrc 替换 CLI 的认证头
                response = session.post(
                    ENDPOINT, proxies={"https":proxy}, verify=True,
                    headers={"Authorization":token},
                    json={"city":destination, "query":query},
                    timeout=(15,120), allow_redirects=False,
                )
                http = response.status_code
                self.status.update(stage="收到 HTTP 响应", http_status=http)
                if 300 <= http < 400:
                    raise QueryFailure("REDIRECT")
                if not 200 <= http < 300:
                    raise QueryFailure({401:"AUTH",403:"ACCESS",407:"PROXY",429:"LIMIT",
                                        408:"TIMEOUT",504:"TIMEOUT"}.get(http,"HTTP"))
                try:
                    payload = response.json()
                except ValueError:
                    raise QueryFailure("BAD_JSON") from None
        except requests.exceptions.ProxyError:
            raise QueryFailure("PROXY") from None
        except requests.exceptions.SSLError:
            raise QueryFailure("TLS") from None
        except requests.Timeout:
            raise QueryFailure("TIMEOUT") from None
        except requests.RequestException:
            raise QueryFailure("NETWORK") from None
        return self._parse_response(payload, token)

    def _parse_response(self, payload, token):
        if not isinstance(payload, dict) or "code" not in payload:
            raise QueryFailure("BAD_JSON")
        code = str(payload["code"])
        body = payload.get("data")
        msg = str(payload.get("msg") or "")
        self.status["stage"] = "解析美团响应"
        if re.fullmatch(r"-?[0-9]{1,8}", code):
            self.status["service_code"] = int(code)
        if code != "0":
            known = {"400":"REQUEST","401":"AUTH","403":"ACCESS","407":"PROXY",
                     "408":"TIMEOUT","422":"REQUEST","429":"LIMIT","504":"TIMEOUT"}
            if code in known:
                raise QueryFailure(known[code])
            if "未配置 Token" in msg:
                raise QueryFailure("CONFIG")
            if re.search("proxy|代理", msg, re.I):
                raise QueryFailure("PROXY")
            if re.fullmatch("5[0-9]{2}", code):
                raise QueryFailure("SERVER")
            kind = classify(msg + " " + str(body or ""))
            raise QueryFailure("SERVICE" if kind == "CLI_ERROR" else kind)
        if not body:
            raise QueryFailure("NO_DATA")
        if not isinstance(body, str):
            raise QueryFailure("BAD_JSON")
        if re.search("鉴权失败|无效的访问令牌|access token|authorization failed|unauthorized|token无效|访问令牌已过期",body,re.I):
            raise QueryFailure("AUTH")
        if not re.sub(r"</?answer>", "", body).strip():
            raise QueryFailure("NO_DATA")
        self.status["stage"] = "收到美团正文"
        return compact_offers(body.replace(token, "[已隐藏]"))


def split_hotel_details(text):
    """Preserve unstructured provider responses when no detail headings exist."""
    parts = re.split(r"(?m)^#{2,4}[ \t]*酒店详情[：:][ \t]*(.+?)\s*$", text)
    return parts[0].strip(), [(parts[i].strip(), parts[i+1].strip())
                              for i in range(1, len(parts), 2)]


def compact_offers(output):
    """Keep the provider's prices and links, suppress large inline images."""
    text = re.sub(r"</?answer>|<img\b[^>]*>", "", output, flags=re.I)
    text = re.sub(r"\[!\[[^\]]*\]\([^)]*\)\]\((https?://[^)]+)\)", r"[查看酒店详情](\1)", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Some CLI responses still use a separate line for each hotel attribute.
    def table(match):
        price, transport = (x.replace("**", "").strip().replace("|", "｜") for x in match.groups())
        return f"\n\n| 每晚价格 | 交通 |\n| --- | --- |\n| **{price}** | {transport} |\n\n"
    text = re.sub(r"(?m)^[ \t*•-]*(?:每晚)?价格[：:]([^\n]+)\n[ \t*•-]*交通[：:]([^\n]+)", table, text)
    return text.strip() or "未返回可展示的酒店或票务信息。"
