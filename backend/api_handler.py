# backend/api_handler.py
# Flask API — connects the frontend dashboard to the backend logic

from flask import Flask, request, jsonify
from flask_cors import CORS
from detector import check_website, get_all_changes
from notifier import notify
import json
import os

app = Flask(__name__)
CORS(app)  # allows frontend to call this API

# store user preferences in memory
# in production this would be in a database
user_settings = {}


@app.route("/api/health", methods=["GET"])
def health():
    # simple health check
    return jsonify({"status": "running"})


@app.route("/api/add-url", methods=["POST"])
def add_url():
    # add a new URL to monitor
    data            = request.get_json()
    url             = data.get("url", "").strip()
    email_enabled   = data.get("email_enabled", False)
    sms_enabled     = data.get("sms_enabled", False)
    phone_number    = data.get("phone_number", "")

    if not url:
        return jsonify({"error": "URL is required"}), 400

    # add http if missing
    if not url.startswith("http"):
        url = "https://" + url

    # save user settings for this URL
    user_settings[url] = {
        "email_enabled": email_enabled,
        "sms_enabled":   sms_enabled,
        "phone_number":  phone_number
    }

    # do first check immediately
    result = check_website(url)

    return jsonify({
        "success":  True,
        "url":      url,
        "message":  "URL added and first check done",
        "result":   result
    })


@app.route("/api/check-now", methods=["POST"])
def check_now():
    # manually trigger a check for a URL
    data    = request.get_json()
    url     = data.get("url", "").strip()

    if not url:
        return jsonify({"error": "URL is required"}), 400

    result = check_website(url)

    # if change detected and notifications enabled — send them
    if result.get("changed"):
        settings = user_settings.get(url, {})
        notify(
            url             = url,
            change_summary  = result.get("change_summary", ""),
            timestamp       = result.get("timestamp", ""),
            email_enabled   = settings.get("email_enabled", False),
            sms_enabled     = settings.get("sms_enabled", False),
            phone_number    = settings.get("phone_number", "")
        )

    return jsonify(result)


@app.route("/api/get-changes", methods=["GET"])
def get_changes():
    # get all change history
    url     = request.args.get("url", None)
    changes = get_all_changes(url)
    return jsonify(changes)


@app.route("/api/update-settings", methods=["POST"])
def update_settings():
    # update email/sms preferences for a URL
    data            = request.get_json()
    url             = data.get("url", "").strip()
    email_enabled   = data.get("email_enabled", False)
    sms_enabled     = data.get("sms_enabled", False)
    phone_number    = data.get("phone_number", "")

    if not url:
        return jsonify({"error": "URL is required"}), 400

    user_settings[url] = {
        "email_enabled": email_enabled,
        "sms_enabled":   sms_enabled,
        "phone_number":  phone_number
    }

    return jsonify({"success": True, "message": "Settings updated"})


@app.route("/api/get-settings", methods=["GET"])
def get_settings():
    # get all monitored URLs and their settings
    return jsonify(user_settings)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)