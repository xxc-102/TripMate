"""按固定比例拆分旅行预算的本地预算 Agent。"""


class BudgetAgent:
    """将人均预算换算为团队预算及分类参考额度。"""

    CATEGORIES = {"住宿": 0.30, "交通": 0.20, "餐饮": 0.25, "门票与体验": 0.15, "机动备用": 0.10}

    def estimate(self, request: dict) -> dict:
        per_person = request["budget"]
        total = per_person * request["people"]
        return {
            "per_person": per_person,
            "total": total,
            "per_day": round(per_person / request["days"]),
            "categories": {name: round(total * share) for name, share in self.CATEGORIES.items()},
        }
