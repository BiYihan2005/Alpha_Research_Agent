# 开发约定

## 不能破坏的边界

1. 模型只提出假设和公式。校验、计算、判定和报告数字都由代码产生。
2. 公式只能经过 `dsl/validator.py` 和 `dsl/parser.py` 执行。不要使用 `eval`，也不要增加旁路。
3. 因子计算只写在 Python 里。`web/` 只负责显示。
4. 方向和参数在看到结果之前确定。不要增加“自动翻转符号”之类的功能。
5. 不要为了让某个示例通过而修改阈值。要改 `EvalSpec`，先换一批种子重跑 `scripts/calibrate.py`，并更新 `docs/method.md`。
6. 合成数据和预计算结果必须在界面和报告中标明。

## 提交前

```bash
pytest -q
python scripts/run_demo.py --rounds 3
```

- 修改计算逻辑时，更新 `ENGINE_VERSION`，否则旧结果会被错误复用。
- 修复缺陷时，先写一个会失败的测试。
- 不提交 `.env`、数据库、私有行情或未授权数据。

结构说明见 [docs/architecture.md](docs/architecture.md)。
