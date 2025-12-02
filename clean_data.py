import pandas as pd
import re

RAW_FILE = "../jumia_products_fixed.csv"
CLEAN_FILE = "../jumia_products_clean.csv"

def detect_columns(df):
    price_col = None
    for col in df.columns:
        if any(x in col.lower() for x in ["price", "prix", "montant"]):
            price_col = col
            break
    cat_col = None
    for col in df.columns:
        if any(x in col.lower() for x in ["cat", "categor", "section"]):
            cat_col = col
            break
    name_col = None
    for col in df.columns:
        if any(x in col.lower() for x in ["product", "name", "nom", "title", "produit"]):
            name_col = col
            break
    url_col = None
    for col in df.columns:
        if "url" in col.lower():
            url_col = col
            break
    return price_col, cat_col, name_col, url_col

# Replace the price cleaner with a more robust parser

def clean_price(price_str):
    if pd.isna(price_str):
        return None
    s = str(price_str).strip()
    # Normalize non-breaking spaces
    s = s.replace("\u00A0", " ")
    # Capture the first plausible price token
    m = re.search(r"(\d{1,3}(?:[\s.,]\d{3})+(?:[.,]\d{2})?|\d+[.,]\d{2}|\d+)", s)
    if not m:
        return None
    token = m.group(1)
    # If both separators are present, treat the last separator as decimal
    last_comma = token.rfind(',')
    last_dot = token.rfind('.')
    last_sep_pos = max(last_comma, last_dot)
    if last_sep_pos != -1 and (token.count(',') + token.count('.') > 1):
        integer_part = re.sub(r"[^0-9]", "", token[:last_sep_pos])
        decimal_part = re.sub(r"[^0-9]", "", token[last_sep_pos + 1:])
        normalized = f"{integer_part}.{decimal_part}" if decimal_part else integer_part
    else:
        # Single or no separator: comma is decimal, dot is decimal
        normalized = token.replace(',', '.')
        normalized = re.sub(r"[^0-9.]", "", normalized)
        # Remove thousands dot if accidentally present before 3 digits groups
        if normalized.count('.') > 1:
            # keep only the last dot as decimal
            parts = normalized.split('.')
            normalized = ''.join(parts[:-1]) + '.' + parts[-1]
    try:
        val = float(normalized)
        # Guard against absurd values: drop if > 1,000,000 DH (likely parsing noise)
        return val if val <= 1_000_000 else None
    except Exception:
        return None

def main():
    try:
        df = pd.read_csv(RAW_FILE, encoding="utf-8-sig")
    except FileNotFoundError:
        print(f"File {RAW_FILE} not found")
        return
    price_col, cat_col, name_col, url_col = detect_columns(df)
    df["Price_DH"] = df[price_col].apply(clean_price)
    df = df.dropna(subset=["Price_DH"])
    df = df[(df["Price_DH"] >= 0) & (df["Price_DH"] <= 10000)]
    if cat_col and cat_col in df.columns:
        df["Category"] = df[cat_col].astype(str).str.strip()
        df["Category"] = df["Category"].replace({"nan": "Unknown", "": "Unknown", "None": "Unknown"})
        df["Category"] = df["Category"].str.replace("Vêtements & Chaussures", "Mode", regex=False)
        df["Category"] = df["Category"].str.replace("Maison, cuisine & bureau", "Maison & Cuisine", regex=False)
        df["Category"] = df["Category"].str.replace("Téléphone & Tablette", "Smartphones & Tablettes", regex=False)
    else:
        df["Category"] = "Unknown"
    if name_col and name_col in df.columns:
        df["Product_Name"] = df[name_col].astype(str).str.strip()
        df["Product_Name"] = df["Product_Name"].replace({"nan": "Unknown Product"})
    else:
        df["Product_Name"] = "Unknown Product"
    if url_col and url_col in df.columns:
        df["Product_URL"] = df[url_col].astype(str).str.strip()
        df["Product_URL"] = df["Product_URL"].replace({"nan": "", "None": ""})
    else:
        df["Product_URL"] = ""
    df = df.drop_duplicates(subset=["Product_Name", "Price_DH"], keep="first")
    clean_df = pd.DataFrame({
        "Product Name": df["Product_Name"],
        "Category": df["Category"],
        "Price (DH)": df["Price_DH"],
        "Product URL": df["Product_URL"]
    })
    clean_df = clean_df.sort_values("Price (DH)").reset_index(drop=True)
    clean_df.to_csv(CLEAN_FILE, index=False, encoding="utf-8-sig")
    print(f"Saved {len(clean_df)} rows to {CLEAN_FILE}")

if __name__ == "__main__":
    main()
