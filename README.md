# NHS Medicine Demand Forecast

Forecasting winter demand for six medicines prescribed in England, to show which months need extra stock.

**Live dashboard:** https://kushsharawat.github.io/nhs-medicine-demand-forecast/

![Dashboard](images/screenshot.png)

## Question

When does demand for winter-sensitive medicines peak, how large is the peak, and which coming months should a supply team plan extra stock for?

## Data

- **Source:** [OpenPrescribing.net](https://openprescribing.net) (Bennett Institute for Applied Data Science, University of Oxford), built on the NHS Business Services Authority's English Prescribing Dataset.
- **Coverage:** prescription items dispensed in the community in England, monthly, October 2021 to September 2026 (60 months).
- **Medicines (BNF chemical codes):** amoxicillin (0501013B0), doxycycline (0501030I0 + 0501030Z0), salbutamol (0301011R0), prednisolone (0603020T0), paracetamol (0407010H0), oseltamivir / Tamiflu (0503040B0).
- **Also:** NHS cost per medicine (last 12 vs prior 12 months) and items by NHS England region (last 12 months).

## Method

1. **Clean and check** (`analysis.py`): no duplicate months, no missing or non-positive values, 60 complete months per medicine.
2. **Describe:** year-on-year change in items and cost, and a seasonal index (each calendar month's average over the last three years divided by the overall average).
3. **Forecast:** two models compared on a 12-month hold-out:
   - Holt-Winters exponential smoothing (damped additive trend, multiplicative seasonality, `statsmodels`)
   - Seasonal-naive baseline (same month last year)

   The model with the lower MAPE is refitted on all 60 months to forecast October 2026 to March 2027, with an approximate 80% range (plus or minus 1.28 standard deviations of past errors).
4. **Flag stock risk:** *High demand* when a forecast month is above the 90th percentile of the last 36 months; *Surge* when it is more than 15% above the month before.
5. **Dashboard** (`index.html`, published with GitHub Pages): an interactive HTML/SVG page. Pick a medicine to see its history and forecast, seasonal pattern, model accuracy and regional split.

## Results

| Medicine | Holt-Winters MAPE | Seasonal-naive MAPE | Model used |
|---|---|---|---|
| Amoxicillin | 7.8% | 8.2% | Holt-Winters |
| Doxycycline | 4.3% | 3.9% | Seasonal naive |
| Oseltamivir | 78.5% | 68.2% | Seasonal naive |
| Paracetamol | 2.9% | 2.3% | Seasonal naive |
| Prednisolone | 3.3% | 4.4% | Holt-Winters |
| Salbutamol | 4.6% | 21.9% | Holt-Winters |

Key findings:

- **Antibiotics peak in winter.** Amoxicillin runs 54% above an average month in December and is forecast to reach about 920,000 items in December 2026 (range 815,000 to 1,024,000), flagged *High demand* and *Surge*. Doxycycline is also flagged for December.
- **Oseltamivir follows flu outbreaks.** Demand in December and January is many times the summer level, but the timing changes each year, so forecast error is high (MAPE about 68%). It is best used as an early-warning signal rather than a quantity.
- **Trends matter as well as seasons.** Salbutamol items fell 17.9% year on year. The seasonal-naive model missed this (MAPE 21.9%) while Holt-Winters, which models trend, kept error to 4.6%.
- **One-off shocks are not predictable from history.** The December 2022 amoxicillin peak (1.53 million items) coincided with that winter's Strep A outbreak and sits far above any other month.
- **Regional split:** the Midlands accounts for the largest share of amoxicillin items (19.6%); North East and Yorkshire leads for paracetamol and oseltamivir.

## Limitations

- Community prescriptions only: no hospital use, and items are not packs held in stock.
- Six medicines, monthly data, national level; regional figures are 12-month totals only.
- The hold-out covers one winter; a rolling back-test over several winters would give a fuller picture of accuracy.

## Run it

```bash
pip install -r requirements.txt
python fetch_data.py        # downloads data/raw/*.csv from the OpenPrescribing API
python analysis.py          # writes outputs/ (forecast, model evaluation, dashboard data)
python build_dashboard.py   # writes index.html (the dashboard)
```

## Files

```
fetch_data.py            download from the OpenPrescribing API
analysis.py              cleaning, seasonality, model comparison, forecast, risk flags
build_dashboard.py       puts the results into the dashboard page
index.html               the dashboard (served by GitHub Pages)
dashboard/template.html  dashboard layout and charts (HTML, CSS, SVG, JavaScript)
data/raw/                national_monthly_items.csv, medicines.csv, regional_items_last_12m.csv
outputs/                 forecast.csv, model_evaluation.csv, dashboard_data.json
images/screenshot.png    dashboard screenshot
```

*An independent portfolio project, not produced by or for the NHS.*

Kushagra, MSc Data Science and Artificial Intelligence, Sheffield Hallam University
