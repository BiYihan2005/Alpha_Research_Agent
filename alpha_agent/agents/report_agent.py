"""Markdown report generation."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd


def _markdown_table(df: pd.DataFrame) -> str:
    """Render a small DataFrame as a Markdown table without extra dependencies."""
    if df.empty:
        return ""
    headers = list(df.columns)
    rows = []
    rows.append("| " + " | ".join(headers) + " |")
    rows.append("| " + " | ".join(["---"] * len(headers)) + " |")
    for _, row in df.iterrows():
        values = [str(row[col]) for col in headers]
        rows.append("| " + " | ".join(values) + " |")
    return "\n".join(rows)


class ReportAgent:
    """Write a structured Markdown report for one research loop."""

    def write_report(
        self,
        research_goal: str,
        hypothesis: dict,
        candidates: list[dict],
        results: list[dict],
        feishu_status: dict | None = None,
        data_context: dict | None = None,
        idea_cards: list[dict] | None = None,
        operator_context: dict | None = None,
        path: str | Path = "reports/latest_report.md",
    ) -> Path:
        report_path = Path(path)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        df = pd.DataFrame(results).sort_values("final_score", ascending=False) if results else pd.DataFrame()
        accepted = df[df["status"] == "accepted"] if not df.empty and "status" in df else pd.DataFrame()
        best = accepted.iloc[0].to_dict() if not accepted.empty else {}
        provider = (data_context or {}).get("provider", "未指定")
        notice = "> 本报告仅用于记录研究流程，不构成投资建议。"
        if provider == "sample":
            notice += (
                "样本为合成数据，生成器将前 5 日对数收益之和乘以 -0.35 加入当日对数收益。"
                "反转因子的 RankIC 会受这一设定影响，不能据此推断真实市场表现。"
            )

        lines = [
            "# Alpha Research Agent 实验报告",
            "",
            notice,
            "",
            f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## 0. 运行上下文",
            f"- 数据源提供器：{provider}",
            f"- 字段覆盖情况：{(data_context or {}).get('field_coverage', {})}",
            f"- 灵感来源：{[card.get('source_name') for card in (idea_cards or [])]}",
            f"- 算子覆盖情况：{operator_context or {}}",
            "",
            "## 1. 本轮研究目标",
            research_goal,
            "",
            "## 2. 结构化投资假设",
            f"- 假设：{hypothesis.get('hypothesis', '')}",
            f"- 因子族：{hypothesis.get('factor_family', '')}",
            f"- 预期方向：{hypothesis.get('expected_direction', '')}",
            f"- 持有期：{hypothesis.get('holding_period', '')}",
            "",
            "## 3. 候选因子列表",
        ]
        for item in candidates:
            lines.append(f"- `{item['name']}`: `{item['formula']}`")
        lines.extend(["", "## 3.1 使用的灵感卡片"])
        for card in idea_cards or []:
            lines.append(f"- `{card.get('idea_id')}` [{card.get('source_type')}:{card.get('source_name')}]: {card.get('title')}")
        lines.extend(["", "## 4. 因子评价结果排行榜", ""])
        if df.empty:
            lines.append("无可展示结果。")
        else:
            display_cols = [
                "factor_name",
                "status",
                "mean_rank_ic_5d",
                "icir_5d",
                "group_return_spread_5d",
                "turnover",
                "valid_ratio",
                "complexity_score",
                "max_corr_with_existing",
                "final_score",
            ]
            column_labels = {
                "factor_name": "因子名称",
                "status": "状态",
                "mean_rank_ic_5d": "5日平均RankIC",
                "icir_5d": "5日RankIC均值与标准差之比",
                "group_return_spread_5d": "5日分组收益差（方向调整后）",
                "turnover": "最高组成员更替率",
                "valid_ratio": "有效覆盖率",
                "complexity_score": "复杂度",
                "max_corr_with_existing": "与本轮先前通过因子的最大绝对相关性",
                "final_score": "综合评分",
            }
            table = df[display_cols].round(4).rename(columns=column_labels)
            lines.append(_markdown_table(table))
        lines.extend(["", "## 5. 通过/失败原因"])
        for result in results:
            reasons = "; ".join(result.get("failure_reasons") or ["通过质量门槛"])
            lines.append(f"- `{result['factor_name']}`: {result['status']}，{reasons}")
        lines.extend(["", "## 6. 通过筛选的最高分因子"])
        if best:
            lines.append(f"`{best.get('factor_name')}` 在通过筛选的因子中综合评分最高，公式为 `{best.get('formula')}`。")
            lines.append("综合评分仅用于研究排序，不代表真实投资收益。")
        else:
            lines.append("本轮无符合条件的因子。")
        lines.extend(["", "## 7. 本轮通过筛选的因子"])
        if accepted.empty:
            lines.append("本轮没有因子通过质量门槛。")
        else:
            for _, row in accepted.iterrows():
                lines.append(f"- `{row['factor_name']}`")
        lines.extend(
            [
                "",
                "## 8. 下一轮优化建议",
                "- 尝试行业/市值中性化后重新评估。",
                "- 对通过因子做样本外和不同持有期稳定性检查。",
                "- 对高相关候选因子做合并或删除。",
                "",
                "## 9. 飞书归档状态",
                str(feishu_status or {"enabled": False}),
                "",
                "## 10. 本地运行信息",
                f"- 数据源：{provider}",
                "- 存储：SQLite 记录本轮全部候选，含未通过筛选的因子。",
                "",
            ]
        )
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path
