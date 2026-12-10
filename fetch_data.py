"""Download monthly NHS England prescribing data from the OpenPrescribing API.

Source: OpenPrescribing.net (Bennett Institute for Applied Data Science, University of Oxford),
built on the NHS Business Services Authority's English Prescribing Dataset (primary care).

Outputs (in data/raw/):
  national_monthly_items.csv   - England-wide prescription items per medicine per month
  medicines.csv                - BNF codes, and total cost for the last 12 and prior 12 months
  regional_items_last_12m.csv  - items per NHS England region over the latest 12 months
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

API = "https://openprescribing.net/api/1.0"
OUT = Path(__file__).parent / "data" / "raw"

# BNF chemical codes (checked with the OpenPrescribing /bnf_code/ search).
# Chosen because demand is seasonal or matters for winter and pandemic preparedness.
MEDICINES = {
    "Amoxicillin": ("0501013B0", "Amoxicillin"),                  # most-prescribed antibiotic
    "Doxycycline": ("0501030I0,0501030Z0", "Doxycycline hyclate + monohydrate"),  # antibiotic
    "Salbutamol": ("0301011R0", "Salbutamol"),                    # reliever inhaler
    "Prednisolone": ("0603020T0", "Prednisolone"),                # steroid for asthma/COPD flare-ups
    "Paracetamol": ("0407010H0", "Paracetamol"),                  # pain and fever
    "Oseltamivir": ("0503040B0", "Oseltamivir phosphate"),        # Tamiflu: flu seasons and pandemics
}


def get_json(path, **params):
    params["format"] = "json"
    url = f"{API}/{path}/?{urllib.parse.urlencode(params)}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.loads(r.read().decode())
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    national, meds, regional = [], [], []
    for label, (code, name) in MEDICINES.items():
        rows = sorted(get_json("spending", code=code), key=lambda r: r["date"])
        national += [{"medicine": label, "date": r["date"], "items": r["items"]} for r in rows]
        costs = [r["actual_cost"] for r in rows]
        meds.append({"medicine": label, "bnf_code": code, "bnf_name": name,
                     "cost_last_12m_gbp": round(sum(costs[-12:])),
                     "cost_prior_12m_gbp": round(sum(costs[-24:-12]))})

        reg = get_json("spending_by_org", org_type="regional_team", code=code)
        last12 = sorted({r["date"] for r in reg})[-12:]
        totals = {}
        for r in reg:
            if r["date"] in last12:
                region = r["row_name"].replace(" COMMISSIONING REGION", "").title()
                totals[region] = totals.get(region, 0) + r["items"]
        regional += [{"medicine": label, "region": k, "items_last_12m": v} for k, v in totals.items()]
        print(f"{label}: {len(rows)} months")
        time.sleep(1)

    pd.DataFrame(national).to_csv(OUT / "national_monthly_items.csv", index=False)
    pd.DataFrame(meds).to_csv(OUT / "medicines.csv", index=False)
    pd.DataFrame(regional).to_csv(OUT / "regional_items_last_12m.csv", index=False)


if __name__ == "__main__":
    main()
