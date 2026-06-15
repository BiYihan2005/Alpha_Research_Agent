from alpha_agent.data.loader import load_ohlcv_csv
from alpha_agent.data.sample_generator import generate_sample_data
from alpha_agent.dsl.operators import delay, rank, ts_corr, ts_mean


def sample_data(tmp_path):
    path = tmp_path / "sample.csv"
    generate_sample_data(path, days=40, assets=8)
    return load_ohlcv_csv(path)


def test_rank_delay_ts_mean(tmp_path):
    data = sample_data(tmp_path)
    r = rank(data["close"])
    assert r.notna().any()
    assert r.groupby(level="date").max().le(1).all()
    d = delay(data["close"], 1)
    assert d.isna().sum() >= 8
    m = ts_mean(data["close"], 5)
    assert m.notna().any()


def test_ts_corr(tmp_path):
    data = sample_data(tmp_path)
    corr = ts_corr(data["return"], data["volume"], 10)
    assert corr.index.equals(data.index)
    assert corr.notna().any()
