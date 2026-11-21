"""Unit tests for the cleaning rules in src/hfa_portfolio.py (no network needed)."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import hfa_portfolio as hfa  # noqa: E402


def test_normalize_ward_handles_both_formats():
    out = hfa.normalize_ward(pd.Series(["Ward 8", "8", " Ward 1 ", None]))
    assert out.tolist()[:3] == [8, 8, 1]
    assert pd.isna(out.iloc[3])


@pytest.mark.parametrize(
    "raw, expected",
    [("Active", "Active"), ("A", "Active"), ("UC", "Under Construction"),
     ("Redeemed ", "Redeemed"), (None, "Unknown")],
)
def test_loan_status(raw, expected):
    assert hfa.normalize_loan_status(pd.Series([raw])).iloc[0] == expected


@pytest.mark.parametrize(
    "raw, expected",
    [("Risk Share ", "Risk Share"), ("R", "Risk Share"), ("NR", "Non-Risk Share"),
     ("Non Risk Share", "Non-Risk Share"), (None, "Unknown")],
)
def test_risk_share(raw, expected):
    assert hfa.normalize_risk_share(pd.Series([raw])).iloc[0] == expected


def test_construction_group():
    s = pd.Series(["NC", "AR", "Acquisition / Rehab / New Construction",
                   "Acquisition / New Construction", "Acquisition / Rehab / Construction", None])
    assert hfa.construction_group(s).tolist() == [
        "New Construction", "Preservation (Acq/Rehab)", "Hybrid (Rehab + New)",
        "New Construction", "Hybrid (Rehab + New)", "Unknown",
    ]


def test_building_type_parsing():
    out = hfa.parse_building_type(pd.Series(["Mid Rise 5 Floors ", "LR3", "HR11", "Garden", "G4",
                                             "Garden Style 4 Buildings", None]))
    assert out["building_form"].tolist() == ["Mid Rise", "Low Rise", "High Rise", "Garden", "Garden", "Garden", "Unknown"]
    assert out["height_category"].tolist() == ["Mid Rise", "Low Rise", "High Rise", "Low Rise", "Low Rise", "Low Rise", "Unknown"]
    # '4 Buildings' must not be read as 4 floors
    assert out["floors"].iloc[0] == 5 and out["floors"].iloc[2] == 11 and np.isnan(out["floors"].iloc[5])


def test_parse_dates_takes_latest_of_range():
    out = hfa.parse_dates(pd.Series(["2/19/2020 12:00:00 AM", "2/1/2019 - 2/1/2035", None]))
    assert out.iloc[0] == pd.Timestamp("2020-02-19")
    assert out.iloc[1] == pd.Timestamp("2035-02-01")
    assert pd.isna(out.iloc[2])


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Residential Families 100 @ 60% AMI or less", [60]),
        ("Residential Families 20% @30%  & 80% @ 50% AMI", [30, 50]),
        ("Residential 80,60,50, & 30% AMI", [30, 50, 60, 80]),
        ("Residential Families - 70% at 50% AMI  10% at 60% AMI  20% at 30% AMI", [30, 50, 60]),
        ("Seniors 55+", []),
        (None, []),
    ],
)
def test_extract_ami_levels(text, expected):
    assert hfa.extract_ami_levels(text) == expected


def test_occupancy_group():
    s = pd.Series(["Residential Families 100 @ 60% AMI", "Seniors 55+", "Residential, Homeless 100 @ 50%",
                   "Seniors, Residential Families 100 @ 60%", "Womens Shelter 100% @ 30% AMI",
                   "80% Market, 20% Affordable"])
    assert hfa.occupancy_group(s).tolist() == ["Families", "Seniors", "Homeless", "Mixed", "Homeless", "Other"]


def test_shared_financing_is_split_not_multiplied():
    df = pd.DataFrame({
        "original_loan_balance": [18.3e6, 18.3e6, 18.3e6, 5e6],
        "sponsor": ["SOME Inc", "SOME Inc", "SOME Inc", "Other"],
        "units": [245, 245, 245, 60],
    })
    out = hfa.allocate_shared_financing(df)
    assert out["loan_amount_alloc"].sum() == pytest.approx(18.3e6 + 5e6)
    assert out["units_alloc"].sum() == pytest.approx(245 + 60)


def test_sparse_duplicate_is_dropped_but_phases_are_kept():
    df = pd.DataFrame({
        "address": ["1530 First Street, SW", "1530 First Street", "900 5th Street, SE", "900 5th Street, SE"],
        "units": [101, 101, 162, 138],
        "original_loan_balance": [33e6, np.nan, 9e6, 9.07e6],
        "loan_closing_date": [pd.Timestamp("2021-09-29"), pd.NaT, pd.Timestamp("2004-12-01"), pd.Timestamp("2005-10-01")],
    })
    kept, dropped = hfa.drop_sparse_duplicates(df)
    assert len(dropped) == 1 and dropped.index[0] == 1
    assert len(kept) == 3


def test_coordinate_imputation_recovers_affine_points():
    rng = np.random.default_rng(0)
    x, y = rng.uniform(390_000, 410_000, 50), rng.uniform(125_000, 147_000, 50)
    df = pd.DataFrame({"x_md_spcs": x, "y_md_spcs": y,
                       "latitude": 38.9 + (y - 137_000) / 111_000, "longitude": -77.0 + (x - 400_000) / 86_500})
    truth = df[["latitude", "longitude"]].copy()
    df.loc[:4, ["latitude", "longitude"]] = np.nan
    out = hfa.impute_coordinates(df)
    assert out["coord_imputed"].sum() == 5
    assert np.allclose(out[["latitude", "longitude"]], truth, atol=1e-9)


def test_redact_contacts_removes_email_and_phone():
    s = pd.Series(["Acme Housing Corp 202-555-0147, jane.doe@example.org", "Plain Sponsor LLC", None])
    out = hfa.redact_contacts(s)
    assert out.iloc[0] == "Acme Housing Corp"
    assert out.iloc[1] == "Plain Sponsor LLC"
    assert pd.isna(out.iloc[2])
