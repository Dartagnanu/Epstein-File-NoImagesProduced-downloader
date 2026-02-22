# Epstein Library File Downloader

A Python-based tool for scraping and downloading files from the justice.gov Epstein library. This project automates the process of finding documents marked as "no images produced" and downloading them with automatic verification handling.

## ⚠️ DISCLAIMER

**IMPORTANT LEGAL AND ETHICAL NOTICE:**

This tool is provided **AS-IS for archival and educational purposes only** as a proof of concept. The author assumes **NO responsibility** for how this tool is used or any consequences resulting from its use.

**By using this tool, you agree that:**
- You are solely responsible for ensuring your use complies with all applicable laws, regulations, and terms of service
- You will not use this tool for any illegal, unauthorized, or unethical purposes
- The author shall not be liable for any damages, legal consequences, or harm resulting from the use or misuse of this tool
- You will not use this tool to violate the Computer Fraud and Abuse Act (CFAA) or similar laws in your jurisdiction
- You have obtained proper authorization and permission to download files you access
- You understand that unauthorized access to computer systems or violation of terms of service is illegal

**The author makes no warranties, express or implied, regarding the functionality, legality, or suitability of this tool for any particular purpose.**

## Overview

This toolset consists of two main scripts:

- **`scrapeUrls.py`** - Searches the justice.gov Epstein library and collects URLs of documents marked "no images produced"
- **`downloadfiles.py`** - Downloads files from collected URLs, handling age verification and detecting file types automatically

## Features

✓ Automated web scraping with Selenium  
✓ Age verification handling  
✓ Multi-page pagination support  
✓ Automatic file type detection (PDF, DOCX, MP4, images, etc.)  
✓ Error/placeholder detection  
✓ Batch download with browser session reuse  
✓ Retry logic with automatic browser restart  

## Requirements

- Python 3.7 or higher
- Google Chrome browser installed
- ChromeDriver (automatically downloaded via webdriver-manager)

## Installation

1. Clone or download this project to your local machine.

2. Install Python dependencies:
   ```bash
   pip install selenium webdriver-manager requests
   ```

3. Ensure Google Chrome is installed on your system.

## Usage

### Step 1: Scrape URLs (Optional)

If you need to collect URLs of documents marked "no images produced":

```bash
python scrapeUrls.py
```

**What it does:**
- Opens the justice.gov Epstein library
- Searches for "no images produced" documents
- Collects URLs from all result pages (up to 50 pages by default)
- Saves URLs to `urls.txt` (one per line)

**Command-line options:**
```python
scrape_no_images(
    query='no images produced',      # Search query
    max_pages=50,                     # Maximum pages to scrape
    out_file='urls.txt',              # Output file for URLs
    headless=False                    # Set to True to hide browser window
)
```

Edit `scrapeUrls.py` to modify these parameters before running.

### Step 2: Download Files

Download files from collected URLs:

```bash
python downloadfiles.py
```

**What it does:**
- Reads URLs from `urls.txt` (one per line)
- Authenticates with the justice.gov site
- Handles age verification automatically
- Probes multiple file extensions to find the actual file
- Downloads and saves files to `./downloaded_files/` directory
- Detects actual file type from file contents
- Displays a summary of successful/failed downloads

**Configuration:**

Edit the `urls.txt` file to add or remove URLs before running. Lines starting with `#` are treated as comments and ignored.

Example `urls.txt`:
```
https://www.justice.gov/epstein/files/DataSet%209/EFTA01204371.pdf
# This is a comment
https://www.justice.gov/epstein/files/DataSet%209/EFTA01204372.pdf
```

## File Structure

```
.
├── downloadfiles.py           # Main download script
├── scrapeUrls.py              # URL scraping script
├── urls.txt                   # List of URLs to download (one per line)
├── README.md                  # This file
├── downloaded_files/          # Directory where downloaded files are saved
│   ├── file1.pdf
│   ├── file2.docx
│   └── ...
└── __pycache__/               # Python cache (auto-generated)
```

## How It Works

### URL Scraping (`scrapeUrls.py`)

1. Launches an authenticated Chrome browser
2. Navigates to justice.gov Epstein library
3. Searches for the specified query
4. Extracts all document links from result pages
5. Navigates through pagination
6. Saves unique URLs to `urls.txt`

### File Downloading (`downloadfiles.py`)

1. **Authentication Phase:**
   - Opens the first URL in a browser
   - Completes age verification
   - Maintains authenticated session

2. **Probing Phase:**
   - For each URL, tries multiple file extensions (.pdf, .mp4, .docx, etc.)
   - Uses the authenticated session to fetch content
   - Detects file type from file contents (magic bytes)
   - Validates that it's a real file (not a placeholder)

3. **Download Phase:**
   - Saves valid files to `./downloaded_files/` directory
   - Also copies to current working directory
   - Detects actual file type regardless of URL extension

4. **Error Handling:**
   - Detects placeholder/error pages automatically
   - Skips small PDFs likely to be placeholders
   - Automatically restarts browser if needed
   - Retries failed downloads up to 2 times

## File Type Detection

The tool automatically detects file types by examining file contents (magic bytes):

- **Documents:** PDF, DOCX, XLSX, PPTX, RTF, TXT, CSV, XML
- **Media:** MP4, MOV, AVI, MKV, MP3, WAV, FLAC, AAC, OGG
- **Images:** JPG, PNG, TIFF, BMP, GIF
- **Archives:** ZIP, RAR, 7Z, TAR, GZ
- **Web:** HTML, JSON

If the actual file type differs from the URL extension, the downloaded file will use the correct extension based on its contents.

## Troubleshooting

### "Search input not found" error
- The website structure may have changed
- The script will fall back to using a search URL directly
- Check `AUTH_FINAL_PAGE.html` for debugging

### Browser verification loops
- Make sure your network is stable
- Check if you need to manually complete verification first
- Increase timeout values if you have a slow connection

### "No valid file found" messages
- The file may actually be a placeholder (marked "no images produced")
- Try removing that URL from `urls.txt` and continuing with others

### ChromeDriver issues
- Set `CHROMEDRIVER_PATH` environment variable to point to your chromedriver
- Or place `chromedriver.exe` in the project's root directory
- Otherwise, the tool will automatically download the correct version

### Files not downloading
- Check if you have write permissions in the current directory
- Ensure `./downloaded_files/` directory can be created
- Check available disk space

## Environment Variables

Optional environment variable:
- `CHROMEDRIVER_PATH` - Path to your ChromeDriver executable (if not using auto-download)

Example (Windows):
```bash
set CHROMEDRIVER_PATH=C:\path\to\chromedriver.exe
python downloadfiles.py
```

## Performance Tips

- **Batch downloads:** Downloaded files are saved while the browser session is reused, which is more efficient than opening a new browser for each file
- **Headless mode:** Set `headless=True` in `scrape_no_images()` to run scraping without displaying the browser window (faster)
- **Rate limiting:** There's a 0.5-2 second delay between operations to be respectful to the server

## Notes

- This tool is designed specifically for the justice.gov Epstein library
- It requires user interaction or automated verification handling for age checks
- Downloaded files are validated to ensure they're not error/placeholder pages
- All downloaded files are saved in the `./downloaded_files/` directory for organization

## License

This project is provided as-is for educational and research purposes.

**THIS SOFTWARE IS PROVIDED WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, AND NONINFRINGEMENT.**

**The author assumes no legal responsibility for:**
- Unauthorized access to systems or data
- Violation of the Computer Fraud and Abuse Act or similar laws
- Breach of website terms of service
- Misuse of downloaded materials
- Any illegal or unethical use of this tool
- Damages or consequences resulting from use of this tool

**Users are entirely responsible for ensuring their use of this tool is lawful and complies with all applicable terms of service, laws, and regulations.**

This is a proof of concept tool for archival purposes only.

## Support

If you encounter issues:
1. Check the debug output in the console
2. Review debug HTML files (`AUTH_FINAL_PAGE.html`, `*_FINAL_PAGE.html`) for clues
3. Ensure all dependencies are installed: `pip install -r requirements.txt`
4. Check your internet connection and network access to justice.gov
