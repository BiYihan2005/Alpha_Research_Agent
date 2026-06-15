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
        best = df.iloc[0].to_dict() if not df.empty else {}
        accepted = df[df["status"] == "accepted"] if not df.empty and "status" in df else pd.DataFrame()

        lines = [
            "# Alpha Research Agent 实验报告",
            "",
            f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## 0. 运行上下文",
            f"- 数据源提供器：{(data_context or {}).get('provider', 'sample')}",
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
        lines.extend(["", "## 4. 因子评价结果排行榜"])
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
                "icir_5d": "5日ICIR",
                "group_return_spread_5d": "5日分组收益差",
                "turnover": "换手率",
                "valid_ratio": "有效覆盖率",
                "complexity_score": "复杂度",
                "max_corr_with_existing": "与已入库因子最大相关性",
                "final_score": "综合评分",
            }
            table = df[display_cols].round(4).rename(columns=column_labels)
            lines.append(_markdown_table(table))
        lines.extend(["", "## 5. 通过/失败原因"])
        for result in results:
            reasons = "; ".join(result.get("failure_reasons") or ["通过质量门槛"])
            lines.append(f"- `{result['factor_name']}`: {result['status']}，{reasons}")
        lines.extend(["", "## 6. 最佳因子解释"])
        if best:
            lines.append(f"`{best.get('factor_name')}` 综合评分最高，公式为 `{best.get('formula')}`。")
            lines.append("综合评分仅用于研究排序，不代表真实投资收益。")
        lines.extend(["", "## 7. 入库因子"])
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
                "- 数据源：本地 sample CSV",
                "- 存储：SQLite",
                "- 声明：仅用于研究流程演示与因子实验记录，不构成投资建议。",
                "",
            ]
        )
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path
