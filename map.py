# file: dump_counties_via_proxy.py
import json
import sys
from playwright.sync_api import sync_playwright

# ======= PROXIES (try in order; stops at first that works) =======
PROXY_LIST = [
    
    ("216.10.27.159", 6837),   # US - Dallas
    ("136.0.207.84", 6661),    # US - Orem
    ("142.147.128.93", 6593),  # US - Ashburn
]

USERNAME = "bjqsivrh"
PASSWORD = "terabbnejqzc"

TARGET_URL = "https://licensing.fdacs.gov/access/agency.aspx"
COUNTY_SELECT = "#cphMain_COUNTY"

def get_context(p, ip, port):
    return p.chromium.launch(
        headless=True,
        proxy={
            "server": f"http://{ip}:{port}",
            "username": USERNAME,
            "password": PASSWORD,
        },
    ).new_context()

def try_proxy_and_fetch_map(p, ip, port):
    browser = None
    ctx = None
    try:
        browser = p.chromium.launch(
            headless=True,
            proxy={
                "server": f"http://{ip}:{port}",
                "username": USERNAME,
                "password": PASSWORD,
            },
        )
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(TARGET_URL, timeout=45000, wait_until="domcontentloaded")

        # ensure the county dropdown exists
        page.wait_for_selector(COUNTY_SELECT, timeout=15000)

        # grab all <option> values/text
        options = page.eval_on_selector_all(
            f"{COUNTY_SELECT} option",
            "opts => opts.map(o => ({ value: o.value, label: (o.textContent||'').trim() }))"
        )
        # build map (skip blanks/placeholders)
        county_map = {
            o["value"]: o["label"]
            for o in options
            if o.get("value") and o.get("label")
        }
        return county_map
    finally:
        try:
            if ctx:
                ctx.close()
        except:
            pass
        try:
            if browser:
                browser.close()
        except:
            pass

def main():
    print(">> Trying proxies to fetch county list via proxy...")
    with sync_playwright() as p:
        last_err = None
        for ip, port in PROXY_LIST:
            print(f"   - {ip}:{port} ...", end="", flush=True)
            try:
                county_map = try_proxy_and_fetch_map(p, ip, port)
                print(" OK")
                # sort by label for readability
                items = sorted(county_map.items(), key=lambda kv: kv[1].lower())
                print(f"\nFound {len(items)} counties:")
                for code, name in items:
                    print(f"{code:>4}  ->  {name}")

                # write to JSON file
                with open("county_map.json", "w", encoding="utf-8") as f:
                    json.dump(county_map, f, ensure_ascii=False, indent=2)
                print("\nSaved to county_map.json")
                return
            except Exception as e:
                last_err = e
                print(" FAIL")

        print("\nNo proxy worked. Last error:")
        print(last_err)
        sys.exit(1)

if __name__ == "__main__":
    main()
