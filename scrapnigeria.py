from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import pandas as pd
import json
import re
import time

def scrape_jumia_ng_all_pages(max_pages=5):
    chrome_options = Options()
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    driver = webdriver.Chrome(options=chrome_options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    
    all_products = []
    product_skus = set()  
    
    try:
        for page in range(1, max_pages + 1):
            if page == 1:
                url = "https://www.jumia.com.ng/phones-tablets/"
            else:
                url = f"https://www.jumia.com.ng/phones-tablets/?page={page}"
            
            print(f"Loading page {page}: {url}")
            driver.get(url)
            
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            time.sleep(3)
            
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            
            script_tags = soup.find_all('script')
            for script in script_tags:
                if script.string and 'window.__STORE__' in script.string:
                    script_content = script.string
                    match = re.search(r'window\.__STORE__\s*=\s*({.*?});', script_content, re.DOTALL)
                    if match:
                        json_str = match.group(1)
                        try:
                            store_data = json.loads(json_str)
                            products = store_data.get('products', [])
                            print(f"Page {page}: Found {len(products)} products")
                            
                            for product in products:
                                sku = product.get('sku')
                                if sku and sku not in product_skus:  #Avoid duplicates
                                    product_skus.add(sku)
                                    product_info = {
                                        'page': page,
                                        'sku': sku,
                                        'name': product.get('name', 'N/A'),
                                        'brand': product.get('brand', 'N/A'),
                                        'current_price': product.get('prices', {}).get('price', 'N/A'),
                                        'raw_price': product.get('prices', {}).get('rawPrice', 'N/A'),
                                        'old_price': product.get('prices', {}).get('oldPrice', 'N/A'),
                                        'discount': product.get('prices', {}).get('discount', 'N/A'),
                                        'rating': product.get('rating', {}).get('average', 'N/A'),
                                        'reviews': product.get('rating', {}).get('totalRatings', 'N/A'),
                                        'image': product.get('image', 'N/A'),
                                        'url': 'https://www.jumia.com.ng' + product.get('url', '') if product.get('url') else 'N/A',
                                        'categories': ', '.join(product.get('categories', [])),
                                        'is_shop_express': product.get('isShopExpress', False)
                                    }
                                    all_products.append(product_info)
                                    print(f"Page {page}: ✓ {product_info['name'][:30]}...")
                            
                            break
                            
                        except json.JSONDecodeError as e:
                            print(f"JSON Error on page {page}: {e}")
                            continue
            
            next_page = soup.find('a', {'aria-label': 'Next Page'})
            if not next_page and page < max_pages:
                print(f"No more pages found. Stopping at page {page}")
                break
            
            if page < max_pages:
                time.sleep(2)
        
        return pd.DataFrame(all_products)
        
    except Exception as e:
        print(f"Error: {e}")
        return pd.DataFrame()
    
    finally:
        driver.quit()
print("Scraping ALL products from multiple pages...")
df_all = scrape_jumia_ng_all_pages(max_pages=5)

if not df_all.empty:
    df_all.to_csv('jumia_nigeria_all_products.csv', index=False, encoding='utf-8')
    print(f"🎉 Saved {len(df_all)} unique products to jumia_nigeria_all_products.csv")
    print(f"Products distribution by page:")
    print(df_all['page'].value_counts().sort_index())
else:
    print("No data scraped")