"""调用美团官方 meituan-travel Skill CLI 查询酒旅信息。"""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from dotenv import load_dotenv


class MeituanTravelAgent:
    """通过官方 CLI 查询机票与酒店；Token 只从本地 .env 读取。"""

    def search(self, request: dict) -> str:
        load_dotenv()
        token = os.getenv("MEITUAN_TRAVEL_TOKEN", "").strip()
        if not token:
            raise ValueError("未读取到 MEITUAN_TRAVEL_TOKEN，请检查项目根目录 .env。")

        executable = shutil.which("mttravel") or shutil.which("mttravel.cmd")
        if not executable:
            raise RuntimeError(
                "没有找到 mttravel 命令。请先安装美团旅行助手 CLI："
                "npm install --global @meituan-travel/travel-cli"
            )

        origin = request.get("origin", "")
        destination = request["destination"]
        start_date = request.get("start_date", "未指定")
        end_date = request.get("end_date", "未指定")
        query = (
            f"查询从{origin or '出发地未指定'}到{destination}的机票，"
            f"出发日期{start_date}，返程日期{end_date}；"
            f"并查询{destination}同期酒店价格，{request['people']}位出行者。"
            "请返回真实可查的价格和对应来源链接；不提供的信息请明确说明。"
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
                    [executable, destination, query],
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
        return output
