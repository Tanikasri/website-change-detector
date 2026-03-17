# backend/detector.py
# fetches the website and detects if anything changed

import hashlib
import requests
import boto3
import os
from bs4 import BeautifulSoup
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# read environment variables
AWS_REGION     = os.environ.get("AWS_REGION", "ap-south-1")
S3_BUCKET      = os.environ.get("S3_BUCKET")
DYNAMODB_TABLE = os.environ.get("DYNAMODB_TABLE")

# aws clients
s3_client = boto3.client("s3", region_name=AWS_REGION)
dynamodb  = boto3.resource("dynamodb", region_name=AWS_REGION)
table     = dynamodb.Table(DYNAMODB_TABLE)


def fetch_page(url):
    # fetch the webpage content
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None


def get_clean_text(html):
    # extract only visible text from html
    soup = BeautifulSoup(html, "lxml")
    # remove script and style tags
    for tag in soup(["script", "style"]):
        tag.decompose()
    return soup.get_text(separator=" ", strip=True)


def get_hash(content):
    # create a hash of the content to compare easily
    return hashlib.md5(content.encode("utf-8")).hexdigest()


def get_previous_snapshot(url):
    # get the last saved snapshot from S3
    try:
        safe_key = url.replace("https://", "").replace("http://", "").replace("/", "_")
        key = f"snapshots/{safe_key}.txt"
        response = s3_client.get_object(Bucket=S3_BUCKET, Key=key)
        return response["Body"].read().decode("utf-8")
    except s3_client.exceptions.NoSuchKey:
        # no previous snapshot means first time monitoring
        return None
    except Exception as e:
        print(f"Error getting snapshot: {e}")
        return None


def save_snapshot(url, content):
    # save current page content to S3
    try:
        safe_key = url.replace("https://", "").replace("http://", "").replace("/", "_")
        key = f"snapshots/{safe_key}.txt"
        s3_client.put_object(Bucket=S3_BUCKET, Key=key, Body=content.encode("utf-8"))
    except Exception as e:
        print(f"Error saving snapshot: {e}")


def save_change_to_dynamodb(url, old_hash, new_hash, change_summary):
    # save the change record to DynamoDB
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        table.put_item(Item={
            "url":            url,
            "timestamp":      timestamp,
            "old_hash":       old_hash,
            "new_hash":       new_hash,
            "change_summary": change_summary,
            "status":         "CHANGED"
        })
    except Exception as e:
        print(f"Error saving to DynamoDB: {e}")


def check_website(url):
    # main function — check if website changed
    print(f"Checking: {url}")

    # fetch current page
    html = fetch_page(url)
    if not html:
        return {"changed": False, "error": "Could not fetch page"}

    current_text    = get_clean_text(html)
    current_hash    = get_hash(current_text)
    previous_text   = get_previous_snapshot(url)

    # first time checking this URL
    if previous_text is None:
        save_snapshot(url, current_text)
        return {
            "changed":  False,
            "message":  "First check — snapshot saved",
            "url":      url
        }

    previous_hash = get_hash(previous_text)

    # compare hashes
    if current_hash == previous_hash:
        print(f"No change detected for {url}")
        return {
            "changed":  False,
            "url":      url,
            "message":  "No changes detected"
        }

    # change detected!
    print(f"CHANGE DETECTED for {url}")

    # find what changed
    change_summary = find_changes(previous_text, current_text)

    # save new snapshot
    save_snapshot(url, current_text)

    # save change record to DynamoDB
    save_change_to_dynamodb(url, previous_hash, current_hash, change_summary)

    return {
        "changed":          True,
        "url":              url,
        "change_summary":   change_summary,
        "timestamp":        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


def find_changes(old_text, new_text):
    # find a brief summary of what changed
    old_words = set(old_text.split())
    new_words = set(new_text.split())

    added   = new_words - old_words
    removed = old_words - new_words

    summary = ""
    if added:
        summary += f"Added content: {' '.join(list(added)[:10])} ... "
    if removed:
        summary += f"Removed content: {' '.join(list(removed)[:10])}"

    if not summary:
        summary = "Content structure changed"

    return summary[:500]  # limit to 500 chars


def get_all_changes(url=None):
    # get change history from DynamoDB
    try:
        if url:
            response = table.query(
                KeyConditionExpression=boto3.dynamodb.conditions.Key("url").eq(url)
            )
        else:
            response = table.scan()
        return response.get("Items", [])
    except Exception as e:
        print(f"Error getting changes: {e}")
        return []