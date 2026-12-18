# Week 2 Data Quality & Exploratory SQL Profile Report (ASG-01)

**Project:** `PROJ-01` — Punjab District Socio-Economic & Development Explorer
**Organization:** Artificial Intelligence Delivery Unit (AIDU), S&GAD, Government of the Punjab
**Intern:** Muhammad Dawood Adeel Sheikh (Associate)
**Week Covered:** Week 2 (`14 Dec – 18 Dec 2026`)
**Database Engine:** SQLite 3 (`data/punjab_open_data.db`, PostgreSQL-compatible ANSI DDL)

---

## 1. Executive Summary

Three official Punjab Open Data datasets covering **Education (Literacy)**, **Early Childhood Mortality (MICS)**, and **Hospital Bed Infrastructure** were audited, cleaned, standardized to Punjab's canonical **36-district / 9-division** administrative hierarchy, and normalized into a 3-table relational schema (`districts`, `indicators`, `observations`).

| Metric | Verified Result |
| :--- | :---: |
| Raw source files ingested | 3 (`2 CSV`, `1 XLSX`) |
| Canonical districts covered | **36 / 36 (100%)** across **9 divisions** |
| Normalized indicators defined | **18** (`5 Education`, `13 Health`) |
| Total relational observations loaded | **684** (`681` non-null, `3` structural `NULL`s with notes) |
| Distinct hospitals profiled | **309** (`927` deduplicated hospital-bed records) |
| Referential integrity (`PRAGMA foreign_key_check`) | **0 violations** |

---

## 2. Raw Dataset Audit & Data-Cleaning Actions

### Dataset 1: Punjab Literacy Ratio (1998 & 2017 Censuses)
* **Source File:** `literacy-ratio-by-district-the-punjab-1998-and-2017-censuses-percentage.csv`
* **Raw Shape:** `46 rows × 7 columns` (UTF-8 with BOM `﻿`).
* **Issues Identified & Fixed:**
  * **Hierarchical non-district rows mixed into table:** Removed `1` province summary row (`The Punjab`) and `9` blank division sub-header rows (`Bahawalpur Divn.`, `D.G. Khan Divn.`, ..., `Sargodha Divn.`), retaining **36 district rows**.
  * **Inconsistent district spellings (5 standardized):**
    * `Bahwalnagar` → `Bahawalnagar`
    * `R.Y.Khan` → `Rahim Yar Khan`
    * `D.G. Khan` → `Dera Ghazi Khan`
    * `T.T. Singh` → `Toba Tek Singh`
    * `Mandi Baha-ud-Din` → `Mandi Bahauddin`
  * **Non-numeric strings inside numeric columns (`3` converted to `NULL` with `data_note`):**
    * `Chiniot` (`1998`): `"(Included in Jhang District)"` → `NULL` (district formed in 2009).
    * `Nankana Sahib` (`1998`): `"( Included in Sheikhupura District\n)"` → `NULL` (district formed in 2005).
    * `Lahore` (`Rural 2017 Census`): `"-"` → `NULL` (100% urban in 2017 Census).
* **Output:** `216` normalized observations (`213` non-null, `3` documented structural `NULL`s).

### Dataset 2: Early Childhood Mortality Rates (MICS Punjab 2017–18)
* **Source File:** `key-indicators-early-childhood-mortality-rates-by-district-the-punjab-number-of-mortalities-per-.csv`
* **Raw Shape:** `45 rows × 4 columns` (UTF-8 with BOM `﻿`).
* **Issues Identified & Fixed:**
  * **Malformed column header:** Normalized `"Under-five Mortality\nRate"` → `"Under-five Mortality Rate"`.
  * **Embedded metadata & demographic aggregates:** Removed `9` leading rows (`Definition`, `The Punjab`, `Male`, `Female`, `Rural`, `All Urban`, `Major Cities`, `Other Urban`, and section header `Districts`), retaining **36 district rows**.
  * **Inconsistent district spellings (3 standardized):** `RY Khan` → `Rahim Yar Khan`, `DG Khan` → `Dera Ghazi Khan`, `TT Singh` → `Toba Tek Singh`.
  * **Numeric casting:** Cast all three rate columns (`IMR`, `CMR`, `U5MR`) from `object` to `REAL`.
* **Output:** `108` normalized observations (`0` nulls).

### Dataset 3: Punjab Hospital Bed Statistics (District & Facility Level)
* **Source File:** `punjab-hospital-bed-statistics.xlsx` (Sheet: `Hospital Level Data`)
* **Raw Shape:** `929 rows × 8 columns`.
* **Issues Identified & Fixed:**
  * **Exact duplicate rows (`2` removed):** `Sports Complex Rawalpindi` contained duplicate entries for `Isolation wards / Rooms` and `HDUs`. Deduplication (`929 → 927` rows) restored exact 3-row parity (`Isolation`, `HDU`, `Ventilators`) across all **309 distinct hospitals**.
  * **Whitespace & embedded newlines:** Stripped embedded `\n` characters in `Name of Hospital` and leading whitespace in `' Isolation wards / Rooms'`.
  * **Category typos & missing values:** Fixed `Genral/Covid` → `General/Covid` (`60` rows) and `Genral` → `General` (`6` rows); imputed `3` missing `Category` cells for `Tehsil Headquarter Hospital, Pirmahal, T.T Singh` (`P&SHD Hospitals`) as `THQ`.
  * **Spelling fixes & tehsil-to-district alignment (`11` raw labels standardized to the 36-district baseline):**
    * Typos/abbreviations: `Bahwalnagar`, `DG Khan`, `M. B Din`, `Mandi Bahuddin`, `Muzafargrah`, `RY Khan`, `Rahim Yar Kh`, `T.T Singh`.
    * Tehsil rollups to parent 2017/2020 census districts: `Murree` → `Rawalpindi`, `Taxila` → `Rawalpindi`, `Wazirabad` → `Gujranwala` (original `raw_city_tehsil` preserved in `data/cleaned/hospital_beds_detail.csv`).
  * **Arithmetic & sign integrity check:** Verified `Allocated == Filled + Vacant` with **0 mismatches** and **0 negative values** across all `927` rows.
* **Output:** `360` district-level observations (`10` health infrastructure indicators × `36` districts, `0` nulls) plus `hospital_beds_detail.csv` (`927` rows).

---

## 3. Normalized Relational Schema (`sql/schema.sql`)

| Table | Primary Key | Key Columns & Constraints | Row Count |
| :--- | :--- | :--- | :---: |
| `districts` | `district_id` | `district_name UNIQUE NOT NULL`, `division_name NOT NULL` | 36 |
| `indicators` | `indicator_id` | `indicator_code UNIQUE NOT NULL`, `sector CHECK(...)`, `unit`, `source_dataset` | 18 |
| `observations` | `observation_id` | `FOREIGN KEY (district_id)`, `FOREIGN KEY (indicator_id)`, `year CHECK(1990..2030)`, `value REAL`, `data_note TEXT`, `UNIQUE (district_id, indicator_id, year)` | 684 |

Indexes were created on `districts(division_name)`, `indicators(sector)`, and `observations(district_id, indicator_id, year)` to prepare for Week 3–4 FastAPI filter queries.

---

## 4. Key Verified Findings (`sql/exploration_queries.sql`)

### A. Education & Literacy (`Q4`, `Q5`, `Q6`)
* **Highest 2017 Overall Literacy:** **Rawalpindi** (`82.5%`), **Jhelum** (`78.9%`), **Gujrat** (`78.7%`), **Sialkot** (`77.9%`), and **Lahore** (`77.1%`).
* **Lowest 2017 Overall Literacy:** **Rajanpur** (`33.8%`, with female literacy at `23.5%`), **Rahim Yar Khan** (`46.6%`), **Dera Ghazi Khan** (`46.7%`), and **Muzaffargarh** (`47.1%`).
* **Gender Literacy Gap (Male − Female, 2017):** Widest in **Mianwali** (`34.5 pp`: `78.5%` vs. `44.0%`) and **Khushab** (`30.7 pp`), narrowest in **Gujranwala** (`4.3 pp`) and **Lahore** (`4.4 pp`).
* **Top 1998–2017 Literacy Gains:** **Kasur** (`+24.6 pp`, `36.2% → 60.8%`), **Sheikhupura** (`+23.2 pp`), **Mandi Bahauddin** (`+21.2 pp`), **Narowal** (`+20.8 pp`), and **Okara** (`+20.5 pp`).

### B. Early Childhood Mortality (`Q6`, `Q7`)
* **Highest-Risk Districts (Under-Five Mortality ≥ 85 per 1,000 live births):** **Hafizabad** (`109` U5MR / `97` IMR), **Lodhran** (`105` / `88`), **Chiniot** (`94` / `85`), **Khanewal** (`93` / `81`), **Jhang** (`90` / `81`), plus **Khushab**, **Muzaffargarh**, and **Nankana Sahib** (`86` each).
* **Lowest U5 Mortality:** **Rawalpindi** (`41`), **Chakwal** (`43`), and **Lahore** (`44`).

### C. Hospital Bed & Ventilator Capacity (`Q6`, `Q8`)
* **Province-Wide Totals (`309` hospitals):** **6,106** isolation beds, **3,887** HDU beds, and **1,073** ventilators (`11,066` total allocated capacity).
* **Geographic Concentration:** **Lahore** alone holds **77 hospitals** (`24.9%`) and **453 ventilators** (`42.2%` of the province), followed by **Faisalabad** (`1,202` total beds/units, `78` ventilators) and **Rawalpindi** (`1,065` total beds/units, `102` ventilators).
* **Highest Snapshot Utilization Among Top-10 Capacity Districts:** **Multan** (`58.37%`) and **Faisalabad** (`39.27%`).

### D. Cross-Sector Priority Districts (`Q9` — Literacy < 55% & U5MR ≥ 70)
Seven districts simultaneously face low literacy and elevated under-five mortality:

| District | Division | 2017 Literacy (%) | U5 Mortality (per 1k) | Ventilators Allocated |
| :--- | :--- | :---: | :---: | :---: |
| **Lodhran** | Multan | 49.9% | 105 | 4 |
| **Chiniot** | Faisalabad | 50.1% | 94 | 3 |
| **Muzaffargarh** | Dera Ghazi Khan | 47.1% | 86 | 13 |
| **Bhakkar** | Sargodha | 51.8% | 78 | 9 |
| **Bahawalpur** | Bahawalpur | 50.3% | 72 | 46 |
| **Pakpattan** | Sahiwal | 52.7% | 72 | 3 |
| **Bahawalnagar** | Bahawalpur | 53.1% | 71 | 3 |

---

## 5. Reproduction Commands

```powershell
python scripts/clean_and_audit.py
python scripts/load_db.py
python scripts/run_queries.py
```
