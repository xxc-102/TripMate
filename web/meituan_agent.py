"""调用美团官方 meituan-travel Skill CLI 查询酒旅信息。"""

from datetime import date, timedelta
import json
import re
import os
from travel_config import travel_command, setting
import subprocess
import tempfile
from pathlib import Path




SERVICES = {"自驾": "酒店", "机票": "往返机票和酒店", "高铁/火车": "往返火车票和酒店"}


def service_label(request):
    return SERVICES[request.get("round_trip_mode", "机票")]


def ticket_query(mode, origin, destination, start, end):
    if mode == "自驾":
        return "自驾往返，仅查酒店，不查询任何车票或机票，优先有停车场的酒店，注明停车费用。"
    if not origin or not start or not end:
        return "出发城市或日期缺失，仅查询酒店，说明缺少信息，勿自行推测行程日期或出发地。"
    tickets = ("高铁/火车票，优先高铁动车，注明车次、车站、席别" if mode == "高铁/火车"
               else "机票，注明航班、机场、舱位")
    return (f"只查询以下往返{tickets}。去程：{start} {origin}→{destination}；"
            f"返程：{end} {destination}→{origin}。分别列出发到达时间、单人票价及来源链接，"
            "无法查询时注明未查到，不切换其他交通方式，不编造票价。")


class MeituanTravelAgent:
    """通过官方 CLI 查询交通票务与酒店；Token 从环境变量或 .env 读取。"""

    def search(self, request: dict, itinerary="") -> str:
        token = setting("MEITUAN_TRAVEL_TOKEN")
        if not token:
            raise ValueError("未读取到 MEITUAN_TRAVEL_TOKEN，请检查环境变量或项目根目录 .env。")

        command = travel_command()
        if not command:
            raise RuntimeError(
                "没有找到 mttravel 命令。请先安装美团旅行助手 CLI："
                "npm install --global @meituan-travel/travel-cli"
            )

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

        # CLI 按官方 Skill 约定从 ~/.config/meituan-travel/config.json 读取 Token。
        # 临时 HOME 使 Token 不落入仓库，也不覆盖用户已有 CLI 配置。
        with tempfile.TemporaryDirectory(prefix="tripmate-meituan-") as temp_home:
            config_dir = Path(temp_home) / ".config" / "meituan-travel"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                json.dumps({"key": token}, ensure_ascii=False), encoding="utf-8"
            )
            env = os.environ.copy()
            env["HOME"] = temp_home
            env["USERPROFILE"] = temp_home
            try:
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
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("美团酒旅查询超过 150 秒，请稍后重试。") from exc
            except OSError as exc:
                raise RuntimeError(f"无法启动美团旅行助手 CLI：{exc}") from exc

        output = (result.stdout or "").strip()
        if result.returncode != 0:
            detail = (result.stderr or output or "CLI 未提供错误详情").strip()
            raise RuntimeError(f"美团酒旅查询失败：{detail[:1200]}")
        if not output:
            raise RuntimeError("美团酒旅工具运行成功，但没有返回结果。")
        return compact_offers(output)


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
