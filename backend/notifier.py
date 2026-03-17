# backend/notifier.py
# sends email and SMS notifications via AWS SNS

import boto3
import os
from dotenv import load_dotenv

load_dotenv()

sns_client  = boto3.client("sns", region_name=os.getenv("AWS_REGION"))
TOPIC_ARN   = os.getenv("SNS_TOPIC_ARN")


def send_email_notification(url, change_summary, timestamp):
    # send email notification via AWS SNS
    try:
        subject = f"Website Change Detected - {url}"

        message = f"""
Hello!

A change was detected on the website you are monitoring.

Website  : {url}
Time     : {timestamp}
Changes  : {change_summary}

Login to your dashboard to see full details.

-- Website Change Detector
        """

        sns_client.publish(
            TopicArn=TOPIC_ARN,
            Subject=subject,
            Message=message
        )

        print(f"Email notification sent for {url}")
        return True

    except Exception as e:
        print(f"Error sending email: {e}")
        return False


def send_sms_notification(url, change_summary, phone_number):
    # send SMS notification directly via AWS SNS
    try:
        message = f"ALERT: Change detected on {url}. Changes: {change_summary[:100]}"

        sns_client.publish(
            PhoneNumber=phone_number,
            Message=message
        )

        print(f"SMS sent to {phone_number}")
        return True

    except Exception as e:
        print(f"Error sending SMS: {e}")
        return False


def notify(url, change_summary, timestamp, email_enabled, sms_enabled, phone_number=None):
    # send notifications based on user preferences
    results = {}

    if email_enabled:
        results["email"] = send_email_notification(url, change_summary, timestamp)

    if sms_enabled and phone_number:
        results["sms"] = send_sms_notification(url, change_summary, phone_number)

    return results