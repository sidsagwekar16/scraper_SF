import random
import time
import csv
import os
import json
from datetime import datetime
from playwright.sync_api import sync_playwright

# =========================
# CONFIGURATION
# =========================

proxy = {
    "server": "http://216.10.27.159:6837",
    "username": "bjqsivrh",
    "password": "terabbnejqzc"
}

output_file = "full_agency_data.csv"
progress_file = "county_progress.json"

# Parallel scraping configuration
MAX_CONCURRENT_TABS = 5  # Number of parallel tabs for profile scraping

# Counties we want to scrape
target_counties = [
   "Flagler", "Franklin", "Gadsden", "Gilchrist", "Glades", "Gulf",
    "Hamilton", "Hardee", "Hendry", "Hernando", "Highlands", "Hillsborough", "Holmes",
    "Indian River", "Jackson", "Jefferson", "Lafayette", "Lake", "Lee", "Leon", "Levy",
    "Liberty", "Madison", "Manatee", "Marion", "Martin", "Miami-Dade", "Monroe", "Nassau",
    "Okaloosa", "Okeechobee", "Orange", "Osceola", "Palm Beach", "Pasco", "Pinellas", "Polk",
    "Putnam", "Santa Rosa", "Sarasota", "Seminole", "St. Johns", "St. Lucie", "Sumter",
    "Suwannee", "Taylor", "Union", "Volusia", "Wakulla", "Walton", "Washington"
]
# done "Miami-Dade", "Broward", "Orange", "Hillsborough", "Palm Beach" ," Charlotte",Citrus, Clay,Collier,Columbia,Desoto
county_map = {
    "11": "Alachua",
    "00": "All",
    "52": "Baker",
    "23": "Bay",
    "45": "Bradford",
    "19": "Brevard",
    "10": "Broward",
    "58": "Calhoun",
    "53": "Charlotte",
    "47": "Citrus",
    "48": "Clay",
    "64": "Collier",
    "29": "Columbia",
    "34": "Desoto",
    "54": "Dixie",
    "02": "Duval",
    "09": "Escambia",
    "61": "Flagler",
    "59": "Franklin",
    "21": "Gadsden",
    "55": "Gilchrist",
    "60": "Glades",
    "66": "Gulf",
    "56": "Hamilton",
    "30": "Hardee",
    "49": "Hendry",
    "40": "Hernando",
    "27": "Highlands",
    "03": "Hillsborough",
    "51": "Holmes",
    "32": "Indian River",
    "25": "Jackson",
    "46": "Jefferson",
    "62": "Lafayette",
    "12": "Lake",
    "18": "Lee",
    "13": "Leon",
    "39": "Levy",
    "67": "Liberty",
    "35": "Madison",
    "15": "Manatee",
    "14": "Marion",
    "42": "Martin",
    "01": "Miami-Dade",
    "38": "Monroe",
    "41": "Nassau",
    "43": "Okaloosa",
    "57": "Okeechobee",
    "07": "Orange",
    "26": "Osceola",
    "06": "Palm Beach",
    "28": "Pasco",
    "04": "Pinellas",
    "05": "Polk",
    "22": "Putnam",
    "33": "Santa Rosa",
    "16": "Sarasota",
    "17": "Seminole",
    "20": "St. Johns",
    "24": "St. Lucie",
    "44": "Sumter",
    "31": "Suwannee",
    "37": "Taylor",
    "63": "Union",
    "08": "Volusia",
    "65": "Wakulla",
    "36": "Walton",
    "50": "Washington"
}

# =========================
# HELPER FUNCTIONS
# =========================

def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}")

def load_completed_counties():
    """Load the list of counties that have been fully scraped."""
    if os.path.exists(progress_file):
        with open(progress_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data.get("completed_counties", []))
    return set()

def mark_county_completed(county_name):
    """Mark a county as completed in the progress file."""
    completed = load_completed_counties()
    completed.add(county_name)
    with open(progress_file, "w", encoding="utf-8") as f:
        json.dump({"completed_counties": list(completed)}, f, indent=2)
    log(f"✅ Marked {county_name} as COMPLETED")

def safe_goto(page, url, max_retries=5):
    attempts = 0
    while attempts < max_retries:
        try:
            log(f"🌍 Navigating to {url} (attempt {attempts+1})...")
            page.goto(url, timeout=120000, wait_until="load")
            log(f"✅ Successfully loaded {url}")
            return True
        except Exception as e:
            attempts += 1
            log(f"⚠️ Goto failed (attempt {attempts}). Retrying...")
            time.sleep(random.uniform(3, 7))
    log(f"❌ Failed to load {url} after {max_retries} attempts.")
    return False

def scrape_profile_fast(page, profile_url):
    """Fast profile scraping - expects page to already be on the URL."""
    try:
        agency_name = page.locator("#cphMain_tcDtlAgyName h4").inner_text(timeout=5000).strip()
        license_number = page.locator("#cphMain_tcDtlLicNum").inner_text(timeout=3000).strip()
        status = page.locator("#cphMain_tcDtlStatus").inner_text(timeout=3000).strip()

        try:
            address_phone_text = page.locator("#cphMain_tcDtlPhysAdd").inner_text(timeout=3000).strip()
            address_lines = address_phone_text.split("\n")
            address = " ".join(address_lines[:-1]).strip()
            phone = address_lines[-1].strip()
        except:
            address = ""
            phone = ""

        try:
            principal = page.locator("#cphMain_tcDtlPrincipal1").inner_text(timeout=3000).strip()
        except:
            principal = ""

        try:
            companion_license = page.locator("#cphMain_tcDtlCompLic").inner_text(timeout=3000).strip()
        except:
            companion_license = ""

        return {
            "Agency Name": agency_name,
            "License Number": license_number,
            "Status": status,
            "Address": address,
            "Phone": phone,
            "Principal": principal,
            "Companion License": companion_license,
            "Profile URL": profile_url
        }
    except Exception as e:
        log(f"❌ Error scraping profile {profile_url}: {e}")
        return None

def scrape_batch_parallel(context, agencies_to_scrape, county_name, already_scraped_urls):
    """Scrape multiple profiles in parallel using multiple tabs."""
    results = []
    
    # Process in batches
    for i in range(0, len(agencies_to_scrape), MAX_CONCURRENT_TABS):
        batch = agencies_to_scrape[i:i + MAX_CONCURRENT_TABS]
        log(f"🚀 Opening {len(batch)} tabs in parallel...")
        
        # Open all tabs and navigate simultaneously
        pages_and_agencies = []
        for agency in batch:
            try:
                page = context.new_page()
                page.goto(agency['url'], timeout=30000, wait_until="domcontentloaded")
                pages_and_agencies.append((page, agency))
            except Exception as e:
                log(f"❌ Failed to open {agency['name']}: {e}")
        
        # Now scrape data from all open pages
        for page, agency in pages_and_agencies:
            try:
                data = scrape_profile_fast(page, agency['url'])
                if data:
                    with open(output_file, "a", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        writer.writerow([
                            data["Agency Name"],
                            data["License Number"],
                            data["Status"],
                            data["Address"],
                            data["Phone"],
                            data["Principal"],
                            data["Companion License"],
                            data["Profile URL"],
                            county_name
                        ])
                    already_scraped_urls.add(agency["url"])
                    log(f"✅ Saved {agency['name']}")
                    results.append(True)
                else:
                    log(f"🚨 Failed to scrape {agency['name']}")
                    results.append(False)
            except Exception as e:
                log(f"❌ Error processing {agency['name']}: {e}")
                results.append(False)
            finally:
                try:
                    page.close()
                except:
                    pass
        
        # Progress update
        log(f"📊 Progress: {i + len(batch)}/{len(agencies_to_scrape)} profiles completed")
        
        # Small delay between batches
        if i + MAX_CONCURRENT_TABS < len(agencies_to_scrape):
            time.sleep(random.uniform(1, 2))
    
    return results

# =========================
# MAIN FUNCTION
# =========================

def main():
    log("🚀 Starting Combined Scraper with Smart Skip and County Resume...")

    already_scraped_urls = set()
    completed_counties = load_completed_counties()

    # Load existing data
    if os.path.exists(output_file):
        with open(output_file, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                already_scraped_urls.add(row["Profile URL"])
        log(f"📂 Loaded {len(already_scraped_urls)} already scraped profiles.")
    
    if completed_counties:
        log(f"📋 Previously completed counties: {', '.join(sorted(completed_counties))}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, proxy=proxy)
        context = browser.new_context()
        page = context.new_page()

        # Create CSV if not exist
        if not os.path.exists(output_file):
            with open(output_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "Agency Name",
                    "License Number",
                    "Status",
                    "Address",
                    "Phone",
                    "Principal",
                    "Companion License",
                    "Profile URL",
                    "County"
                ])

        # Open the search page
        if not safe_goto(page, "https://licensing.fdacs.gov/access/agency.aspx"):
            return

        # Loop through selected counties
        for county_code, county_name in county_map.items():
            if county_name not in target_counties:
                continue

            # Skip if already completed
            if county_name in completed_counties:
                log(f"⏭️ County {county_name} already completed. Skipping.")
                continue

            log(f"🏙️ Scraping County: {county_name}...")

            try:
                # Navigate back to search page before each county (in case we're stuck elsewhere)
                log("🔄 Navigating to search page...")
                if not safe_goto(page, "https://licensing.fdacs.gov/access/agency.aspx"):
                    log(f"⚠️ Failed to load search page for {county_name}. Skipping.")
                    continue
                
                time.sleep(random.uniform(1, 2))
                
                # Reset filters
                page.select_option("#cphMain_CATEGORY", label="B - Security Agency")
                page.select_option("#cphMain_COUNTY", value=county_code)
                page.click("#Submit")
                page.wait_for_selector('table#cphMain_Table6', timeout=60000)

                county_has_results = False
                
                while True:
                    log("🔎 Scraping current listing page...")

                    # Check for "End of file has been reached" message
                    try:
                        end_of_file_text = page.locator("h1:has-text('Public Access System')").text_content(timeout=2000)
                        if "End of file has been reached" in page.content():
                            log(f"🏁 Reached end of results for {county_name}")
                            break
                    except:
                        pass

                    agency_rows = page.query_selector_all('table#cphMain_Table6 tr[id^="cphMain_trAgySrch"]')

                    # Check if county has no results
                    if len(agency_rows) == 0:
                        log(f"ℹ️ No agencies found in {county_name}")
                        break

                    county_has_results = True
                    agencies = []
                    for row in agency_rows:
                        try:
                            link_elem = row.query_selector("td a")
                            agency_name = link_elem.inner_text().strip()
                            relative_url = link_elem.get_attribute("href")
                            full_url = "https://licensing.fdacs.gov/access/" + relative_url
                            agencies.append({"name": agency_name, "url": full_url})
                            log(f"📋 Found agency: {agency_name}")
                        except Exception as e:
                            log(f"⚠️ Error reading row: {e}")
                            continue

                    # Filter out already scraped agencies
                    agencies_to_scrape = [
                        agency for agency in agencies 
                        if agency["url"] not in already_scraped_urls
                    ]
                    
                    skipped_count = len(agencies) - len(agencies_to_scrape)
                    if skipped_count > 0:
                        log(f"⏭️ Skipping {skipped_count} already scraped agencies")
                    
                    if agencies_to_scrape:
                        log(f"🔥 Scraping {len(agencies_to_scrape)} profiles in batches of {MAX_CONCURRENT_TABS}...")
                        scrape_batch_parallel(context, agencies_to_scrape, county_name, already_scraped_urls)

                    # Try to click next
                    try:
                        next_button = page.query_selector("#rsltNextList")
                        if next_button and next_button.is_enabled():
                            log("➡️ Moving to Next Page...")
                            next_button.click()
                            
                            # Wait a moment for page to load
                            time.sleep(random.uniform(2, 3))
                            
                            # Check if we hit the "End of file" page
                            if "End of file has been reached" in page.content():
                                log(f"🏁 Reached end of results for {county_name}")
                                break
                            
                            # Otherwise wait for table
                            try:
                                page.wait_for_selector('table#cphMain_Table6', timeout=15000)
                            except:
                                log(f"⚠️ Table not found - likely reached end of results")
                                break
                            
                            time.sleep(random.uniform(2, 3))
                        else:
                            log("🏁 No more pages in this county.")
                            break
                    except Exception as e:
                        log(f"⚠️ Error clicking next: {e}")
                        break

                # Mark county as completed
                mark_county_completed(county_name)
                log(f"🎉 Completed scraping {county_name}")

            except Exception as e:
                error_msg = str(e)
                log(f"❌ Error processing county {county_name}: {error_msg}")
                
                # If browser/page was closed, don't mark as completed - we need to restart
                if "has been closed" in error_msg or "Target closed" in error_msg:
                    log(f"🚨 Browser was closed. County {county_name} NOT marked as completed.")
                    log(f"💡 Please restart the script to continue from this county.")
                    break  # Exit the county loop entirely
                else:
                    # For other errors, mark as completed to avoid infinite retry
                    log(f"⏭️ Moving to next county...")
                    mark_county_completed(county_name)
                    continue

        browser.close()

# =========================
# ENTRY POINT
# =========================

if __name__ == "__main__":
    main()
