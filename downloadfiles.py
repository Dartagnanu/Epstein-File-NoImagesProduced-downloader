import requests
import os
import time
import base64
from urllib.parse import urlparse, unquote
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service

def detect_real_file_type(content):
    """Detect actual file type from content magic bytes."""
    # Check for various file signatures
    if content.startswith(b'%PDF'):
        return '.pdf'
    elif content.startswith(b'PK\x03\x04'):
        # ZIP-based: could be DOCX, XLSX, PPTX
        if b'word' in content[:10000].lower() or b'document.xml' in content[:10000]:
            return '.docx'
        elif b'sheet' in content[:10000].lower() or b'xl/' in content[:10000]:
            return '.xlsx'
        elif b'slide' in content[:10000].lower() or b'presentation' in content[:10000]:
            return '.pptx'
        else:
            return '.zip'
    elif content.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    elif content.startswith(b'\x89PNG'):
        return '.png'
    elif content.startswith(b'GIF8'):
        return '.gif'
    elif content.startswith(b'RIFF') and b'WAVE' in content[:12]:
        return '.wav'
    elif b'ftyp' in content[:32]:
        return '.mp4'
    elif content.startswith(b'ID3') or content.startswith(b'\xff\xfb'):
        return '.mp3'
    elif content.startswith(b'Rar!'):
        return '.rar'
    elif content.startswith(b'\x1f\x8b'):
        return '.gz'
    
    return None

def is_error_page(content):
    """Check if content is an error/placeholder page."""
    try:
        text = content.decode('utf-8', errors='ignore').lower()
        error_indicators = [
            'no images produced',
            'native placeholder',
            'native placeholder no images produced',
            '404 not found',
            'error 404',
            'file not found',
            'page not found',
            'access denied',
            'forbidden',
            '<!doctype html',
            'verification',
            'age verification',
            'are you 18'
        ]
        if any(indicator in text for indicator in error_indicators):
            return True
        
        # Aggressively check for small PDF files (likely placeholders)
        # Real documents are usually much larger
        if content.startswith(b'%PDF'):
            if len(content) < 15000:  # Increased threshold
                # Check if it contains error text in the PDF content
                if 'no images produced' in text or 'native placeholder' in text or 'efa' in text.lower():
                    return True
        
        return False
    except:
        return False


def fetch_via_browser(session_driver, fetch_url, timeout=60):
    """Fetch binary content via browser session using fetch() and return bytes.

    Returns (True, bytes) on success or (False, error_message) on failure.
    """
    script = '''
var url = arguments[0];
var callback = arguments[arguments.length-1];
fetch(url, {credentials: 'include'}).then(function(resp) {
  if (!resp.ok) { callback({status: resp.status}); return; }
  return resp.arrayBuffer().then(function(buf) {
    var bytes = new Uint8Array(buf);
    var binary = '';
    var chunkSize = 0x8000;
    for (var i = 0; i < bytes.length; i += chunkSize) {
      var sub = bytes.subarray(i, i + chunkSize);
      binary += String.fromCharCode.apply(null, sub);
    }
    try {
      var b64 = btoa(binary);
      callback({status:200, base64: b64});
    } catch(e) {
      callback({status: 'err', msg: String(e)});
    }
  });
}).catch(function(e) { callback({status:'err', msg: String(e)}); });
'''
    try:
        result = session_driver.execute_async_script(script, fetch_url)
        if not isinstance(result, dict):
            return (False, 'unexpected fetch result')
        if result.get('status') == 200 and 'base64' in result:
            try:
                data = base64.b64decode(result['base64'])
                return (True, data)
            except Exception as e:
                return (False, f'base64 decode error: {e}')
        else:
            return (False, f"fetch-status-{result.get('status')} {result.get('msg','')}")
    except Exception as e:
        return (False, str(e))


def start_authenticated_browser(auth_url, headless=False):
    """Start Chrome, navigate to auth_url and complete verifications.

    Returns a webdriver instance on success or None on failure.
    """
    options = Options()
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--window-size=1920,1080')
    options.add_argument('--disable-gpu')
    if headless:
        options.add_argument('--headless=new')

    # try to prefer local chromedriver path (handled in existing code when creating Service)
    try:
        chromedriver_path = os.environ.get('CHROMEDRIVER_PATH')
        if not chromedriver_path:
            local_path = os.path.join(os.getcwd(), 'chromedriver.exe')
            if os.path.exists(local_path):
                chromedriver_path = local_path

        if chromedriver_path:
            service = Service(chromedriver_path)
        else:
            service = Service(ChromeDriverManager().install())

        driver = webdriver.Chrome(service=service, options=options)
    except Exception as e:
        print(f"  ✗ Failed to start Chrome for authentication: {e}")
        return None

    try:
        print(f"  Loading auth page to complete verification: {auth_url}")
        driver.get(auth_url)

        # Wait and click robot verification if present
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.XPATH, "//input[@value='I am not a robot']"))
            )
            robot_btn = driver.find_element(By.XPATH, "//input[@value='I am not a robot']")
            print(f"  Found 'I am not a robot' button! Clicking...")
            robot_btn.click()
            time.sleep(1)
        except Exception:
            # not fatal; continue
            pass

        # Age verification
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, 'age-button-yes'))
            )
            yes_button = driver.find_element(By.ID, 'age-button-yes')
            yes_button.click()
            time.sleep(1)
        except Exception:
            pass

        # Save a final debug page
        try:
            with open('AUTH_FINAL_PAGE.html', 'w', encoding='utf-8') as f:
                f.write(driver.page_source)
        except Exception:
            pass

        return driver
    except Exception as e:
        try:
            driver.quit()
        except:
            pass
        print(f"  ✗ Authentication flow failed: {e}")
        return None


def probe_and_download_with_driver(driver, url, filename_no_ext, download_dir=None):
    """Probe candidate extensions for a single URL using an existing authenticated driver."""
    if download_dir is None:
        download_dir = os.path.abspath("./downloaded_files")
    os.makedirs(download_dir, exist_ok=True)

    final_url = url
    print(f"  Probing base URL: {final_url}")

    candidate_exts = [
        '.pdf', '.mp4', '.mov', '.m4v', '.m4a', '.avi', '.mkv', '.wmv', '.mpg', '.mpeg',
        '.mp3', '.wav', '.flac', '.aac', '.ogg',
        '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif',
        '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.rtf', '.txt', '.csv', '.xml',
        '.zip', '.rar', '.7z', '.tar', '.gz',
        '.html', '.htm', '.json'
    ]

    # If URL already has an extension, start probing that first
    if '.' in final_url.split('/')[-1]:
        existing_ext = '.' + final_url.split('/')[-1].split('.')[-1]
        if existing_ext in candidate_exts:
            candidate_exts.insert(0, candidate_exts.pop(candidate_exts.index(existing_ext)))

    for ext in candidate_exts:
        probe_url = final_url.rsplit('.', 1)[0] + ext
        print(f"    Trying {probe_url}")
        try:
            ok, payload = fetch_via_browser(driver, probe_url)
        except Exception as e:
            # Log the error but re-raise so the caller knows to restart
            print(f"      fetch error (may need browser restart): {type(e).__name__}: {str(e)[:100]}")
            raise
        if not ok:
            print(f"      probe failed: {payload}")
            continue

        content = payload
        if is_error_page(content):
            print(f"      placeholder/error detected for {ext}")
            with open(os.path.join(download_dir, f"{filename_no_ext}{ext}_ERROR.bin"), 'wb') as f:
                f.write(content)
            continue

        if content.startswith(b'%PDF') and len(content) < 20000:
            print(f"      small PDF ({len(content)} bytes) for {ext}, skipping")
            with open(os.path.join(download_dir, f"{filename_no_ext}{ext}_SMALL.pdf"), 'wb') as f:
                f.write(content)
            continue

        file_ext = detect_real_file_type(content) or ext
        outname = f"{filename_no_ext}{file_ext}"
        outpath = os.path.join(download_dir, outname)
        with open(outpath, 'wb') as f:
            f.write(content)
        # copy to cwd
        try:
            with open(outpath, 'rb') as r, open(outname, 'wb') as w:
                w.write(r.read())
        except Exception:
            pass
        print(f"    ✓ Saved {outpath} ({len(content)} bytes)")
        return True

    print(f"    ✗ No valid file found for {filename_no_ext}")
    return False

def download_with_browser(url, filename_no_ext):
    """Download file using Selenium to handle verifications and probe extensions.

    This function will open a browser, perform the verifications, then try
    multiple candidate extensions for the target file by fetching each
    URL using the authenticated browser session (so verification isn't
    repeated). It returns True on success and saves the file locally.
    """
    driver = None
    download_dir = os.path.abspath("./downloaded_files")

    # Create download directory if it doesn't exist
    os.makedirs(download_dir, exist_ok=True)
    
    try:
        print(f"  Starting Chrome (with verification handling)...")
        
        # Set up Chrome options with download handling
        options = Options()
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--disable-gpu')
        
        # Set download preferences to auto-download
        prefs = {
            "download.default_directory": os.path.abspath("./downloaded_files"),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": False,
            "profile.default_content_settings.popups": 0,
        }
        options.add_experimental_option("prefs", prefs)
        
        # Initialize webdriver with proper error handling
        try:
            # Prefer an explicit chromedriver path if provided via env var or local file.
            chromedriver_path = os.environ.get('CHROMEDRIVER_PATH')
            if not chromedriver_path:
                local_path = os.path.join(os.getcwd(), 'chromedriver.exe')
                if os.path.exists(local_path):
                    chromedriver_path = local_path

            if chromedriver_path:
                service = Service(chromedriver_path)
            else:
                # Fallback to webdriver_manager if no local driver provided
                service = Service(ChromeDriverManager().install())

            driver = webdriver.Chrome(service=service, options=options)
        except Exception as e:
            print(f"  ✗ Failed to start Chrome: {e}")
            return False
        
        # Navigate to URL
        print(f"  Loading page...")
        driver.get(url)
        
        # Wait for the "I am not a robot" button to appear
        print(f"  Waiting for verification page to load...")
        try:
            # Wait for input button with "I am not a robot" text
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.XPATH, "//input[@value='I am not a robot']"))
            )
            robot_btn = driver.find_element(By.XPATH, "//input[@value='I am not a robot']")
            print(f"  Found 'I am not a robot' button! Clicking...")
            robot_btn.click()
            print(f"  Clicked! Waiting for age verification page...")
            time.sleep(1)
        except Exception as e:
            print(f"  ⚠ 'I am not a robot' button not found: {e}")
            time.sleep(2)
        
        # Get current page URL
        current_url = driver.current_url
        print(f"  Current URL: {current_url}")
        
        # Save page for debugging
        with open(f"{filename_no_ext}_INITIAL_PAGE.html", 'w', encoding='utf-8') as f:
            f.write(driver.page_source)
        
        # Step 2: Look for and click age verification button
        print(f"  Looking for age verification button...")
        try:
            # Wait for age button to be present
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, 'age-button-yes'))
            )
            print(f"  Age button found! Clicking...")
            yes_button = driver.find_element(By.ID, 'age-button-yes')
            yes_button.click()
            print(f"  Clicked age verification button, waiting for file...")
            time.sleep(1)
        except Exception as e:
            print(f"  ⚠ Age verification button not found: {e}")
        
        print(f"  Waiting for real file content...")
        time.sleep(2)  # Longer wait for file to be available

        final_url = driver.current_url
        print(f"  Current URL: {final_url}")

        # Save final page for debugging
        with open(f"{filename_no_ext}_FINAL_PAGE.html", 'w', encoding='utf-8') as f:
            f.write(driver.page_source)

        # Build candidate extensions list (order matters). Broadened with common video/audio/image/doc/archive types.
        candidate_exts = [
            '.mp4', '.mov', '.m4v', '.m4a', '.avi', '.mkv', '.wmv', '.mpg', '.mpeg',
            '.mp3', '.wav', '.flac', '.aac', '.ogg',
            '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif',
            '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.rtf', '.txt', '.csv', '.xml',
            '.zip', '.rar', '.7z', '.tar', '.gz',
            '.html', '.htm', '.json'
        ]

        def fetch_via_browser(session_driver, fetch_url, timeout=60):
            """Fetch binary content via browser session using fetch() and return bytes.

            Returns (status, content_bytes or error-message).
            """
            script = '''
var url = arguments[0];
var callback = arguments[arguments.length-1];
fetch(url, {credentials: 'include'}).then(function(resp) {
  if (!resp.ok) { callback({status: resp.status}); return; }
  return resp.arrayBuffer().then(function(buf) {
    var bytes = new Uint8Array(buf);
    var binary = '';
    var chunkSize = 0x8000;
    for (var i = 0; i < bytes.length; i += chunkSize) {
      var sub = bytes.subarray(i, i + chunkSize);
      binary += String.fromCharCode.apply(null, sub);
    }
    try {
      var b64 = btoa(binary);
      callback({status:200, base64: b64});
    } catch(e) {
      callback({status: 'err', msg: String(e)});
    }
  });
}).catch(function(e) { callback({status:'err', msg: String(e)}); });
'''
            try:
                result = session_driver.execute_async_script(script, fetch_url)
                if not isinstance(result, dict):
                    return (False, 'unexpected fetch result')
                if result.get('status') == 200 and 'base64' in result:
                    try:
                        data = base64.b64decode(result['base64'])
                        return (True, data)
                    except Exception as e:
                        return (False, f'base64 decode error: {e}')
                else:
                    return (False, f"fetch-status-{result.get('status')} {result.get('msg','')}")
            except Exception as e:
                return (False, str(e))

        # Probe extensions inside the authenticated browser session
        found = False
        saved_filename = None
        for ext in candidate_exts:
            probe_url = final_url.rsplit('.', 1)[0] + ext
            print(f"  Probing {probe_url} ...")
            ok, payload = fetch_via_browser(driver, probe_url)
            if not ok:
                print(f"    probe failed: {payload}")
                continue

            # payload is bytes
            content = payload

            # Quick checks for placeholder/error content
            if is_error_page(content):
                print(f"    ✗ Placeholder or error detected for {ext}")
                # save for debugging
                with open(os.path.join(download_dir, f"{filename_no_ext}{ext}_ERROR.bin"), 'wb') as f:
                    f.write(content)
                continue

            # Additional small-PDF heuristic
            if content.startswith(b'%PDF') and len(content) < 20000:
                print(f"    ⚠ Small PDF ({len(content)} bytes) for {ext}, treating as placeholder")
                with open(os.path.join(download_dir, f"{filename_no_ext}{ext}_SMALL.pdf"), 'wb') as f:
                    f.write(content)
                continue

            # Looks like a real file
            file_ext = detect_real_file_type(content)
            if not file_ext:
                file_ext = ext
            saved_filename = f"{filename_no_ext}{file_ext}"
            outpath = os.path.join(download_dir, saved_filename)
            with open(outpath, 'wb') as f:
                f.write(content)
            print(f"  ✓ Saved {outpath} ({len(content)} bytes)")
            found = True
            break

        # Close the browser
        try:
            driver.quit()
        except:
            pass
        driver = None

        if not found:
            print(f"  ✗ No valid file found after probing extensions")
            return False

        # copy saved file to working dir as well
        try:
            if saved_filename:
                src = os.path.join(download_dir, saved_filename)
                dst = saved_filename
                with open(src, 'rb') as r, open(dst, 'wb') as w:
                    w.write(r.read())
                print(f"✓ Downloaded: {dst}")
        except Exception:
            pass
        return True
        
        # Check if it's an error page
        if is_error_page(content):
            print(f"  ✗ Received error/placeholder page, not actual file")
            # Save for debugging
            with open(f"{filename_no_ext}_ERROR.html", 'wb') as f:
                f.write(content)
            print(f"    (Saved error page to {filename_no_ext}_ERROR.html for debugging)")
            return False
        
        # Additional check: reject very small PDFs (< 20KB is likely a placeholder with just text)
        if content.startswith(b'%PDF') and len(content) < 20000:
            print(f"  ⚠ Warning: Downloaded PDF is very small ({len(content)} bytes), might be placeholder")
            print(f"    Checking content...")
            try:
                text = content.decode('utf-8', errors='ignore').lower()
                # Check for placeholder indicators
                if 'efa01' in text or 'placeholder' in text or 'produced' in text:
                    print(f"  ✗ Confirmed: This is a placeholder PDF, not the actual file")
                    # Save for debugging
                    with open(f"{filename_no_ext}_ERROR.html", 'wb') as f:
                        f.write(content)
                    return False
            except:
                pass
        
        print(f"  Downloaded {len(content)} bytes")
        
        # Detect file type
        file_ext = detect_real_file_type(content)
        
        if not file_ext:
            print(f"  ? Could not detect file type, using .bin")
            file_ext = '.bin'
        else:
            print(f"  ✓ Detected: {file_ext}")
        
        # Save file
        final_filename = f"{filename_no_ext}{file_ext}"
        with open(final_filename, 'wb') as f:
            f.write(content)
        
        print(f"✓ Downloaded: {final_filename}")
        return True
    
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False
    
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass

def download_file_list(urls):
    """Download multiple files from list of URLs."""
    success_count = 0
    failed_count = 0

    if not urls:
        print("No URLs provided")
        return

    # Authenticate once using the first URL to pass verification
    first_url = urls[0]
    print(f"\nStarting authentication using first URL: {first_url}")
    driver = start_authenticated_browser(first_url)
    if not driver:
        print("Failed to authenticate; aborting batch")
        return

    try:
        for idx, url in enumerate(urls):
            parsed_url = urlparse(url)
            filename = unquote(os.path.basename(parsed_url.path))
            if '.' in filename:
                filename_no_ext = os.path.splitext(filename)[0]
            else:
                filename_no_ext = filename

            print(f"\n{'='*70}")
            print(f"Processing: {filename_no_ext}")
            print(f"URL: {url}")

            # Wrap probe_and_download in retry loop with browser restart
            max_retries = 2
            for attempt in range(max_retries):
                try:
                    ok = probe_and_download_with_driver(driver, url, filename_no_ext)
                    if ok:
                        success_count += 1
                    else:
                        failed_count += 1
                    break  # Success or clean failure; move to next URL
                except Exception as e:
                    print(f"  [ERROR] Unhandled error on attempt {attempt + 1}: {e}")
                    if attempt < max_retries - 1:
                        # Kill the current driver and restart
                        try:
                            driver.quit()
                        except:
                            pass
                        print(f"  [RECOVERY] Restarting browser and retrying...")
                        time.sleep(2)
                        driver = start_authenticated_browser(first_url)
                        if not driver:
                            print(f"  [ERROR] Failed to restart browser; aborting batch")
                            break
                    else:
                        # Max retries exceeded
                        failed_count += 1
                        print(f"  [FAILURE] Max retries exceeded for {filename_no_ext}")
                        # Try to restart for next URL
                        try:
                            driver.quit()
                        except:
                            pass
                        print(f"  [RECOVERY] Restarting browser for next URL...")
                        time.sleep(2)
                        driver = start_authenticated_browser(first_url)
                        if not driver:
                            print(f"  [ERROR] Failed to restart browser; aborting batch")
                            break

            # short delay to be polite
            time.sleep(0.5)

    finally:
        try:
            driver.quit()
        except:
            pass

    print(f"\n{'='*70}")
    print(f"Summary: {success_count} succeeded, {failed_count} failed")

# Default URLs (kept for backward-compatibility). You can override by creating
# a `urls.txt` file in the workspace (one URL per line). Lines starting with
# '#' are ignored.
urls = [
    "https://www.justice.gov/epstein/files/DataSet%209/EFTA01204371.pdf",
]

def load_urls_from_file(path='urls.txt'):
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f.readlines()]
        urls_from_file = [l for l in lines if l and not l.startswith('#')]
        if urls_from_file:
            return urls_from_file
    return urls


if __name__ == '__main__':
    effective_urls = load_urls_from_file()
    print("="*70)
    print("File Downloader with Auto-Detection")
    print("="*70)
    download_file_list(effective_urls)
    print("\n✓ Download complete!")
