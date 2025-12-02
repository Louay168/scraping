import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
import os

BASE_URL = "https://www.jumia.ma"
ALL_CATEGORIES_URL = "https://www.jumia.ma/all-categories/"
OUTPUT_FILE = "jumia_products_fixed.csv"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0"
]

def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Referer": BASE_URL,
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }

MIN_DELAY = 2.0
MAX_DELAY = 5.0

def random_sleep():
    time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

def save_progress(products, filename=OUTPUT_FILE):
    if products:
        df = pd.DataFrame(products)
        df.drop_duplicates(subset=["Product Name", "Price"], inplace=True)
        df.to_csv(filename, index=False, encoding="utf-8-sig")
        print(f"Saved {len(df)} products to {filename}")

def scrape_categories():
    try:
        response = requests.get(ALL_CATEGORIES_URL, headers=get_headers(), timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        categories = []
        seen_urls = set()
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            text = a.get_text(strip=True)
            if not text or len(text) > 50 or len(text) < 2:
                continue
            if any(skip in text.lower() or skip in href.lower() for skip in ["vendez", "market-place", "العربية", "ar/", "login", "cart", "account", "help", "seller"]):
                continue
            if href.startswith("http"):
                full_url = href.split("?")[0].split("#")[0]
            elif href.startswith("/"):
                full_url = BASE_URL + href.split("?")[0].split("#")[0]
            else:
                continue
            if (full_url.count("/") >= 4 and "jumia.ma" in full_url and full_url not in seen_urls):
                seen_urls.add(full_url)
                categories.append({"name": text, "url": full_url})
        if len(categories) < 8:
            fallback = [
                {"name": "Téléphones", "url": f"{BASE_URL}/telephone-tablette/"},
                {"name": "Électronique", "url": f"{BASE_URL}/electronique/"},
                {"name": "Informatique", "url": f"{BASE_URL}/ordinateurs-accessoires-informatique/"},
                {"name": "Maison", "url": f"{BASE_URL}/maison-cuisine-jardin/"},
                {"name": "Mode", "url": f"{BASE_URL}/fashion-mode/"},
                {"name": "Beauté", "url": f"{BASE_URL}/beaute-hygiene-sante/"},
                {"name": "Sports", "url": f"{BASE_URL}/sports-loisirs/"},
                {"name": "Supermarché", "url": f"{BASE_URL}/epicerie/"},
            ]
            categories.extend(fallback)
        unique = []
        for cat in categories:
            if cat["url"] not in [c["url"] for c in unique]:
                unique.append(cat)
        return unique[:12]
    except Exception:
        return []

def scrape_products(category_url, category_name, max_pages=5, retries=3):
    products = []
    for page in range(1, max_pages + 1):
        url = f"{category_url}?page={page}#catalog-listing"
        for attempt in range(retries):
            try:
                response = requests.get(url, headers=get_headers(), timeout=30)
                if response.status_code == 200:
                    break
                elif response.status_code in (403, 429):
                    random_sleep()
                    continue
                else:
                    if attempt == retries - 1:
                        return products
                    random_sleep()
                    continue
            except Exception:
                if attempt == retries - 1:
                    return products
                random_sleep()
                continue
        soup = BeautifulSoup(response.text, "html.parser")
        product_articles = soup.find_all("article", class_=lambda x: x and "prd" in x)
        if not product_articles:
            break
        for article in product_articles:
            try:
                name_elem = article.find("h3") or article.find("span", class_=lambda x: x and "name" in x)
                price_elem = article.find("div", class_=lambda x: x and ("prc" in x or "price" in x))
                link_elem = article.find("a", href=True)
                if not link_elem:
                    continue
                name = name_elem.get_text(strip=True) if name_elem else "N/A"
                price = price_elem.get_text(strip=True) if price_elem else "N/A"
                link = BASE_URL + link_elem["href"] if link_elem["href"].startswith("/") else link_elem["href"]
                if "N/A" in name or len(name) < 3:
                    continue
                products.append({
                    "Category": category_name,
                    "Product Name": name,
                    "Price": price,
                    "Product URL": link
                })
            except Exception:
                continue
        if len(products) >= 200:
            break
        random_sleep()
    return products

def main():
    all_products = []
    if os.path.exists(OUTPUT_FILE):
        try:
            df = pd.read_csv(OUTPUT_FILE)
            all_products = df.to_dict('records')
        except Exception:
            pass
    categories = scrape_categories()
    if not categories:
        print("No categories found")
        return
    for category in categories:
        if len(all_products) >= 800:
            break
        cat_products = scrape_products(category["url"], category["name"], max_pages=5)
        new_products = [p for p in cat_products if p not in all_products]
        all_products.extend(new_products)
        save_progress(all_products)
        random_sleep()
    if all_products:
        save_progress(all_products)

if __name__ == "__main__":
    main()
