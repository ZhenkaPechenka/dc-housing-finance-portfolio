"""Data loading, cleaning and feature engineering for the DC Housing Finance
Agency (DCHFA) portfolio dataset published on Open Data DC.

The notebook imports everything from here so that the analysis stays readable
and the cleaning rules can be unit-tested on their own.
"""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- #
# Paths and sources
# --------------------------------------------------------------------------- #
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

RAW_CSV = RAW_DIR / "hfa_portfolio.csv"
WARDS_GEOJSON = RAW_DIR / "dc_wards_2022.geojson"

PORTFOLIO_URL = (
    "https://opendata.dc.gov/api/download/v1/items/"
    "f429a8a90a80483cac5896b73142a130/csv?layers=0"
)
# DC GIS "Ward - 2022" feature layer, requested as GeoJSON in WGS84.
WARDS_URL = (
    "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/"
    "Administrative_Other_Boundaries_WebMercator/MapServer/53/query"
    "?where=1%3D1&outFields=NAME,WARD&outSR=4326&f=geojson"
)

# Fixed reference date so ages / "years until expiry" are reproducible.
AS_OF_DATE = pd.Timestamp("2026-11-16")
# Dates before this are placeholders (the agency's bond programme starts later).
SENTINEL_DATE_CUTOFF = pd.Timestamp("1950-01-01")

# --------------------------------------------------------------------------- #
# Column handling
# --------------------------------------------------------------------------- #
COLUMN_MAP = {
    "OBJECTID": "object_id",
    "Projects": "project",
    "Ward": "ward_raw",
    "Units": "units",
    "Year Built": "year_built",
    "Address": "address",
    "Zipcode": "zipcode",
    "Management Company": "management_company",
    "Sponsored By": "sponsor",
    "Bondholder": "bondholder",
    "Loan Status (Bonds Redeemed / Active / Recently Converted)": "loan_status_raw",
    "Risk Share / Non Risk Share": "risk_share_raw",
    "Renovation / New Construction Year": "renovation_year",
    "Building Type": "building_type_raw",
    "Construction Type": "construction_type_raw",
    "Occupancy Type": "occupancy_type",
    "Subsidized Programs": "subsidized_programs",
    "Loan Closing Date": "loan_closing_date",
    "Original Loan Balance": "original_loan_balance",
    "Maturity Date": "maturity_date_raw",
    "Compliance Period End Date": "compliance_end_date",
    "Asset Manager": "asset_manager",
    "MAR_LATITUDE": "latitude",
    "MAR_LONGITUDE": "longitude",
    "MARID": "mar_id",
    "x": "x_md_spcs",
    "y": "y_md_spcs",
}

# Personal contact details (names, phone numbers, e-mails) and pure system
# fields are not needed for the analysis and are dropped on load.
DROP_COLUMNS = [
    "Property Manager Contact",
    "Sponsory Contact",
    "City",
    "State",
    "GlobalID",
    "EditDate",
]


# --------------------------------------------------------------------------- #
# Download / load
# --------------------------------------------------------------------------- #
def download_data(force: bool = False) -> None:
    """Download the portfolio CSV and the 2022 ward boundaries if missing."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for url, target in [(PORTFOLIO_URL, RAW_CSV), (WARDS_URL, WARDS_GEOJSON)]:
        if force or not target.exists():
            print(f"Downloading {target.name} ...")
            urllib.request.urlretrieve(url, target)
        else:
            print(f"Found {target.name} (skip download)")


def load_raw(path: Path = RAW_CSV) -> pd.DataFrame:
    """Read the raw CSV exactly as published (the file starts with a BOM)."""
    return pd.read_csv(path, encoding="utf-8-sig")


def load_wards(path: Path = WARDS_GEOJSON, step: int = 3, decimals: int = 5) -> dict:
    """Ward polygons as GeoJSON, lightly simplified for web maps.

    Keeps every `step`-th vertex (plus the closing one) and rounds to
    `decimals` (~1 m), which cuts the embedded map size by ~3x without a
    visible change at city zoom."""
    geo = json.loads(Path(path).read_text())

    def thin(ring):
        pts = ring[::step]
        if pts[-1] != ring[-1]:
            pts.append(ring[-1])
        return [[round(x, decimals), round(y, decimals)] for x, y in pts]

    for f in geo["features"]:
        g = f["geometry"]
        if g["type"] == "Polygon":
            g["coordinates"] = [thin(r) for r in g["coordinates"]]
        else:
            g["coordinates"] = [[thin(r) for r in poly] for poly in g["coordinates"]]
    return geo


# --------------------------------------------------------------------------- #
# Small normalisation helpers
# --------------------------------------------------------------------------- #

def redact_contacts(s: pd.Series) -> pd.Series:
    """Remove e-mail addresses and US phone numbers from free text, then tidy leftover separators."""
    out = s.str.replace(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "", regex=True)
    out = out.str.replace(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b", "", regex=True)
    return out.str.replace(r"[\s,;]+$", "", regex=True).str.replace(r"\s{2,}", " ", regex=True).str.strip()


def _norm_text(s: pd.Series) -> pd.Series:
    """Lower-case, collapse whitespace; keeps NaN as NaN."""
    return s.astype("string").str.strip().str.lower().str.replace(r"\s+", " ", regex=True)


def normalize_ward(s: pd.Series) -> pd.Series:
    """'Ward 8' and '8' both become the nullable integer 8."""
    return pd.to_numeric(s.astype("string").str.extract(r"(\d)")[0], errors="coerce").astype("Int64")


LOAN_STATUS_MAP = {
    "active": "Active",
    "a": "Active",
    "redeemed": "Redeemed",
    "under construction": "Under Construction",
    "uc": "Under Construction",
}


def normalize_loan_status(s: pd.Series) -> pd.Series:
    return _norm_text(s).map(LOAN_STATUS_MAP).fillna("Unknown")


RISK_SHARE_MAP = {
    "risk share": "Risk Share",
    "r": "Risk Share",
    "non risk share": "Non-Risk Share",
    "nr": "Non-Risk Share",
}


def normalize_risk_share(s: pd.Series) -> pd.Series:
    return _norm_text(s).map(RISK_SHARE_MAP).fillna("Unknown")


CONSTRUCTION_ABBREV = {"nc": "new construction", "ar": "acquisition / rehab", "r": "rehab"}


def construction_group(s: pd.Series) -> pd.Series:
    """Collapse ~12 spellings into three strategy groups.

    * New Construction   - only new building (land acquisition allowed)
    * Preservation       - acquisition and/or rehab of an existing building
    * Hybrid             - rehab of existing stock plus new construction
    """
    t = _norm_text(s).replace(CONSTRUCTION_ABBREV)

    def classify(v):
        if pd.isna(v):
            return "Unknown"
        new = "new construction" in v or v.endswith("/ construction")
        rehab = "rehab" in v
        if new and rehab:
            return "Hybrid (Rehab + New)"
        if new:
            return "New Construction"
        if rehab or "acquisition" in v:
            return "Preservation (Acq/Rehab)"
        return "Unknown"

    return t.map(classify)


_BUILDING_ABBREV = re.compile(r"^(lr|mr|hr|g)(\d*)$")
_ABBREV_FORM = {"lr": "Low Rise", "mr": "Mid Rise", "hr": "High Rise", "g": "Garden"}


def parse_building_type(s: pd.Series) -> pd.DataFrame:
    """Return building form (Garden / Townhouse / Low / Mid / High Rise),
    number of floors when stated, and a 3-level height category."""
    forms, floors = [], []
    for v in _norm_text(s):
        if pd.isna(v):
            forms.append("Unknown")
            floors.append(np.nan)
            continue
        m = _BUILDING_ABBREV.match(v.replace(" ", ""))
        if m:  # LR3, MR5, HR11, G4 ...
            forms.append(_ABBREV_FORM[m.group(1)])
            floors.append(float(m.group(2)) if m.group(2) else np.nan)
            continue
        if "high rise" in v:
            form = "High Rise"
        elif "mid rise" in v:
            form = "Mid Rise"
        elif "low rise" in v:
            form = "Low Rise"
        elif "garden" in v:
            form = "Garden"
        elif "town" in v:
            form = "Townhouse"
        else:
            form = "Unknown"
        fl = re.search(r"(\d+)\s*floor", v)
        forms.append(form)
        floors.append(float(fl.group(1)) if fl else np.nan)

    form = pd.Series(forms, index=s.index)
    height = form.map(
        {
            "Garden": "Low Rise",
            "Townhouse": "Low Rise",
            "Low Rise": "Low Rise",
            "Mid Rise": "Mid Rise",
            "High Rise": "High Rise",
        }
    ).fillna("Unknown")
    return pd.DataFrame(
        {"building_form": form, "floors": pd.Series(floors, index=s.index), "height_category": height}
    )


def parse_dates(s: pd.Series) -> pd.Series:
    """Parse 'M/D/YYYY' with or without a time part. For ranges such as
    '2/1/2019 - 2/1/2035' (multi-tranche bonds) the latest date is kept."""
    found = s.astype("string").str.findall(r"\d{1,2}/\d{1,2}/\d{4}")

    def latest(dates):
        if not isinstance(dates, list) or not dates:
            return pd.NaT
        return max(pd.to_datetime(d, format="%m/%d/%Y") for d in dates)

    return pd.to_datetime(found.map(latest))


# --------------------------------------------------------------------------- #
# Occupancy, AMI and subsidy parsing
# --------------------------------------------------------------------------- #
def occupancy_group(s: pd.Series) -> pd.Series:
    """Families / Seniors / Homeless / Mixed / Other.

    'Homeless' wins whenever the target population includes people exiting
    homelessness (incl. shelters), because those projects carry supportive
    services regardless of the other populations served."""

    def classify(v):
        if pd.isna(v):
            return "Other"
        hom = "homeless" in v or "shelter" in v
        sen = "senior" in v or "senoir" in v  # typo exists in the source
        fam = "famil" in v or "residential" in v or "residnetial" in v
        if hom:
            return "Homeless"
        if sen and fam:
            return "Mixed"
        if sen:
            return "Seniors"
        if fam:
            return "Families"
        return "Other"

    return _norm_text(s).map(classify)


AMI_LEVELS = {20, 30, 40, 50, 60, 70, 80}
_AMI_AT = re.compile(r"(?:@|\bat)\s*(\d{2})\s*%?")
_AMI_LIST = re.compile(r"(\d{2})\s*%?\s*(?=,|&|and\b|ami\b|or\b)")


def extract_ami_levels(text) -> list[int]:
    """Pull the Area Median Income tiers out of free text, e.g.

    'Residential Families 20% @ 30% & 80% @ 50% AMI' -> [30, 50]
    'Residential 80,60,50, & 30% AMI'                -> [30, 50, 60, 80]
    """
    if pd.isna(text):
        return []
    v = str(text).lower()
    levels = [int(x) for x in _AMI_AT.findall(v)]
    if not levels and "ami" in v:
        levels = [int(x) for x in _AMI_LIST.findall(v)]
    return sorted({x for x in levels if x in AMI_LEVELS})


def subsidy_flags(s: pd.Series) -> pd.DataFrame:
    t = _norm_text(s).fillna("").astype(str)
    out = pd.DataFrame(
        {
            "has_lrsp": t.str.contains("lrsp"),  # Local Rent Supplement Program
            "has_psh": t.str.contains("psh"),  # Permanent Supportive Housing
            "has_section8": t.str.contains(r"section 8|\bhap\b|\bhcv\b|\bacc\b"),  # federal rental assistance
        },
        index=s.index,
    )
    out["has_any_subsidy"] = t.ne("")
    return out.astype(bool)


# --------------------------------------------------------------------------- #
# Data-quality fixes
# --------------------------------------------------------------------------- #
def impute_coordinates(df: pd.DataFrame) -> pd.DataFrame:
    """Fill missing MAR latitude/longitude from the projected x/y columns.

    Every record carries x/y in Maryland State Plane (metres). Across an area
    the size of DC the projection is almost perfectly affine, so a linear fit
    on the rows that have both gives errors of a few metres - no GIS library
    needed."""
    df = df.copy()
    known = df["latitude"].notna() & df["longitude"].notna()
    df["coord_imputed"] = ~known
    if (~known).any():
        X = np.c_[df[["x_md_spcs", "y_md_spcs"]].to_numpy(), np.ones(len(df))]
        for col in ["latitude", "longitude"]:
            coef, *_ = np.linalg.lstsq(X[known.to_numpy()], df.loc[known, col].to_numpy(), rcond=None)
            df.loc[~known, col] = X[~known.to_numpy()] @ coef
    return df


def _address_key(s: pd.Series) -> pd.Series:
    """Street number + street name, without suffixes, quadrants, city or zip."""
    stop = r"\b(street|st|avenue|ave|road|rd|northwest|northeast|southeast|southwest|nw|ne|se|sw|washington|dc|\d{5})\b"
    return (
        _norm_text(s)
        .str.replace(r"[^a-z0-9 ]", " ", regex=True)
        .str.replace(stop, " ", regex=True)
        .str.split()
        .str.join(" ")
    )


def drop_sparse_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Remove placeholder records that duplicate a fuller record.

    A row is dropped when another row has the same address and unit count and
    the dropped row has neither a loan amount nor a closing date (if every
    twin is such a placeholder, the first one is kept). Rows that
    share an address but differ in units (project phases, e.g. Arthur Capper
    I/II) are kept. Returns (clean_df, dropped_rows)."""
    df = df.copy()
    df["_addr_key"] = _address_key(df["address"])
    sparse = df["original_loan_balance"].isna() & df["loan_closing_date"].isna()
    df["_full"] = ~sparse
    twin_cols = ["_addr_key", "units"]
    has_full_twin = df.groupby(twin_cols)["_full"].transform("any")
    # Sparse twins of a full record go; if all twins are sparse, keep the first.
    drop_mask = (
        sparse
        & df.duplicated(twin_cols, keep=False)
        & (has_full_twin | df.duplicated(twin_cols, keep="first"))
    )
    dropped = df.loc[drop_mask].drop(columns=["_addr_key", "_full"])
    return df.loc[~drop_mask].drop(columns=["_addr_key", "_full"]), dropped


def allocate_shared_financing(df: pd.DataFrame) -> pd.DataFrame:
    """Handle scattered-site deals where one loan is repeated on every building.

    E.g. 'SOME I - Scattered Site I' appears as 5 rows, each with 245 units and
    an $18.3M loan - the portfolio totals copied onto every site. Summing them
    would count the loan (and the units) five times.

    Rows with the same loan amount and the same sponsor form a financing group;
    the loan is split evenly across the group. Units are split too when every
    row repeats the same total. `financing_group_size` records the group size."""
    df = df.copy()
    sponsor_key = _norm_text(df["sponsor"]).str.replace(r"[^a-z0-9]", "", regex=True).str[:10]
    key = df["original_loan_balance"].astype("string") + "|" + sponsor_key
    size = key.map(key.value_counts()).fillna(1).astype(int)
    size[key.isna()] = 1
    same_units = df.groupby(key)["units"].transform("nunique").eq(1) & size.gt(1)

    df["financing_group_size"] = size
    df["loan_amount_alloc"] = df["original_loan_balance"] / size
    df["units_alloc"] = np.where(same_units, df["units"] / size, df["units"])
    return df


# --------------------------------------------------------------------------- #
# Full pipeline
# --------------------------------------------------------------------------- #
def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Raw CSV -> typed, normalised, de-duplicated project table."""
    df = raw.drop(columns=[c for c in DROP_COLUMNS if c in raw.columns]).rename(columns=COLUMN_MAP)

    # Strip stray whitespace from every text column.
    for c in df.select_dtypes(include="object"):
        df[c] = df[c].str.strip()

    # Some free-text fields (e.g. "Sponsored By") carry a contact person's phone and e-mail.
    # They are not needed for the analysis and must not reach the published data: remove them.
    for c in df.select_dtypes(include="object"):
        df[c] = redact_contacts(df[c])

    df["ward"] = normalize_ward(df["ward_raw"])
    df["ward_label"] = "Ward " + df["ward"].astype("string")
    df["loan_status"] = normalize_loan_status(df["loan_status_raw"])
    df["risk_share"] = normalize_risk_share(df["risk_share_raw"])
    df["construction_group"] = construction_group(df["construction_type_raw"])
    df = pd.concat([df, parse_building_type(df["building_type_raw"])], axis=1)

    # Numbers: 'New Construction' sits in one renovation-year cell -> NaN.
    for c in ["units", "year_built", "renovation_year", "original_loan_balance", "zipcode"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # Dates
    df["loan_closing_date"] = parse_dates(df["loan_closing_date"])
    df["compliance_end_date"] = parse_dates(df["compliance_end_date"])
    df["maturity_date"] = parse_dates(df["maturity_date_raw"])
    df["maturity_is_range"] = df["maturity_date_raw"].astype("string").str.contains(" - ", na=False)
    # '12/27/1914' appears on 8 placeholder records (no loan data): a sentinel, not a date.
    for c in ["loan_closing_date", "compliance_end_date", "maturity_date"]:
        df.loc[df[c] < SENTINEL_DATE_CUTOFF, c] = pd.NaT

    df = impute_coordinates(df)
    df, _ = drop_sparse_duplicates(df)
    df = allocate_shared_financing(df)

    return df.drop(columns=["ward_raw", "loan_status_raw", "risk_share_raw", "maturity_date_raw"]).reset_index(drop=True)


def add_features(df: pd.DataFrame, as_of: pd.Timestamp = AS_OF_DATE) -> pd.DataFrame:
    df = df.copy()

    # Financing intensity. Uses allocated values so shared deals are not inflated.
    df["loan_per_unit"] = df["loan_amount_alloc"] / df["units_alloc"]

    # Time features
    df["closing_year"] = df["loan_closing_date"].dt.year.astype("Int64")
    df["building_age"] = as_of.year - df["year_built"]
    df["years_since_closing"] = (as_of - df["loan_closing_date"]).dt.days / 365.25
    df["years_to_compliance_end"] = (df["compliance_end_date"] - as_of).dt.days / 365.25
    df["compliance_expired"] = df["compliance_end_date"] < as_of
    df["construction_decade"] = (df["year_built"] // 10 * 10).astype("Int64").astype("string") + "s"
    df["era_built"] = pd.cut(
        df["year_built"],
        bins=[0, 1945, 1980, 2000, 2100],
        labels=["Pre-1945", "1945-1979", "1980-1999", "2000+"],
        right=False,
    )

    # Risk share as a binary feature (Unknown -> 0, flagged separately).
    df["is_risk_share"] = (df["risk_share"] == "Risk Share").astype(int)
    df["risk_share_known"] = df["risk_share"] != "Unknown"

    # Target population and affordability depth.
    df["occupancy_group"] = occupancy_group(df["occupancy_type"])
    ami = df["occupancy_type"].map(extract_ami_levels)
    df["ami_levels"] = ami.map(lambda x: ", ".join(map(str, x)) if x else pd.NA)
    df["ami_min"] = ami.map(lambda x: min(x) if x else np.nan)
    df["ami_max"] = ami.map(lambda x: max(x) if x else np.nan)
    df["ami_tiers"] = ami.map(len)
    df["deep_affordability"] = df["ami_min"] <= 30
    df["has_market_rate"] = _norm_text(df["occupancy_type"]).str.contains("market", na=False)

    df = pd.concat([df, subsidy_flags(df["subsidized_programs"])], axis=1)

    df["size_band"] = pd.cut(
        df["units"], bins=[0, 50, 100, 200, 10_000], labels=["<50", "50-99", "100-199", "200+"], right=False
    )
    return df


def build_dataset(download: bool = True) -> pd.DataFrame:
    """One call from raw download to the analysis-ready table."""
    if download:
        download_data()
    return add_features(clean(load_raw()))
