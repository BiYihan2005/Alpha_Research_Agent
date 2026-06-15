# Alpha Research Agent 实验报告示例

> This is an example report generated from synthetic sample data. The numbers are for pipeline illustration only and should not be interpreted as evidence of a tradable factor.

生成时间：2026-06-15 02:46:02

---

## 1. 研究问题

构造一个价量背离类因子，用来预测未来 5 日横截面收益。

---

## 2. 结构化投资假设

- **假设**：短期价格上涨但成交量未同步放大的股票可能存在上涨质量不足，未来收益可能反转。
- **因子族**：`price_volume_divergence`
- **预期方向**：`negative`
- **持有期**：`5d`
- **经济机制**：价格变化与成交活跃度之间的背离可能反映趋势质量不足、资金分歧或短期过度反应。

---

## 3. 数据与字段覆盖

- 数据源提供器：`sample`
- 数据性质：synthetic OHLCV panel
- 可用字段：`amount`, `close`, `high`, `industry`, `low`, `market_cap`, `open`, `return`, `volume`, `vwap`
- 匹配字段：`close`, `return`, `volume`
- 缺失字段：无

---

## 4. 灵感来源

| idea_id | source_type | source_name | title |
|---|---|---|---|
| `user_08103cd1` | `user` | `user_input` | 用户观点：价量背离 |

---

## 5. 候选因子公式

| name | formula | intuition |
|---|---|---|
| `pv_divergence_001` | `-rank(ts_delta(close, 5)) * rank(volume / ts_mean(volume, 20))` | 近期价格变化与异常成交量的组合 |
| `volume_dryup_002` | `rank(ts_delta(close, 5)) - rank(ts_rank(volume, 20))` | 价格变化与成交量排名背离 |
| `vwap_pressure_003` | `-rank((close - vwap) / vwap) * rank(ts_mean(volume, 10))` | 收盘价相对 VWAP 的压力与成交活跃度 |
| `return_volume_corr_004` | `-rank(ts_corr(return, volume, 10))` | 收益与成交量短期相关性 |
| `low_vol_reversal_005` | `-rank(ts_delta(close, 3)) * rank(ts_std_dev(return, 10))` | 波动条件下的短期反转 |

---

## 6. 因子评价结果排行榜

| 因子名称 | 状态 | 5日平均RankIC | 5日ICIR | 5日分组收益差 | 换手率 | 有效覆盖率 | 复杂度 | 与已入库因子最大相关性 | 综合评分 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `low_vol_reversal_005` | accepted | 0.3354 | 1.7354 | -0.0245 | 0.4765 | 0.9583 | 7.0 | 0.2721 | 0.4894 |
| `volume_dryup_002` | accepted | -0.2554 | -1.2482 | 0.0205 | 0.6991 | 0.9250 | 6.0 | 0.0211 | 0.3561 |
| `pv_divergence_001` | accepted | 0.2480 | 1.2037 | -0.0199 | 0.7067 | 0.9250 | 8.0 | 0.0000 | 0.3399 |
| `return_volume_corr_004` | accepted | 0.0292 | 0.1469 | -0.0018 | 0.2719 | 0.9583 | 3.5 | 0.0381 | 0.0720 |
| `vwap_pressure_003` | rejected | -0.0039 | -0.0175 | 0.0007 | 0.5420 | 0.9667 | 7.5 | 0.0203 | 0.0010 |

---

## 7. 通过与失败原因

- `pv_divergence_001`：accepted，通过质量门槛。
- `volume_dryup_002`：accepted，通过质量门槛。
- `vwap_pressure_003`：rejected，`abs(mean_rank_ic_5d) < 0.01`; `abs(icir_5d) < 0.1`。
- `return_volume_corr_004`：accepted，通过质量门槛。
- `low_vol_reversal_005`：accepted，通过质量门槛。

---

## 8. 最佳候选解释

`low_vol_reversal_005` 在本次 synthetic sample run 中综合评分最高，公式为：

```text
-rank(ts_delta(close, 3)) * rank(ts_std_dev(return, 10))
```

它把短期价格变化与近期收益波动结合起来，更接近“波动条件下的短期反转”而不是纯粹的价量背离。因此它虽然在本轮指标中排名较高，但仍需要进一步检查其是否偏离原始研究问题。

---

## 9. 研究局限

1. 本报告使用 synthetic sample data，不能验证真实市场有效性。
2. 当前评价没有加入交易成本、滑点和组合约束。
3. 行业和市值中性化尚未系统比较。
4. 未做滚动样本外验证。
5. 综合评分只是研究排序工具，不代表真实收益。

---

## 10. 下一轮迭代计划

- 对通过因子做行业中性化版本；
- 比较 1d、5d、10d 持有期稳定性；
- 增加样本外时间切分；
- 对 accepted factors 做相关性聚类，减少重复表达式；
- 在真实 point-in-time 数据上重新评估。
