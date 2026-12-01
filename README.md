# DC Housing Finance Agency Portfolio: Where Does Affordable Housing Money Go?

English · [Español](README.es.md)

Exploratory, geographic and insight-driven analysis of the DC Housing Finance Agency (DCHFA) multifamily portfolio: 211 affordable-housing projects, ~28,100 units and $3.18B in original loan balance (loans closed 1991–2021).

Live app: https://dc-housing-finance-portfolio.streamlit.app/ (map, ward comparison, timeline, expiring affordability, filterable table). Run it locally with `streamlit run streamlit_app.py`.

![Static map](reports/figures/13_static_map.png)

## Questions answered

1. In which wards are investments concentrated?
2. Is there an imbalance between Risk Share and Non-Risk Share projects?
3. Which project types dominate?
4. What does the spatial distribution of affordable housing look like?
5. Which part of the portfolio needs attention next?

## Key findings

| # | Insight |
|---|---|
| 1 | Ward 8 holds 40% of all loan dollars ($1.28B), more than Wards 1, 2, 4 and 5 combined. Wards 7 + 8 account for 57% of units and dollars. |
| 2 | Ward 3 has zero DCHFA projects. Wards 1–3 (Northwest) hold just 13% of units. |
| 3 | Risk Share is a legacy niche: 12% of projects and 10% of dollars. It was 46% of closings before 2005 and 2–10% afterwards, with an identical loan-status mix. |
| 4 | Family housing at 60% AMI is the core product (69% of projects). Since 2010, new construction (~45% more debt per unit than preservation) has driven the volume. |
| 5 | Shallow affordability: only ~9% of units are in projects with any ≤30% AMI tier. |
| 6 | Expiring commitments: 81 projects (~11,100 units) are past their compliance period, and 50 more (~6,700 units) reach it within 5 years. |
| 7 | A cross-validated model explains ~65% of the variance in loan size, mostly from units, closing year and building age. |

The full storytelling, recommendations and next steps are at the end of the [notebook](notebooks/dc_hfa_portfolio_analysis.ipynb).

## Interactive maps

GitHub doesn't render interactive maps. Download the HTML files and open them in a browser, or view the notebook on [nbviewer](https://nbviewer.org/).

| File | What it shows |
|---|---|
| [`reports/maps/01_projects_by_status.html`](reports/maps/01_projects_by_status.html) | Every project. Colour = loan status, size = units, popup = project card. Status layers can be switched on and off. |
| [`reports/maps/02_projects_clustered_risk_share.html`](reports/maps/02_projects_clustered_risk_share.html) | MarkerCluster map coloured by Risk Share, plus an optional unit-density heatmap |
| [`reports/maps/03_ward_choropleth.html`](reports/maps/03_ward_choropleth.html) | Choropleth of loan volume by ward (2022 boundaries), with a tooltip per ward |
| [`reports/interactive/projects_by_population_map.html`](reports/interactive/projects_by_population_map.html) | Plotly map: target population, sized by loan |
| [`reports/interactive/loan_volume_by_year.html`](reports/interactive/loan_volume_by_year.html) · [`loan_treemap.html`](reports/interactive/loan_treemap.html) | Interactive timeline and ward → strategy → project treemap |

## Selected charts

| | |
|---|---|
| ![Ward overview](reports/figures/01_ward_overview.png) | ![Timeline](reports/figures/09_closings_timeline.png) |
| ![Loan vs units](reports/figures/05_loan_vs_units.png) | ![Compliance expiry](reports/figures/12_compliance_expiry.png) |

All 14 figures are in [`reports/figures/`](reports/figures/).

## What the analysis covers

1. Loading & profiling: shape, dtypes, missing values, duplicates, descriptive statistics.
2. Cleaning: normalising inconsistent labels (`UC` → *Under Construction*, `NR` → *Non-Risk Share*, `MR5` → *Mid Rise, 5 floors*). Parsing dates, including ranges and a `1914` sentinel. Recovering 17 missing coordinates from projected x/y with an affine fit (hold-out error ≈ 1 m). Removing placeholder duplicates. Splitting scattered-site loans that the source repeats on every building, which removes $162M of double counting.
3. Feature engineering: `loan_per_unit`, `building_age`, `years_since_closing`, `years_to_compliance_end`, `is_risk_share`, simplified occupancy groups (Families / Seniors / Homeless / Mixed / Other), AMI tiers parsed from free text, construction decade, Low / Mid / High-Rise categories, subsidy flags.
4. EDA: ward, status, risk share, construction and building mix; loan and unit distributions; Spearman correlations; time trends.
5. Geography: folium and plotly maps, MarkerCluster, choropleth, heatmap, concentration index (HHI).
6. Modelling: Ridge vs. Random Forest predicting log(loan), with 5-fold CV, baselines and permutation importance.
7. Insights, takeaways, recommendations.

## Project structure

```
dc-housing-finance-portfolio/
├── notebooks/
│   └── dc_hfa_portfolio_analysis.ipynb   # main analysis (executed, with outputs)
├── src/
│   └── hfa_portfolio.py                  # download, cleaning & feature-engineering pipeline
├── tests/
│   └── test_cleaning.py                  # unit tests for the cleaning rules
├── data/
│   ├── raw/                              # downloaded automatically (git-ignored)
│   └── processed/hfa_portfolio_clean.csv # analysis-ready table
├── reports/
│   ├── figures/                          # static PNG charts
│   ├── maps/                             # folium HTML maps
│   └── interactive/                      # plotly HTML charts
├── requirements.txt
├── README.md
└── README.es.md
```

## How to run

```bash
git clone <this-repo>
cd dc-housing-finance-portfolio
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Run the notebook end-to-end (the data downloads on the first run)
jupyter nbconvert --to notebook --execute --inplace notebooks/dc_hfa_portfolio_analysis.ipynb
# ...or open it interactively
jupyter lab notebooks/dc_hfa_portfolio_analysis.ipynb

# Tests
pytest -q
```

The data comes from public endpoints and downloads automatically:
- Portfolio CSV: `https://opendata.dc.gov/api/download/v1/items/f429a8a90a80483cac5896b73142a130/csv?layers=0`
- Ward boundaries (2022): DC GIS `Administrative_Other_Boundaries_WebMercator/MapServer/53`

## Data notes & assumptions

- Privacy: the raw file includes property-manager and sponsor contact names, phone numbers and e-mails. These columns are dropped on load, never displayed and never committed (`data/raw/` is git-ignored).
- Reference date: ages and time-to-expiry use a fixed analysis date (`AS_OF_DATE = 2026-11-16` in `src/hfa_portfolio.py`), so results are reproducible.
- Scattered-site deals: rows that share the same loan amount and sponsor count as one financing. The loan is split evenly across them, and so are the units when every row repeats the same total.
- Loan status reflects the publisher's last update (2024). Some *Under Construction* projects that closed in 2018–2021 may have been completed since then.
- `Original Loan Balance` is the bond/loan amount at closing. It isn't total development cost and it isn't the outstanding balance.

## Tech stack

Python · pandas · numpy · matplotlib · seaborn · plotly · folium · scikit-learn · pytest
