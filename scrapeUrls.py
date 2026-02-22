import os
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys

# Reuse authentication helper from wordsoup
from downloadfiles import start_authenticated_browser


def find_search_input(driver, timeout=10):
    """Find the 'Search Full Epstein Library' search input field.
    
    Looks for the form/container with "Search Full Epstein Library" label
    and returns the input field within it.
    """
    try:
        # Look for the form that contains "Search Full Epstein Library" text
        # Find the closest form ancestor to the label
        label = WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Search Full Epstein Library')]"))
        )
        # Get the parent form or container
        form = label.find_element(By.XPATH, "ancestor::form[1] | ancestor::div[contains(@class, 'search')][1] | ancestor::div[1]")
        # Find input within this container
        input_el = form.find_element(By.XPATH, ".//input[@type='search' or @type='text' or @name='search_api_fulltext']")
        if input_el:
            return input_el
    except Exception as e:
        print(f"  [DEBUG] Error finding 'Search Full Epstein Library' input: {e}")
    
    # Fallback: try common selectors in order
    selectors = [
        "input[name='search_api_fulltext']",
        "input[type='search']",
        "input[placeholder*='Search']",
        "input[id*='edit-search-api-fulltext']",
        "input[name='search']",
    ]
    for sel in selectors:
        try:
            el = WebDriverWait(driver, timeout).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, sel))
            )
            return el
        except Exception:
            continue
    return None


def collect_result_links(driver):
    """Collect candidate file links from the current search results page.

    Prioritize links that contain '/epstein/files/' and also capture anchors
    whose nearby snippet or aria-label contains 'no images produced'.
    """
    anchors = driver.find_elements(By.TAG_NAME, 'a')
    found = set()
    for a in anchors:
        try:
            href = a.get_attribute('href') or ''
            if '/epstein/files/' in href:
                found.add(href)
                continue

            txt = (a.text or '') + ' ' + (a.get_attribute('aria-label') or '')
            if 'no images produced' in txt.lower() and href:
                found.add(href)
        except Exception:
            continue
    return list(found)


def find_next_page_button(driver):
    """Find the next page button element (not the URL)."""
    # try typical next link labels (case-insensitive text)
    candidates = driver.find_elements(By.TAG_NAME, 'a')
    for a in candidates:
        try:
            txt = (a.text or '').strip()
            txt_lower = txt.lower()
            # Match 'Next', 'next', 'Next ›', '›', '>>', etc.
            if txt_lower in ('next', 'next ›', '›', '››', '>', '>>') or (txt == '›' or txt == '»'):
                print(f"  [DEBUG] Found next button ('{txt}')")
                return a
            # Also try button-like elements that say next
            if 'next' in txt_lower:
                print(f"  [DEBUG] Found next-like button ('{txt}')")
                return a
        except Exception:
            continue
    
    return None


def scrape_no_images(query='no images produced', max_pages=50, out_file='urls.txt', headless=False):
    start_url = 'https://www.justice.gov/epstein'
    driver = start_authenticated_browser(start_url, headless=headless)
    if not driver:
        print('Authentication failed; aborting scrape')
        return False

    try:
        # Find search input
        search_input = find_search_input(driver, timeout=10)
        if not search_input:
            print('Search input not found on page; using search URL fallback')
            encoded = query.replace(' ', '+')
            search_url = f'https://www.justice.gov/search/site/{encoded}'
            driver.get(search_url)
            time.sleep(1)
        else:
            try:
                search_input.clear()
            except Exception:
                pass
            search_input.send_keys(query)
            search_input.send_keys(Keys.ENTER)

        collected = []
        page = 0
        while page < max_pages:
            page += 1
            print(f'Collecting results page {page}...')
            # Wait for the page to load after navigation
            time.sleep(2)

            # Collect candidate file links
            links = collect_result_links(driver)
            print(f"  [DEBUG] Found {len(links)} links on page {page}")
            for l in links:
                if l not in collected:
                    collected.append(l)
            print(f"  [DEBUG] Total collected so far: {len(collected)}")

            # Move to next page by clicking the Next button (not navigating URL)
            nxt_button = find_next_page_button(driver)
            if not nxt_button:
                print('No next page button found; stopping')
                break
            try:
                print(f"  [DEBUG] Clicking next button")
                # Scroll button into view before clicking
                driver.execute_script("arguments[0].scrollIntoView(true);", nxt_button)
                time.sleep(0.5)
                nxt_button.click()
                time.sleep(2)  # Wait for new results to load after click
            except Exception as e:
                print(f"  [DEBUG] Error clicking next button: {e}")
                break

        # Write unique urls to file
        if collected:
            with open(out_file, 'w', encoding='utf-8') as f:
                for u in collected:
                    f.write(u + '\n')
            print(f'Wrote {len(collected)} URLs to {out_file}')
        else:
            print('No URLs collected')

        return True
    finally:
        try:
            driver.quit()
        except Exception:
            pass


if __name__ == '__main__':
    # Default invocation: scrape and save to urls.txt
    scrape_no_images()
