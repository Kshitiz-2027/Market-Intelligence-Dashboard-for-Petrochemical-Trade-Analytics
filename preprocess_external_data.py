from pathlib import Path
import json
import re
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent
RAW_PPAC_XLSX = ROOT / "data" / "external" / "ppac" / "1786340011_Indias_Oil_Gas_Ready_Reckoner.xlsx"
RAW_PPAC_CSV = ROOT / "data" / "external" / "ppac" / "productconsumption.csv"
RAW_WB_XLSX = ROOT / "data" / "external" / "worldbank" / "CMO-Historical-Data-Monthly.xlsx"
OUT = ROOT / "data" / "processed"
PPAC_OUT = OUT / "ppac"
WB_OUT = OUT / "worldbank"  # Match the user's actual project folder name.
REPORT_OUT = OUT / "reports"
for folder in (PPAC_OUT, WB_OUT, REPORT_OUT):
    folder.mkdir(parents=True, exist_ok=True)

MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MONTH_MAP = {name: number for number, name in enumerate(MONTH_NAMES, 1)}


def _require_file(path: Path, label: str) -> None:
    if not path.exists():
        raise FileNotFoundError(f"{label} not found: {path}")


def _is_state_name(value) -> bool:
    if pd.isna(value):
        return False
    label = str(value).strip()
    if not label:
        return False
    lowered = label.lower()
    excluded = ("sub total", "region", "all india", "private direct", "total", "imports & sez")
    return not lowered.startswith(excluded)


def _canonical_state_name(value: str) -> str:
    label = str(value).strip()
    aliases = {
        "Jammu and Kashmir": "Jammu & Kashmir",
        "Dadra & Nagar Haveli and Daman & Diu": "Dadra & Nagar Haveli And Daman & Diu",
    }
    return aliases.get(label, label)


def normalize_ppac_monthly() -> pd.DataFrame:
    _require_file(RAW_PPAC_CSV, "PPAC monthly consumption CSV")
    df = pd.read_csv(RAW_PPAC_CSV)
    df.columns = [str(column).strip() for column in df.columns]
    required = ["Month", "Year", "PRODUCTS", "Quantity (000 Metric Tonnes)"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"PPAC monthly CSV is missing required columns: {missing}")

    df["Month"] = df["Month"].astype(str).str.strip().str.title()
    df["MonthNum"] = df["Month"].map(MONTH_MAP)
    df["Year"] = pd.to_numeric(df["Year"], errors="coerce")
    df["Quantity"] = pd.to_numeric(df["Quantity (000 Metric Tonnes)"], errors="coerce")
    df["Date"] = pd.to_datetime(
        dict(year=df["Year"], month=df["MonthNum"], day=1), errors="coerce"
    )
    df["Product"] = df["PRODUCTS"].astype(str).str.strip()
    df["Unit"] = "000 metric tonnes"
    df["Source"] = "PPAC monthly consumption CSV"
    df["UpdatedDate"] = pd.to_datetime(df.get("updated_date"), errors="coerce")
    output = df[["Date", "Year", "MonthNum", "Product", "Quantity", "Unit", "Source", "UpdatedDate"]]
    output = output.dropna(subset=["Date", "Quantity"]).sort_values(["Date", "Product"]).reset_index(drop=True)
    if output.duplicated(["Date", "Product"]).any():
        raise ValueError("PPAC monthly source contains duplicate Date/Product records.")
    output.to_csv(PPAC_OUT / "ppac_monthly_consumption.csv", index=False, date_format="%Y-%m-%d")
    return output


def normalize_ppac_annual() -> pd.DataFrame:
    _require_file(RAW_PPAC_XLSX, "PPAC Ready Reckoner workbook")
    raw = pd.read_excel(RAW_PPAC_XLSX, sheet_name="6.1", header=None)
    annual_columns = []
    for index, value in enumerate(raw.iloc[2]):
        if isinstance(value, str) and re.fullmatch(r"\s*\d{4}-\d{2}\s*", value):
            annual_columns.append((index, value.strip()))

    records = []
    for row_index in range(3, len(raw)):
        product = raw.iat[row_index, 1]
        if pd.isna(product):
            continue
        product = str(product).strip()
        if not product or product.lower().startswith(("total", "grand total")):
            continue
        for column_index, financial_year in annual_columns:
            value = pd.to_numeric(raw.iat[row_index, column_index], errors="coerce")
            if pd.notna(value):
                records.append({
                    "FinancialYear": financial_year,
                    "Product": product,
                    "Consumption": float(value),
                    "Unit": "million metric tonnes",
                    "Source": "PPAC Ready Reckoner",
                    "SourceSheet": "6.1",
                })
    output = pd.DataFrame(records).sort_values(["FinancialYear", "Product"]).reset_index(drop=True)
    if output.empty or output.duplicated(["FinancialYear", "Product"]).any():
        raise ValueError("PPAC annual consumption output is empty or contains duplicate keys.")
    output.to_csv(PPAC_OUT / "ppac_annual_consumption.csv", index=False)
    return output


def normalize_ppac_lpg_marketing() -> pd.DataFrame:
    """Extract the LPG marketing/supply-demand block from PPAC Table 7.1."""
    raw = pd.read_excel(RAW_PPAC_XLSX, sheet_name="7.1", header=None)
    financial_years = []
    for column_index, value in enumerate(raw.iloc[3]):
        if isinstance(value, str) and re.fullmatch(r"\s*\d{4}-\d{2}\s*", value):
            financial_years.append((column_index, value.strip()))

    metric_units = {
        "import dependency percentage of lpg^": "fraction",
    }
    records = []
    # Excel rows 6–18 contain LPG production, sales, imports and dependency.
    for row_index in range(5, min(18, len(raw))):
        metric = raw.iat[row_index, 2]
        if pd.isna(metric):
            continue
        metric = re.sub(r"\s+", " ", str(metric).strip())
        unit = metric_units.get(metric.lower(), "thousand metric tonnes")
        for column_index, financial_year in financial_years:
            value = pd.to_numeric(raw.iat[row_index, column_index], errors="coerce")
            if pd.notna(value):
                records.append({
                    "FinancialYear": financial_year,
                    "Metric": metric,
                    "Value": float(value),
                    "Unit": unit,
                    "Source": "PPAC Ready Reckoner",
                    "SourceSheet": "7.1",
                })
    output = pd.DataFrame(records).sort_values(["FinancialYear", "Metric"]).reset_index(drop=True)
    if output.empty or output.duplicated(["FinancialYear", "Metric"]).any():
        raise ValueError("PPAC LPG marketing output is empty or contains duplicate keys.")
    output.to_csv(PPAC_OUT / "ppac_lpg_marketing.csv", index=False)
    return output


def normalize_ppac_state_product_sales() -> pd.DataFrame:
    """Combine product sales from Tables 6.3A and 6.3B for FY 2025-26."""
    product_specs = {
        "6.3A": [
            ("LPG", 2, 3), ("Naphtha", 4, 5), ("MS", 6, 7),
            ("SKO", 8, 9), ("HSD", 10, 11), ("ATF", 12, 13),
        ],
        "6.3B": [
            ("LDO", 2, 3), ("FO/LSHS", 4, 5), ("Lubes & Greases", 6, 7),
            ("Bitumen", 8, 9), ("Pet Coke", 10, 11), ("Others", 12, 13),
        ],
    }
    records = []
    for sheet_name, specs in product_specs.items():
        raw = pd.read_excel(RAW_PPAC_XLSX, sheet_name=sheet_name, header=None)
        for row_index in range(4, len(raw)):
            state = raw.iat[row_index, 1]
            if not _is_state_name(state):
                continue
            state = _canonical_state_name(state)
            for product, sales_col, per_capita_col in specs:
                sales = pd.to_numeric(raw.iat[row_index, sales_col], errors="coerce")
                per_capita = pd.to_numeric(raw.iat[row_index, per_capita_col], errors="coerce")
                if pd.notna(sales):
                    records.append({
                        "FinancialYear": "2025-26",
                        "State": state,
                        "Product": product,
                        "Sales_TMT": float(sales),
                        "PerCapitaSales_Kg": float(per_capita) if pd.notna(per_capita) else np.nan,
                        "Unit": "thousand metric tonnes",
                        "Source": "PPAC Ready Reckoner",
                        "SourceSheet": sheet_name,
                    })

    # Total all POL products is provided only in Table 6.3B, columns O/P.
    raw_total = pd.read_excel(RAW_PPAC_XLSX, sheet_name="6.3B", header=None)
    for row_index in range(4, len(raw_total)):
        state = raw_total.iat[row_index, 1]
        if not _is_state_name(state):
            continue
        sales = pd.to_numeric(raw_total.iat[row_index, 14], errors="coerce")
        per_capita = pd.to_numeric(raw_total.iat[row_index, 15], errors="coerce")
        if pd.notna(sales):
            records.append({
                "FinancialYear": "2025-26",
                "State": _canonical_state_name(state),
                "Product": "Total all POL products",
                "Sales_TMT": float(sales),
                "PerCapitaSales_Kg": float(per_capita) if pd.notna(per_capita) else np.nan,
                "Unit": "thousand metric tonnes",
                "Source": "PPAC Ready Reckoner",
                "SourceSheet": "6.3B",
            })

    output = pd.DataFrame(records).sort_values(["State", "Product"]).reset_index(drop=True)
    if output.empty or output.duplicated(["State", "Product"]).any():
        raise ValueError("PPAC state product output is empty or contains duplicate State/Product records.")
    output.to_csv(PPAC_OUT / "ppac_state_product_sales.csv", index=False)
    return output


def normalize_ppac_state_annual_sales() -> pd.DataFrame:
    """Extract historical all-POL product sales by State/UT from Table 6.4A."""
    raw = pd.read_excel(RAW_PPAC_XLSX, sheet_name="6.4A", header=None)
    year_columns = []
    for column_index, value in enumerate(raw.iloc[2]):
        if isinstance(value, str) and re.fullmatch(r"\s*\d{4}-\d{2}\s*", value):
            year_columns.append((column_index, value.strip()))

    records = []
    for row_index in range(3, len(raw)):
        state = raw.iat[row_index, 0]
        if not _is_state_name(state):
            continue
        state = _canonical_state_name(state)
        for column_index, financial_year in year_columns:
            sales = pd.to_numeric(raw.iat[row_index, column_index], errors="coerce")
            if pd.notna(sales):
                records.append({
                    "FinancialYear": financial_year,
                    "State": state,
                    "Sales_TMT": float(sales),
                    "Unit": "thousand metric tonnes",
                    "Source": "PPAC Ready Reckoner",
                    "SourceSheet": "6.4A",
                })
    output = pd.DataFrame(records).sort_values(["FinancialYear", "State"]).reset_index(drop=True)
    if output.empty or output.duplicated(["FinancialYear", "State"]).any():
        raise ValueError("PPAC state annual sales output is empty or contains duplicate keys.")
    output.to_csv(PPAC_OUT / "ppac_state_annual_sales.csv", index=False)
    return output


def normalize_world_bank() -> pd.DataFrame:
    _require_file(RAW_WB_XLSX, "World Bank monthly price workbook")
    raw = pd.read_excel(RAW_WB_XLSX, sheet_name="Monthly Prices", header=None)
    series_row, unit_row, first_data_row = 4, 5, 6
    series = []
    for column in range(1, raw.shape[1]):
        name, unit = raw.iat[series_row, column], raw.iat[unit_row, column]
        if pd.notna(name):
            series.append((column, str(name).strip(), str(unit).strip() if pd.notna(unit) else ""))

    records = []
    for row_index in range(first_data_row, len(raw)):
        period = raw.iat[row_index, 0]
        if pd.isna(period):
            continue
        period = str(period).strip()
        match = re.fullmatch(r"(\d{4})M(\d{2})", period)
        if not match:
            continue
        date = pd.Timestamp(int(match.group(1)), int(match.group(2)), 1)
        for column, commodity, unit in series:
            value = raw.iat[row_index, column]
            if pd.isna(value) or str(value).strip() in {"…", "...", ""}:
                continue
            value = pd.to_numeric(value, errors="coerce")
            if pd.notna(value):
                records.append({
                    "Date": date,
                    "Commodity": commodity,
                    "Price": float(value),
                    "Unit": unit,
                    "Source": "World Bank Pink Sheet",
                    "SourcePeriod": period,
                })
    output = pd.DataFrame(records).sort_values(["Date", "Commodity"]).reset_index(drop=True)
    if output.empty or output.duplicated(["Date", "Commodity"]).any():
        raise ValueError("World Bank output is empty or contains duplicate Date/Commodity records.")
    output.to_csv(WB_OUT / "world_bank_monthly_prices.csv", index=False, date_format="%Y-%m-%d")
    return output


def main() -> None:
    monthly = normalize_ppac_monthly()
    annual = normalize_ppac_annual()
    lpg = normalize_ppac_lpg_marketing()
    state_products = normalize_ppac_state_product_sales()
    state_annual = normalize_ppac_state_annual_sales()
    world_bank = normalize_world_bank()

    report = {
        "ppac_monthly": {
            "rows": len(monthly),
            "date_start": str(monthly["Date"].min().date()),
            "date_end": str(monthly["Date"].max().date()),
            "duplicate_date_product_keys": int(monthly.duplicated(["Date", "Product"]).sum()),
            "unit": "thousand metric tonnes",
        },
        "ppac_annual": {
            "rows": len(annual),
            "financial_years": sorted(annual["FinancialYear"].unique().tolist()),
            "duplicate_financial_year_product_keys": int(annual.duplicated(["FinancialYear", "Product"]).sum()),
            "unit": "million metric tonnes",
            "source_sheet": "6.1",
        },
        "ppac_lpg_marketing": {
            "rows": len(lpg),
            "financial_years": sorted(lpg["FinancialYear"].unique().tolist()),
            "metrics": sorted(lpg["Metric"].unique().tolist()),
            "duplicate_financial_year_metric_keys": int(lpg.duplicated(["FinancialYear", "Metric"]).sum()),
            "source_sheet": "7.1",
        },
        "ppac_state_product_sales": {
            "rows": len(state_products),
            "states": int(state_products["State"].nunique()),
            "products": sorted(state_products["Product"].unique().tolist()),
            "duplicate_state_product_keys": int(state_products.duplicated(["State", "Product"]).sum()),
            "financial_year": "2025-26",
            "source_sheets": ["6.3A", "6.3B"],
        },
        "ppac_state_annual_sales": {
            "rows": len(state_annual),
            "states": int(state_annual["State"].nunique()),
            "financial_years": sorted(state_annual["FinancialYear"].unique().tolist()),
            "duplicate_financial_year_state_keys": int(state_annual.duplicated(["FinancialYear", "State"]).sum()),
            "source_sheet": "6.4A",
        },
        "world_bank_monthly_prices": {
            "rows": len(world_bank),
            "date_start": str(world_bank["Date"].min().date()),
            "date_end": str(world_bank["Date"].max().date()),
            "series": int(world_bank["Commodity"].nunique()),
            "duplicate_date_commodity_keys": int(world_bank.duplicated(["Date", "Commodity"]).sum()),
            "missing_prices_omitted_not_zero": True,
        },
        "validation_status": "passed",
        "notes": [
            "PPAC monthly quantities are in thousand metric tonnes; annual Table 6.1 quantities are in million metric tonnes.",
            "LPG Table 7.1 values are retained in their source units; import dependency remains a fraction in the normalized file.",
            "State product sales are FY 2025-26 values from Tables 6.3A and 6.3B; subtotal and region rows are excluded.",
            "State annual all-POL sales are from Table 6.4A; region totals and All India Total are excluded from state comparisons.",
            "State annual sales figures include private imports and SEZ sales according to the source footnote.",
            "World Bank blanks and ellipses remain missing; no interpolation or zero-filling is performed.",
            "No annual-to-monthly disaggregation is performed.",
        ],
    }
    (REPORT_OUT / "data_quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
