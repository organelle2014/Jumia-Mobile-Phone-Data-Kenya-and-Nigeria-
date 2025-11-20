from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import pandas as pd
import json
import re
import time

def scrape_jumia_selenium_comprehensive(max_pages=10):

    chrome_options = Options()
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    chrome_options.add_argument("--window-size=1920,1080")
    
    driver = webdriver.Chrome(options=chrome_options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    
    all_products = []
    product_skus = set()  
    
    try:
        for page in range(1, max_pages + 1):
            if page == 1:
                url = "https://www.jumia.co.ke/phones-tablets/"
            else:
                url = f"https://www.jumia.co.ke/phones-tablets/?page={page}"
            
            print(f"\n📄 Loading page {page}: {url}")
            driver.get(url)
            
            try:
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
            except TimeoutException:
                print(f"Timeout loading page {page}")
                continue
            
            print("🔄 Scrolling to load all products...")
            last_height = driver.execute_script("return document.body.scrollHeight")
            scroll_attempts = 0
            
            while scroll_attempts < 3:
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(2)
                
                new_height = driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    break
                last_height = new_height
                scroll_attempts += 1

            time.sleep(3)
            
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            
            script_tags = soup.find_all('script')
            page_products_count = 0
            
            for script in script_tags:
                if script.string and 'window.__STORE__' in script.string:
                    script_content = script.string
                    match = re.search(r'window\.__STORE__\s*=\s*({.*?});', script_content, re.DOTALL)
                    if match:
                        json_str = match.group(1)
                        try:
                            store_data = json.loads(json_str)
                            products = store_data.get('products', [])
                            print(f"Found {len(products)} products on page {page}")
                            
                            for product in products:
                                sku = product.get('sku')
                                if sku and sku not in product_skus:  #Avoid duplicates
                                    product_skus.add(sku)
                                    product_info = {
                                        'page': page,
                                        'sku': sku,
                                        'name': product.get('name', 'N/A'),
                                        'display_name': product.get('displayName', 'N/A'),
                                        'brand': product.get('brand', 'N/A'),
                                        'current_price': product.get('prices', {}).get('price', 'N/A'),
                                        'raw_price': product.get('prices', {}).get('rawPrice', 'N/A'),
                                        'old_price': product.get('prices', {}).get('oldPrice', 'N/A'),
                                        'discount': product.get('prices', {}).get('discount', 'N/A'),
                                        'rating': product.get('rating', {}).get('average', 'N/A'),
                                        'total_ratings': product.get('rating', {}).get('totalRatings', 0),
                                        'image': product.get('image', 'N/A'),
                                        'url': 'https://www.jumia.co.ke' + product.get('url', '') if product.get('url') else 'N/A',
                                        'categories': ', '.join(product.get('categories', [])),
                                        'is_shop_express': product.get('isShopExpress', False),
                                        'seller_id': product.get('sellerId', 'N/A')
                                    }
                                    all_products.append(product_info)
                                    page_products_count += 1
                                    print(f"✅ [{page}] {product_info['name'][:35]}... - {product_info['current_price']}")
                            
                            break
                            
                        except json.JSONDecodeError as e:
                            print(f"JSON Error on page {page}: {e}")
                            continue
            
            print(f"Page {page}: Added {page_products_count} new products")
            
            if page_products_count == 0 and page > 1:
                print("No new products found. Reached the end.")
                break
            
            try:
                next_button = driver.find_element(By.CSS_SELECTOR, 'a[aria-label="Next Page"]')
                if not next_button.is_enabled():
                    print("Next page button disabled. Stopping.")
                    break
            except NoSuchElementException:
                print("No next page button found. Stopping.")
                break
            
            if page < max_pages:
                delay = 2 + (page % 3)  
                print(f"Waiting {delay} seconds before next page...")
                time.sleep(delay)
        
        return pd.DataFrame(all_products)
        
    except Exception as e:
        print(f"Error: {e}")
        return pd.DataFrame()
    
    finally:
        driver.quit()
        print("🔚 Browser closed")

def analyze_results(df):
    """Analyze and display scraping results"""
    if df.empty:
        print("No data to analyze")
        return
    
    print(f"\nSCRAPING RESULTS ANALYSIS")
    print("=" * 50)
    print(f"Total unique products: {len(df)}")
    print(f"Pages scraped: {df['page'].max()}")
    print(f"Unique brands: {df['brand'].nunique()}")
    print(f"Average rating: {df['rating'].mean():.2f}")
    print(f"Products with discount: {(df['discount'] != 'N/A').sum()}")
    print(f"Shop Express products: {df['is_shop_express'].sum()}")
    
    print(f"\nProducts per page:")
    page_counts = df['page'].value_counts().sort_index()
    for page, count in page_counts.items():
        print(f"   Page {page}: {count} products")
    
    print(f"\nTop brands:")
    brand_counts = df['brand'].value_counts().head(10)
    for brand, count in brand_counts.items():
        print(f"   {brand}: {count} products")
    
    # Price analysis
    try:
        prices = pd.to_numeric(df['raw_price'].replace('N/A', 0), errors='coerce')
        print(f"\nPrice range: KSh {prices.min():,.0f} - KSh {prices.max():,.0f}")
        print(f"Average price: KSh {prices.mean():,.0f}")
    except:
        print("\nPrice analysis not available")


print("Starting Jumia Kenya Comprehensive Scraper...")
print("Category: Phones & Tablets")
print("Multiple pages will be scraped for complete data")


df = scrape_jumia_selenium_comprehensive(max_pages=10)

if not df.empty:
    # Save to CSV
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = f'jumia_kenya_phones{timestamp}.csv'
    df.to_csv(filename, index=False, encoding='utf-8')
    
    print(f"\nSUCCESS! Saved {len(df)} products to {filename}")
    analyze_results(df)
    
else:
    print("No data scraped. The website might be blocking requests or the structure changed.")