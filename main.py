import base64
import time

from apscheduler.schedulers.background import BackgroundScheduler
from gmail_fetcher import get_gmail_service, check_emails_job


if __name__ == "__main__":
    print("Starting Email Agent...")

    # Authenticate once at the start
    get_gmail_service()
    print("Initial authentication successful.")

    scheduler = BackgroundScheduler()
    # Schedule job to run every 1 minute for testing. Change to 5 or 10 for production.
    # scheduler.add_job(check_emails_job, "interval", minutes=1)
    # scheduler.start()
    check_emails_job()

    try:
        # Keep the script running
        while True:
            time.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
