"""Clean the prescribing data, measure seasonality, forecast demand and flag stock risks.

Steps
  1. Clean: parse dates, keep complete months, aggregate items per medicine per month.
  2. Describe: year-on-year growth, seasonal index by calendar month, regional share.
  3. Forecast: compare Holt-Winters exponential smoothing with a seasonal-naive baseline
     on a 12-month hold-out (back-test), using MAPE. The better model per medicine is then
     refitted on all data to forecast the next 6 months with an approximate 80% interval.
  4. Flag risk: a forecast month is 'High demand' if it exceeds the 90th percentile of the
     last 36 months, and a 'Surge' if it is more than 15% above the month before it.

Output: outputs/dashboard_data.json, outputs/model_evaluation.csv, outputs/forecast.csv
"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")
BASE = Path(__file__).parent
RAW = BASE / "data" / "raw"
OUT = BASE / "outputs"
HORIZON = 6
HOLDOUT = 12


def mape(actual, pred):
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    return float(np.mean(np.abs((actual - pred) / actual)) * 100)


def seasonal_naive(train, steps):
    """Forecast each month as the value 12 months earlier."""
    last_year = train.iloc[-12:].values
    return np.array([last_year[i % 12] for i in range(steps)])


def holt_winters(train, steps):
    model = ExponentialSmoothing(train, trend="add", damped_trend=True,
                                 seasonal="mul", seasonal_periods=12).fit(optimized=True)
    return model.forecast(steps).values, model


def load():
    nat = pd.read_csv(RAW / "national_monthly_items.csv", parse_dates=["date"])
    reg = pd.read_csv(RAW / "regional_items_last_12m.csv")
    meds = pd.read_csv(RAW / "medicines.csv")
    # data checks: no duplicate months, no missing or non-positive values, 60 complete months
    before = len(nat)
    nat = nat.drop_duplicates(["medicine", "date"]).dropna(subset=["items"])
    nat = nat[nat["items"] > 0]
    assert len(nat) == before, "duplicate or invalid rows found"
    assert nat.groupby("medicine")["date"].count().eq(nat["date"].nunique()).all(), "missing months"
    return nat, reg, meds


def main():
    OUT.mkdir(exist_ok=True)
    nat, reg, meds = load()
    payload = {"medicines": [], "source": "OpenPrescribing.net (NHSBSA English Prescribing Dataset)",
               "first_month": nat["date"].min().strftime("%Y-%m"),
               "last_month": nat["date"].max().strftime("%Y-%m")}
    evals, forecasts = [], []

    for med, g in nat.groupby("medicine"):
        s = g.set_index("date")["items"].asfreq("MS").interpolate()

        # seasonal index: average items in each calendar month / overall average (last 3 full years)
        recent = s.iloc[-36:]
        idx = (recent.groupby(recent.index.month).mean() / recent.mean()).round(3)

        # back-test on the last 12 months
        train, test = s.iloc[:-HOLDOUT], s.iloc[-HOLDOUT:]
        sn_pred = seasonal_naive(train, HOLDOUT)
        hw_pred, _ = holt_winters(train, HOLDOUT)
        sn_mape, hw_mape = mape(test, sn_pred), mape(test, hw_pred)
        best = "Holt-Winters" if hw_mape < sn_mape else "Seasonal naive"
        evals.append({"medicine": med, "holt_winters_mape": round(hw_mape, 2),
                      "seasonal_naive_mape": round(sn_mape, 2), "selected_model": best})

        # final forecast with the selected model, refitted on all data
        if best == "Holt-Winters":
            fc, model = holt_winters(s, HORIZON)
            resid_sd = float(np.std(s.values - model.fittedvalues.values))
        else:
            fc = seasonal_naive(s, HORIZON)
            resid_sd = float(np.std(test.values - sn_pred))
        fc_dates = pd.date_range(s.index[-1] + pd.offsets.MonthBegin(), periods=HORIZON, freq="MS")
        p90 = float(np.percentile(recent, 90))
        prev = float(s.iloc[-1])
        rows = []
        for d, v in zip(fc_dates, fc):
            flags = []
            if v > p90:
                flags.append("High demand")
            if v > prev * 1.15:
                flags.append("Surge")
            prev = float(v)
            rows.append({"month": d.strftime("%Y-%m"), "forecast": round(float(v)),
                         "lower": round(max(0.0, v - 1.28 * resid_sd)),
                         "upper": round(v + 1.28 * resid_sd), "flags": flags})
            forecasts.append({"medicine": med, **rows[-1], "flags": "; ".join(flags)})

        # regional share of items over the last 12 months
        region = reg[reg["medicine"] == med].set_index("region")["items_last_12m"].sort_values(ascending=False)
        m = meds[meds.medicine == med].iloc[0]
        latest_12 = float(s.iloc[-12:].sum())
        prior_12 = float(s.iloc[-24:-12].sum())

        payload["medicines"].append({
            "name": med,
            "bnf_code": m["bnf_code"],
            "history": [{"month": d.strftime("%Y-%m"), "items": int(v)} for d, v in s.items()],
            "cost_last_12m": int(m["cost_last_12m_gbp"]),
            "cost_yoy_pct": round((m["cost_last_12m_gbp"] / m["cost_prior_12m_gbp"] - 1) * 100, 1),
            "items_last_12m": int(latest_12),
            "yoy_growth_pct": round((latest_12 / prior_12 - 1) * 100, 1),
            "seasonal_index": {int(k): float(v) for k, v in idx.items()},
            "peak_month": int(idx.idxmax()),
            "p90_last_36m": round(p90),
            "forecast": rows,
            "evaluation": evals[-1],
            "regions": [{"region": k, "items": int(v), "share_pct": round(v / region.sum() * 100, 1)}
                        for k, v in region.items()],
        })

    pd.DataFrame(evals).to_csv(OUT / "model_evaluation.csv", index=False)
    pd.DataFrame(forecasts).to_csv(OUT / "forecast.csv", index=False)
    (OUT / "dashboard_data.json").write_text(json.dumps(payload, indent=1))
    print(pd.DataFrame(evals).to_string(index=False))


if __name__ == "__main__":
    main()
