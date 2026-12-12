import argparse
import gzip
import io
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

BASE = "https://nsearchives.nseindia.com/content/cm"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept": "*/*",
    "Referer": "https://www.nseindia.com/",
}

def download(output_dir, lookback_days=12):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    session = requests.Session()
    session.headers.update(HEADERS)
    for offset in range(lookback_days):
        day = today - timedelta(days=offset)
        filename = f"NSE_CM_security_{day:%d%m%Y}.csv.gz"
        try:
            response = session.get(f"{BASE}/{filename}", timeout=30)
            if response.status_code != 200 or not response.content.startswith(b"\x1f\x8b"):
                print(f"Security master unavailable: {filename} (HTTP {response.status_code})")
                continue
            raw = gzip.decompress(response.content)
            target = out / "nse_security_master.csv"
            target.write_bytes(raw)
            print(f"Downloaded official NSE CM security master: {filename}")
            print(f"Bytes: {len(raw)}")
            return
        except (requests.RequestException, OSError) as exc:
            print(f"Security master warning for {filename}: {exc}")
    print("WARNING: Official CM security master unavailable; universe will use securities present in Bhavcopy.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--lookback-days", type=int, default=12)
    args = parser.parse_args()
    download(args.output_dir, args.lookback_days)
