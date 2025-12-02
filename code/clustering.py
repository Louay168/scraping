from pathlib import Path
import pandas as pd
from typing import Optional


def resolve_clean_csv_path() -> Optional[Path]:
    candidates = [
        Path("jumia_products_clean.csv"),
        Path(__file__).resolve().parent / "jumia_products_clean.csv",
        Path(__file__).resolve().parent.parent / "jumia_products_clean.csv",
        Path("Projet") / "jumia_products_clean.csv",
    ]
    for p in candidates:
        try:
            if p.exists():
                return p
        except Exception:
            continue
    return None


def price_to_band(p: float) -> str:
    if p < 1000:
        return "0–1k"
    elif p < 2000:
        return "1k–2k"
    elif p < 3000:
        return "2k–3k"
    elif p < 6000:
        return "3k–6k"
    elif p <= 10000:
        return "6k–10k"
    else:
        return ">10k"


def main():
    src = resolve_clean_csv_path()
    if src is None:
        raise FileNotFoundError("Could not locate jumia_products_clean.csv")

    df = pd.read_csv(src, encoding="utf-8-sig")
    if "Price (DH)" not in df.columns:
        raise ValueError("Expected 'Price (DH)' column in cleaned CSV")

    # Create Cluster column using fixed price bands
    df["Cluster"] = df["Price (DH)"].apply(lambda x: price_to_band(float(x)) if pd.notnull(x) else "Unknown")

    out_path = src.parent / "jumia_products_clusters.csv"
    df.to_csv(out_path, index=False, encoding="utf-8-sig")

    # Print summary
    counts = df["Cluster"].value_counts()
    print("Saved:", out_path)
    print("Cluster counts:")
    print(counts.to_string())


if __name__ == "__main__":
    main()