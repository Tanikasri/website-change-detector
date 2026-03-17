# scheduler/scheduler.py
# runs automatically every 5 minutes and checks all monitored URLs

import requests
import time
import os
from dotenv import load_dotenv

load_dotenv()

# backend API URL
API_URL         = os.getenv("API_URL", "http://backend:5000")
CHECK_INTERVAL  = int(os.getenv("CHECK_INTERVAL", 300))  # 300 seconds = 5 minutes


def get_all_monitored_urls():
    # get all URLs that are being monitored
    try:
        response = requests.get(f"{API_URL}/api/get-settings", timeout=10)
        settings = response.json()
        return list(settings.keys())
    except Exception as e:
        print(f"Error getting URLs: {e}")
        return []


def check_all_urls():
    # check every monitored URL for changes
    urls = get_all_monitored_urls()

    if not urls:
        print("No URLs to monitor yet.")
        return

    print(f"Checking {len(urls)} URLs...")

    for url in urls:
        try:
            response = requests.post(
                f"{API_URL}/api/check-now",
                json={"url": url},
                timeout=30
            )
            result = response.json()

            if result.get("changed"):
                print(f"CHANGE DETECTED: {url}")
            else:
                print(f"No change: {url}")

        except Exception as e:
            print(f"Error checking {url}: {e}")


def run():
    print("Scheduler started!")
    print(f"Checking every {CHECK_INTERVAL} seconds...")

    while True:
        print(f"\n--- Running checks ---")
        check_all_urls()
        print(f"Next check in {CHECK_INTERVAL} seconds...")
        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    # wait for backend to start first
    print("Waiting for backend to start...")
    time.sleep(10)
    run()