"""Week 2 (ASG-01): Punjab Open Data Ingestion, Audit & Cleaning Pipeline.

Reads the three raw Punjab district datasets from `data/raw/`, profiles data
quality issues (missing values, non-numeric placeholders, duplicates, typos,
and inconsistent district/division spellings), standardizes all records against
the canonical 36-district / 9-division Punjab schema, and writes normalized
staging CSV files to `data/cleaned/` plus an audit JSON file.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "cleaned"

LITERACY_FILE = "literacy-ratio-by-district-the-punjab-1998-and-2017-censuses-percentage.csv"
MORTALITY_FILE = "key-indicators-early-childhood-mortality-rates-by-district-the-punjab-number-of-mortalities-per-.csv"
HOSPITAL_FILE = "punjab-hospital-bed-statistics.xlsx"

# Canonical 36 Punjab Districts mapped to their 9 Divisions (2017 Census / MICS baseline)
CANONICAL_DISTRICT_TO_DIVISION: dict[str, str] = {
    # Bahawalpur Division
    "Bahawalpur": "Bahawalpur",
    "Bahawalnagar": "Bahawalpur",
    "Rahim Yar Khan": "Bahawalpur",
    # Dera Ghazi Khan Division
    "Dera Ghazi Khan": "Dera Ghazi Khan",
    "Layyah": "Dera Ghazi Khan",
    "Muzaffargarh": "Dera Ghazi Khan",
    "Rajanpur": "Dera Ghazi Khan",
    # Faisalabad Division
    "Faisalabad": "Faisalabad",
    "Chiniot": "Faisalabad",
    "Jhang": "Faisalabad",
    "Toba Tek Singh": "Faisalabad",
    # Gujranwala Division
    "Gujranwala": "Gujranwala",
    "Gujrat": "Gujranwala",
    "Hafizabad": "Gujranwala",
    "Mandi Bahauddin": "Gujranwala",
    "Narowal": "Gujranwala",
    "Sialkot": "Gujranwala",
    # Lahore Division
    "Lahore": "Lahore",
    "Kasur": "Lahore",
    "Nankana Sahib": "Lahore",
    "Sheikhupura": "Lahore",
    # Multan Division
    "Multan": "Multan",
    "Khanewal": "Multan",
    "Lodhran": "Multan",
    "Vehari": "Multan",
    # Rawalpindi Division
    "Rawalpindi": "Rawalpindi",
    "Attock": "Rawalpindi",
    "Chakwal": "Rawalpindi",
    "Jhelum": "Rawalpindi",
    # Sahiwal Division
    "Sahiwal": "Sahiwal",
    "Okara": "Sahiwal",
    "Pakpattan": "Sahiwal",
    # Sargodha Division
    "Sargodha": "Sargodha",
    "Bhakkar": "Sargodha",
    "Khushab": "Sargodha",
    "Mianwali": "Sargodha",
}

# Standardization mapping for typos, abbreviations, and tehsil-to-district rollups
DISTRICT_ALIAS_MAP: dict[str, str] = {
    "Bahwalnagar": "Bahawalnagar",
    "R.Y.Khan": "Rahim Yar Khan",
    "RY Khan": "Rahim Yar Khan",
    "Rahim Yar Kh": "Rahim Yar Khan",
    "D.G. Khan": "Dera Ghazi Khan",
    "DG Khan": "Dera Ghazi Khan",
    "T.T. Singh": "Toba Tek Singh",
    "TT Singh": "Toba Tek Singh",
    "T.T Singh": "Toba Tek Singh",
    "Mandi Baha-ud-Din": "Mandi Bahauddin",
    "M. B Din": "Mandi Bahauddin",
    "Mandi Bahuddin": "Mandi Bahauddin",
    "Muzafargrah": "Muzaffargarh",
    # Tehsil-level hospital entries mapped to parent census districts (2017/2020 baseline)
    "Murree": "Rawalpindi",
    "Taxila": "Rawalpindi",
    "Wazirabad": "Gujranwala",
}

CATEGORY_FIX_MAP: dict[str, str] = {
    "Genral/Covid": "General/Covid",
    "Genral": "General",
}

INDICATOR_DEFINITIONS: list[dict[str, str]] = [
    # Education / Literacy (1998 & 2017 Censuses)
    {
        "indicator_code": "literacy_rate_overall",
        "indicator_name": "Overall Literacy Ratio (Age 10+)",
        "sector": "Education",
        "unit": "%",
        "source_dataset": "Punjab Literacy Ratio (1998 & 2017 Censuses)",
        "description": "Percentage of population aged 10+ who can read and write.",
    },
    {
        "indicator_code": "literacy_rate_urban",
        "indicator_name": "Urban Literacy Ratio",
        "sector": "Education",
        "unit": "%",
        "source_dataset": "Punjab Literacy Ratio (1998 & 2017 Censuses)",
        "description": "Urban population literacy ratio from the 2017 Census.",
    },
    {
        "indicator_code": "literacy_rate_rural",
        "indicator_name": "Rural Literacy Ratio",
        "sector": "Education",
        "unit": "%",
        "source_dataset": "Punjab Literacy Ratio (1998 & 2017 Censuses)",
        "description": "Rural population literacy ratio from the 2017 Census (NULL where district is 100% urban).",
    },
    {
        "indicator_code": "literacy_rate_male",
        "indicator_name": "Male Literacy Ratio",
        "sector": "Education",
        "unit": "%",
        "source_dataset": "Punjab Literacy Ratio (1998 & 2017 Censuses)",
        "description": "Male literacy ratio from the 2017 Census.",
    },
    {
        "indicator_code": "literacy_rate_female",
        "indicator_name": "Female Literacy Ratio",
        "sector": "Education",
        "unit": "%",
        "source_dataset": "Punjab Literacy Ratio (1998 & 2017 Censuses)",
        "description": "Female literacy ratio from the 2017 Census.",
    },
    # Health / Early Childhood Mortality (MICS Punjab 2017-18)
    {
        "indicator_code": "infant_mortality_rate",
        "indicator_name": "Infant Mortality Rate (IMR)",
        "sector": "Health",
        "unit": "per 1,000 live births",
        "source_dataset": "MICS Punjab Early Childhood Mortality Rates",
        "description": "Probability of dying between birth and the first birthday.",
    },
    {
        "indicator_code": "child_mortality_rate",
        "indicator_name": "Child Mortality Rate (CMR)",
        "sector": "Health",
        "unit": "per 1,000 live births",
        "source_dataset": "MICS Punjab Early Childhood Mortality Rates",
        "description": "Probability of dying between the first and the fifth birthdays.",
    },
    {
        "indicator_code": "under_five_mortality_rate",
        "indicator_name": "Under-Five Mortality Rate (U5MR)",
        "sector": "Health",
        "unit": "per 1,000 live births",
        "source_dataset": "MICS Punjab Early Childhood Mortality Rates",
        "description": "Probability of dying between birth and the fifth birthday.",
    },
    # Health / Hospital Bed Infrastructure (COVID-19 Snapshot, 2020)
    {
        "indicator_code": "hospitals_reporting_count",
        "indicator_name": "Reporting Hospitals Count",
        "sector": "Health",
        "unit": "hospitals",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total distinct hospitals reporting bed capacity in the district.",
    },
    {
        "indicator_code": "isolation_beds_allocated",
        "indicator_name": "Isolation Ward Beds Allocated",
        "sector": "Health",
        "unit": "beds",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total isolation ward/room beds allocated across district hospitals.",
    },
    {
        "indicator_code": "isolation_beds_filled",
        "indicator_name": "Isolation Ward Beds Filled",
        "sector": "Health",
        "unit": "beds",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total isolation ward/room beds currently occupied.",
    },
    {
        "indicator_code": "isolation_beds_vacant",
        "indicator_name": "Isolation Ward Beds Vacant",
        "sector": "Health",
        "unit": "beds",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total isolation ward/room beds available.",
    },
    {
        "indicator_code": "hdu_beds_allocated",
        "indicator_name": "HDU Beds Allocated",
        "sector": "Health",
        "unit": "beds",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total High Dependency Unit (HDU) beds allocated across district hospitals.",
    },
    {
        "indicator_code": "hdu_beds_filled",
        "indicator_name": "HDU Beds Filled",
        "sector": "Health",
        "unit": "beds",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total High Dependency Unit (HDU) beds currently occupied.",
    },
    {
        "indicator_code": "hdu_beds_vacant",
        "indicator_name": "HDU Beds Vacant",
        "sector": "Health",
        "unit": "beds",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total High Dependency Unit (HDU) beds available.",
    },
    {
        "indicator_code": "ventilators_allocated",
        "indicator_name": "Ventilators Allocated",
        "sector": "Health",
        "unit": "units",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total ventilators allocated across district hospitals.",
    },
    {
        "indicator_code": "ventilators_filled",
        "indicator_name": "Ventilators Filled",
        "sector": "Health",
        "unit": "units",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total ventilators currently in use.",
    },
    {
        "indicator_code": "ventilators_vacant",
        "indicator_name": "Ventilators Vacant",
        "sector": "Health",
        "unit": "units",
        "source_dataset": "Punjab Hospital Bed Statistics",
        "description": "Total ventilators currently vacant.",
    },
]


def standardize_district(raw_name: str) -> str:
    cleaned = re.sub(r"\s+", " ", str(raw_name)).strip()
    canonical = DISTRICT_ALIAS_MAP.get(cleaned, cleaned)
    if canonical not in CANONICAL_DISTRICT_TO_DIVISION:
        raise ValueError(f"Unmapped district name encountered: {raw_name!r} -> {canonical!r}")
    return canonical


def clean_literacy(audit: dict[str, Any]) -> list[dict[str, Any]]:
    path = RAW_DIR / LITERACY_FILE
    df = pd.read_csv(path, encoding="utf-8-sig")

    raw_rows = len(df)
    province_rows = df[df["Division / District"].str.strip() == "The Punjab"]
    div_rows = df[df["Division / District"].str.contains("Divn", case=False, na=False)]
    district_df = df[
        ~(
            (df["Division / District"].str.strip() == "The Punjab")
            | df["Division / District"].str.contains("Divn", case=False, na=False)
        )
    ].copy()

    # Track spelling standardizations
    renamed: dict[str, str] = {}
    for val in district_df["Division / District"]:
        s = str(val).strip()
        std = standardize_district(s)
        if s != std:
            renamed[s] = std

    district_df["district_name"] = district_df["Division / District"].map(standardize_district)

    # Track non-numeric strings in numeric columns
    non_numeric_issues: list[dict[str, str]] = []
    observations: list[dict[str, Any]] = []

    col_mapping = [
        ("1998", "literacy_rate_overall", 1998),
        ("2017", "literacy_rate_overall", 2017),
        ("Urban 2017 Census", "literacy_rate_urban", 2017),
        ("Rural 2017 Census", "literacy_rate_rural", 2017),
        ("Male 2017 Census", "literacy_rate_male", 2017),
        ("Female 2017 Census", "literacy_rate_female", 2017),
    ]

    for _, row in district_df.iterrows():
        district = row["district_name"]
        for col, ind_code, year in col_mapping:
            raw_val = row[col]
            note = None
            val_float: float | None = None
            if pd.isna(raw_val):
                note = "Missing in raw dataset"
            else:
                raw_str = re.sub(r"\s+", " ", str(raw_val)).strip()
                try:
                    val_float = float(raw_str)
                except ValueError:
                    if raw_str == "-":
                        note = "Not applicable (100% urban district in 2017 Census)"
                    else:
                        note = f"Non-numeric raw entry: {raw_str}"
                    non_numeric_issues.append(
                        {"district": district, "column": col, "raw_value": raw_str, "note": note}
                    )

            observations.append(
                {
                    "district_name": district,
                    "indicator_code": ind_code,
                    "year": year,
                    "value": val_float,
                    "data_note": note,
                }
            )

    audit["literacy"] = {
        "file": LITERACY_FILE,
        "raw_rows": raw_rows,
        "raw_columns": list(df.columns),
        "province_aggregate_rows_removed": len(province_rows),
        "division_header_rows_removed": len(div_rows),
        "district_rows_retained": len(district_df),
        "distinct_districts": int(district_df["district_name"].nunique()),
        "district_renames": renamed,
        "non_numeric_entries_converted_to_null": non_numeric_issues,
        "observations_generated": len(observations),
        "null_observations": sum(1 for o in observations if o["value"] is None),
    }
    return observations


def clean_mortality(audit: dict[str, Any]) -> list[dict[str, Any]]:
    path = RAW_DIR / MORTALITY_FILE
    df = pd.read_csv(path, encoding="utf-8-sig")
    raw_rows = len(df)
    raw_cols = list(df.columns)

    # Clean embedded newline in column names
    df.columns = [re.sub(r"\s+", " ", c).strip() for c in df.columns]

    # Locate the 'Districts' section separator row
    sep_idx = df[df["Indicators"].astype(str).str.strip() == "Districts"].index[0]
    metadata_rows_removed = int(sep_idx + 1)
    district_df = df.iloc[sep_idx + 1 :].copy()

    renamed: dict[str, str] = {}
    for val in district_df["Indicators"]:
        s = str(val).strip()
        std = standardize_district(s)
        if s != std:
            renamed[s] = std

    district_df["district_name"] = district_df["Indicators"].map(standardize_district)

    col_mapping = [
        ("Infant Mortality Rate", "infant_mortality_rate"),
        ("Child Mortality Rate", "child_mortality_rate"),
        ("Under-five Mortality Rate", "under_five_mortality_rate"),
    ]

    observations: list[dict[str, Any]] = []
    for _, row in district_df.iterrows():
        district = row["district_name"]
        for col, ind_code in col_mapping:
            val_float = float(str(row[col]).strip())
            observations.append(
                {
                    "district_name": district,
                    "indicator_code": ind_code,
                    "year": 2018,  # MICS Punjab 2017-18 survey cycle
                    "value": val_float,
                    "data_note": None,
                }
            )

    audit["mortality"] = {
        "file": MORTALITY_FILE,
        "raw_rows": raw_rows,
        "raw_columns": raw_cols,
        "cleaned_columns": list(df.columns),
        "header_and_aggregate_rows_removed": metadata_rows_removed,
        "district_rows_retained": len(district_df),
        "distinct_districts": int(district_df["district_name"].nunique()),
        "district_renames": renamed,
        "observations_generated": len(observations),
        "null_observations": sum(1 for o in observations if o["value"] is None),
    }
    return observations


def clean_hospital_beds(audit: dict[str, Any]) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    path = RAW_DIR / HOSPITAL_FILE
    df = pd.read_excel(path, sheet_name="Hospital Level Data")
    raw_rows = len(df)
    exact_dups = int(df.duplicated().sum())
    null_category_before = int(df["Category"].isna().sum())

    # Deduplicate exact duplicate rows (Sports Complex Rawalpindi had 2 exact duplicate entries)
    df = df.drop_duplicates().copy()

    # Standardize text fields (strip embedded newlines & extra whitespace)
    df["hospital_name"] = df["Name of Hospital"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    df["hospital_type"] = df["Hospital Type"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    df["bed_type"] = df["No. of beds in:"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    df["raw_city_tehsil"] = df["City/ Tehsil"].astype(str).str.strip()

    # Fix typos and impute missing Category for Tehsil Headquarter Hospital, Pirmahal
    category_fixes: dict[str, int] = {}
    for bad, good in CATEGORY_FIX_MAP.items():
        cnt = int((df["Category"] == bad).sum())
        if cnt > 0:
            category_fixes[f"{bad} -> {good}"] = cnt
    df["category"] = df["Category"].replace(CATEGORY_FIX_MAP)

    thq_mask = df["category"].isna() & df["hospital_name"].str.contains("Tehsil Headquarter", case=False, na=False)
    imputed_thq = int(thq_mask.sum())
    df.loc[thq_mask, "category"] = "THQ"
    df["category"] = df["category"].fillna("Unknown")

    # Standardize districts
    renamed: dict[str, str] = {}
    for val in df["raw_city_tehsil"].unique():
        std = standardize_district(val)
        if val != std:
            renamed[val] = std
    df["district_name"] = df["raw_city_tehsil"].map(standardize_district)

    # Verify arithmetic integrity: Allocated == Filled + Vacant
    mismatches = int((df["Allocated"] != (df["Filled"] + df["Vacant"])).sum())
    negatives = int(((df["Allocated"] < 0) | (df["Filled"] < 0) | (df["Vacant"] < 0)).sum())

    # Export cleaned hospital-level detail table for transparency & future API endpoints
    hosp_detail = df[
        [
            "hospital_name",
            "category",
            "hospital_type",
            "raw_city_tehsil",
            "district_name",
            "bed_type",
            "Allocated",
            "Filled",
            "Vacant",
        ]
    ].rename(columns={"Allocated": "allocated", "Filled": "filled", "Vacant": "vacant"})

    # Aggregate into district-level observations for the 3-table relational schema
    observations: list[dict[str, Any]] = []

    # Distinct reporting hospital count per district
    hosp_counts = hosp_detail.groupby("district_name")["hospital_name"].nunique()
    for district, cnt in hosp_counts.items():
        observations.append(
            {
                "district_name": district,
                "indicator_code": "hospitals_reporting_count",
                "year": 2020,
                "value": float(cnt),
                "data_note": None,
            }
        )

    bed_prefix_map = {
        "Isolation wards / Rooms": "isolation_beds",
        "HDUs": "hdu_beds",
        "Ventilators": "ventilators",
    }
    agg = hosp_detail.groupby(["district_name", "bed_type"], as_index=False)[
        ["allocated", "filled", "vacant"]
    ].sum()

    for _, row in agg.iterrows():
        prefix = bed_prefix_map[row["bed_type"]]
        for metric in ("allocated", "filled", "vacant"):
            observations.append(
                {
                    "district_name": row["district_name"],
                    "indicator_code": f"{prefix}_{metric}",
                    "year": 2020,
                    "value": float(row[metric]),
                    "data_note": None,
                }
            )

    audit["hospital_beds"] = {
        "file": HOSPITAL_FILE,
        "raw_rows": raw_rows,
        "exact_duplicate_rows_removed": exact_dups,
        "cleaned_rows": len(hosp_detail),
        "distinct_hospitals": int(hosp_detail["hospital_name"].nunique()),
        "distinct_districts": int(hosp_detail["district_name"].nunique()),
        "null_category_before": null_category_before,
        "imputed_thq_rows": imputed_thq,
        "category_typo_fixes": category_fixes,
        "district_renames_and_tehsil_rollups": renamed,
        "arithmetic_mismatches": mismatches,
        "negative_values": negatives,
        "observations_generated": len(observations),
        "totals": {
            "isolation_beds_allocated": int(hosp_detail.loc[hosp_detail["bed_type"] == "Isolation wards / Rooms", "allocated"].sum()),
            "hdu_beds_allocated": int(hosp_detail.loc[hosp_detail["bed_type"] == "HDUs", "allocated"].sum()),
            "ventilators_allocated": int(hosp_detail.loc[hosp_detail["bed_type"] == "Ventilators", "allocated"].sum()),
        },
    }
    return hosp_detail, observations


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    audit: dict[str, Any] = {}

    # 1. Build canonical districts table
    districts_df = pd.DataFrame(
        [
            {"district_id": idx, "district_name": dist, "division_name": div}
            for idx, (dist, div) in enumerate(sorted(CANONICAL_DISTRICT_TO_DIVISION.items()), start=1)
        ]
    )
    district_id_map = dict(zip(districts_df["district_name"], districts_df["district_id"]))

    # 2. Build indicators table
    indicators_df = pd.DataFrame(
        [
            {"indicator_id": idx, **meta}
            for idx, meta in enumerate(INDICATOR_DEFINITIONS, start=1)
        ]
    )
    indicator_id_map = dict(zip(indicators_df["indicator_code"], indicators_df["indicator_id"]))

    # 3. Clean all 3 raw sources into unified observations
    lit_obs = clean_literacy(audit)
    mort_obs = clean_mortality(audit)
    hosp_detail_df, hosp_obs = clean_hospital_beds(audit)

    all_obs = lit_obs + mort_obs + hosp_obs
    obs_df = pd.DataFrame(all_obs)
    obs_df["district_id"] = obs_df["district_name"].map(district_id_map)
    obs_df["indicator_id"] = obs_df["indicator_code"].map(indicator_id_map)
    obs_df = obs_df[["district_id", "indicator_id", "year", "value", "data_note"]].sort_values(
        ["indicator_id", "year", "district_id"]
    ).reset_index(drop=True)
    obs_df.insert(0, "observation_id", range(1, len(obs_df) + 1))

    # Sanity checks
    assert len(districts_df) == 36, "Expected 36 Punjab districts"
    assert districts_df["division_name"].nunique() == 9, "Expected 9 Punjab divisions"
    assert not obs_df.duplicated(subset=["district_id", "indicator_id", "year"]).any(), "Duplicate observations!"

    # Save cleaned staging CSVs
    districts_df.to_csv(CLEAN_DIR / "districts.csv", index=False)
    indicators_df.to_csv(CLEAN_DIR / "indicators.csv", index=False)
    obs_df.to_csv(CLEAN_DIR / "observations.csv", index=False)
    hosp_detail_df.to_csv(CLEAN_DIR / "hospital_beds_detail.csv", index=False)

    audit["summary"] = {
        "total_districts": len(districts_df),
        "total_divisions": int(districts_df["division_name"].nunique()),
        "total_indicators": len(indicators_df),
        "total_observations": len(obs_df),
        "non_null_observations": int(obs_df["value"].notna().sum()),
        "null_observations": int(obs_df["value"].isna().sum()),
    }

    with open(CLEAN_DIR / "audit_metrics.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    print("Clean & Audit Pipeline Completed Successfully.")
    print(json.dumps(audit["summary"], indent=2))


if __name__ == "__main__":
    main()
