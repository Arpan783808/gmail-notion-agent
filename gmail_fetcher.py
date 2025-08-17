import os.path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import base64
from email import message_from_bytes
from email.policy import default
import re
import os
import json

# source venv/bin/activate

STATE_FILE = "last_processed_id.txt"
"""
Gmail Fetcher with Smart Body Extraction and Attachment Support

This module fetches emails from Gmail and extracts:
- Clean, processed body content (prioritizes plain text, falls back to cleaned HTML)
- All attachments (saved locally with email ID as filename)
- Email metadata (sender, subject, date, ID)
- Tracks latest processed email ID to avoid reprocessing

Smart Body Extraction Strategy:
1. PRIORITY: Plain text (text/plain) - cleaner, better for LLM processing
2. FALLBACK: HTML (text/html) - intelligently cleaned and stripped of tags
3. CLEANING: Removes email client artifacts, redundant headers/footers
4. OPTIMIZATION: Preserves important content like tables and links

Email Data Structure:
{
    "id": "email_id",
    "sender": "sender@example.com", 
    "subject": "Email Subject",
    "date": "Date string",
    "body": "Clean, processed body content (ready for LLM)",
    "body_source": "plain_text" or "html_cleaned",
    "attachments": [
        {
            "original_filename": "document.pdf",
            "saved_filename": "email_id.pdf",
            "content_type": "application/pdf",
            "size": 12345
        }
    ]
}

Benefits for LLM Processing:
- No redundant email client artifacts
- Clean, structured text content
- Preserved important formatting (tables, links)
- Consistent data quality regardless of source format
- Incremental processing (only new emails)
"""

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.modify",
]


def get_gmail_service():
    """Shows basic usage of the Gmail API.
    Lists the user's Gmail labels.
    """
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())

    service = build("gmail", "v1", credentials=creds)
    return service


# --- MODULE 2: FETCHER ---
def get_email_body(msg, email_id):
    """
    Finds the email body using smart extraction:
    1. Prioritizes plain text (cleaner for LLM)
    2. Falls back to intelligently cleaned HTML when plain text is missing
    3. Removes redundant email client headers/footers
    4. Downloads any attachments to a local folder
    """
    body_plain = None
    body_html = None
    attachments = []

    # Create attachments folder if it doesn't exist
    attachments_dir = "attachments"
    if not os.path.exists(attachments_dir):
        os.makedirs(attachments_dir)

    # Use msg.walk() to iterate through all parts of the email
    for part in msg.walk():
        content_type = part.get_content_type()
        charset = part.get_content_charset()

        # Check if this part is an attachment
        if (
            part.get_filename()
            and part.get("Content-Disposition")
            and "attachment" in part.get("Content-Disposition")
        ):
            try:
                # Get attachment data
                payload = part.get_payload(decode=True)
                if payload:
                    # Get original filename and extension
                    original_filename = part.get_filename()
                    if original_filename:
                        # Create filename using email ID and original extension
                        file_extension = os.path.splitext(original_filename)[1]
                        attachment_filename = f"{email_id}{file_extension}"
                        attachment_path = os.path.join(
                            attachments_dir, attachment_filename
                        )

                        # Save attachment to local folder
                        with open(attachment_path, "wb") as f:
                            f.write(payload)

                        # Store attachment info
                        attachment_info = {
                            "original_filename": original_filename,
                            "saved_filename": attachment_filename,
                            "content_type": content_type,
                            "size": len(payload),
                        }
                        attachments.append(attachment_info)
                        print(
                            f"Downloaded attachment: {original_filename} -> {attachment_filename}"
                        )
            except Exception as e:
                print(f"Error downloading attachment {part.get_filename()}: {e}")
                continue

        elif content_type == "text/plain" and "attachment" not in part.get(
            "Content-Disposition", ""
        ):
            payload = part.get_payload(decode=True)
            try:
                # Capture plain text body
                body_plain = payload.decode(charset or "utf-8")
            except (UnicodeDecodeError, AttributeError):
                try:
                    body_plain = payload.decode("iso-8859-1")
                except:
                    continue

        elif content_type == "text/html" and "attachment" not in part.get(
            "Content-Disposition", ""
        ):
            payload = part.get_payload(decode=True)
            try:
                # Capture HTML body
                body_html = payload.decode(charset or "utf-8")
            except (UnicodeDecodeError, AttributeError):
                try:
                    body_html = payload.decode("iso-8859-1")
                except:
                    continue

    # Smart body extraction: prioritize plain text, fall back to cleaned HTML
    final_body = None
    body_source = None

    if body_plain:
        # Plain text is preferred - clean it up
        final_body = clean_plain_text(body_plain)
        body_source = "plain_text"
    elif body_html:
        # Fall back to HTML - clean it thoroughly
        final_body = clean_html_content(body_html)
        body_source = "html_cleaned"

    # Return the final cleaned body, source info, and attachments
    return final_body, body_source, attachments


def clean_plain_text(text):
    """
    Cleans plain text by removing common email client artifacts and redundant content.
    """
    if not text:
        return None

    lines = text.split("\n")
    cleaned_lines = []

    for line in lines:
        line = line.strip()

        # Skip common email client headers/footers
        if any(
            skip_pattern in line.lower()
            for skip_pattern in [
                "sent from my iphone",
                "sent from my ipad",
                "sent from my android",
                "get outlook for",
                "sent from gmail",
                "powered by",
                "unsubscribe",
                "view this email in your browser",
                "email marketing by",
                "this email was sent to",
                "to unsubscribe",
                "privacy policy",
                "terms of service",
                "© 20",  # Copyright notices
                "all rights reserved",
                "confidentiality notice",
                "this message and its attachments",
                "please consider the environment",
                "think before you print",
            ]
        ):
            continue

        # Skip empty lines and separator lines
        if (
            not line
            or line.replace("-", "").replace("=", "").replace("_", "").strip() == ""
        ):
            continue

        cleaned_lines.append(line)

    # Join lines and clean up extra whitespace
    cleaned_text = "\n".join(cleaned_lines)
    cleaned_text = re.sub(
        r"\n\s*\n\s*\n+", "\n\n", cleaned_text
    )  # Remove excessive newlines
    cleaned_text = re.sub(r" +", " ", cleaned_text)  # Remove excessive spaces

    return cleaned_text.strip()


def clean_html_content(html):
    """
    Intelligently cleans HTML content by:
    1. Removing HTML tags
    2. Extracting meaningful text content
    3. Removing email client artifacts
    4. Preserving important information like links and tables
    """
    if not html:
        return None

    # Remove HTML tags but preserve some structure
    # First, handle special cases
    html = re.sub(
        r"<br\s*/?>", "\n", html, flags=re.IGNORECASE
    )  # Convert <br> to newlines
    html = re.sub(
        r"</p>", "\n\n", html, flags=re.IGNORECASE
    )  # Convert </p> to double newlines
    html = re.sub(r"<p[^>]*>", "", html, flags=re.IGNORECASE)  # Remove <p> tags

    # Handle tables - extract content in a readable format
    html = re.sub(r"<tr[^>]*>", "\n", html, flags=re.IGNORECASE)
    html = re.sub(r"<td[^>]*>", " | ", html, flags=re.IGNORECASE)
    html = re.sub(r"</td>", "", html, flags=re.IGNORECASE)
    html = re.sub(r"</tr>", "", html, flags=re.IGNORECASE)

    # Handle links - preserve the link text
    html = re.sub(r"<a[^>]*>([^<]*)</a>", r"\1", html, flags=re.IGNORECASE)

    # Remove all remaining HTML tags
    html = re.sub(r"<[^>]+>", "", html)

    # Decode common HTML entities
    html = html.replace("&nbsp;", " ")
    html = html.replace("&amp;", "&")
    html = html.replace("&lt;", "<")
    html = html.replace("&gt;", ">")
    html = html.replace("&quot;", '"')

    # Now clean the extracted text using the same logic as plain text
    return clean_plain_text(html)


def read_last_id():
    """Reads and decodes the last processed email ID from the state file."""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            encoded_id = f.read().strip()
            if encoded_id:
                # Decode from Base64
                decoded_bytes = base64.urlsafe_b64decode(encoded_id.encode("utf-8"))
                return decoded_bytes.decode("utf-8")
    return None


def write_last_id(email_id):
    """Encodes and writes the latest processed email ID to the state file."""
    # Encode to Base64
    encoded_bytes = base64.urlsafe_b64encode(email_id.encode("utf-8"))
    encoded_id = encoded_bytes.decode("utf-8")
    with open(STATE_FILE, "w") as f:
        f.write(encoded_id)


def fetch_emails(service, max_results=10):
    """
    Fetches emails, extracts key information, and returns a list of email data.
    Only processes emails newer than the last processed email ID.
    """
    print("Fetching emails...")

    # Get the latest processed email ID
    latest_processed_id = read_last_id()

    # Get the list of recent messages
    results = (
        service.users().messages().list(userId="me", maxResults=max_results).execute()
    )
    messages = results.get("messages", [])
    if not messages:
        print("No emails found.")
        return []

    email_data_list = []
    debug_file_created = False  # Track if we've created a debug file
    latest_id_this_run = None  # Track the latest ID processed in this run

    for msg_info in messages:
        # Skip if we've already processed this email
        if latest_processed_id and msg_info["id"] == latest_processed_id:
            print(f"Reached previously processed email ID: {latest_processed_id}")
            break

        # Get the full raw email message
        msg_raw = (
            service.users()
            .messages()
            .get(userId="me", id=msg_info["id"], format="raw")
            .execute()
        )
        # Decode the raw message from base64
        msg_str = base64.urlsafe_b64decode(msg_raw["raw"].encode("ASCII"))

        # Parse the raw string into an email message object
        mime_msg = message_from_bytes(msg_str, policy=default)

        # Extract headers
        sender = mime_msg["from"]
        subject = mime_msg["subject"]
        date = mime_msg["date"]

        # Get the clean body text using our helper function
        body, body_source, attachments = get_email_body(mime_msg, msg_info["id"])

        # Create debug file for the first email only
        if not debug_file_created and body:
            create_debug_file(
                mime_msg,
                msg_info["id"],
                sender,
                subject,
                date,
                body,
                body_source,
                attachments,
            )
            debug_file_created = True
            print(f"Debug file created for email: {subject}")

        # We only care about emails where we could successfully extract a body
        if body:
            email_data = {
                "id": msg_info["id"],
                "sender": sender,
                "subject": subject,
                "date": date,
                "body": body,  # Clean, processed body content
                "body_source": body_source,  # "plain_text" or "html_cleaned"
                "attachments": attachments,
            }
            email_data_list.append(email_data)
            if latest_id_this_run == None:
                latest_id_this_run = msg_info["id"]  # Track the latest ID processed
            print(f"Processed email: {subject} (ID: {msg_info['id']})")
        else:
            print(f"No readable body found for email: {subject}")

    # Update the latest processed email ID if we processed any emails
    if latest_id_this_run:
        write_last_id(latest_id_this_run)
        print(f"Successfully processed {len(email_data_list)} new emails.")
    else:
        print("No new emails to process.")

    return email_data_list


def create_debug_file(
    mime_msg, email_id, sender, subject, date, final_body, body_source, attachments
):
    """
    Creates a debug file with all raw email data for troubleshooting.
    """
    debug_filename = f"debug_email_{email_id}.txt"

    with open(debug_filename, "w", encoding="utf-8") as f:
        f.write("=" * 80 + "\n")
        f.write("EMAIL DEBUG INFORMATION\n")
        f.write("=" * 80 + "\n\n")

        # Basic email info
        f.write("BASIC EMAIL INFO:\n")
        f.write("-" * 40 + "\n")
        f.write(f"Email ID: {email_id}\n")
        f.write(f"Sender: {sender}\n")
        f.write(f"Subject: {subject}\n")
        f.write(f"Date: {date}\n")
        f.write(f"Body Source: {body_source}\n")
        f.write(
            f"Final Body Length: {len(final_body) if final_body else 0} characters\n\n"
        )

        # All headers
        f.write("ALL EMAIL HEADERS:\n")
        f.write("-" * 40 + "\n")
        for header_name, header_value in mime_msg.items():
            f.write(f"{header_name}: {header_value}\n")
        f.write("\n")

        # Raw body parts analysis
        f.write("RAW BODY PARTS ANALYSIS:\n")
        f.write("-" * 40 + "\n")

        body_plain_raw = None
        body_html_raw = None

        for i, part in enumerate(mime_msg.walk()):
            f.write(f"\n--- PART {i} ---\n")
            f.write(f"Content-Type: {part.get_content_type()}\n")
            f.write(
                f"Content-Disposition: {part.get('Content-Disposition', 'Not set')}\n"
            )
            f.write(f"Filename: {part.get_filename() or 'No filename'}\n")
            f.write(f"Charset: {part.get_content_charset() or 'Not specified'}\n")

            # Check if this is an attachment
            is_attachment = (
                part.get_filename()
                and part.get("Content-Disposition")
                and "attachment" in part.get("Content-Disposition")
            )
            f.write(f"Is Attachment: {is_attachment}\n")

            if not is_attachment:
                try:
                    payload = part.get_payload(decode=True)
                    if payload:
                        content_type = part.get_content_type()
                        if content_type == "text/plain":
                            body_plain_raw = payload.decode(
                                part.get_content_charset() or "utf-8", errors="ignore"
                            )
                            f.write(f"Plain Text Content :\n{body_plain_raw}...\n")
                        elif content_type == "text/html":
                            body_html_raw = payload.decode(
                                part.get_content_charset() or "utf-8", errors="ignore"
                            )
                            f.write(f"HTML Content :\n{body_html_raw}...\n")
                        else:
                            f.write(f"Other Content Type: {content_type}\n")
                            f.write(f"Content :\n{payload}...\n")
                except Exception as e:
                    f.write(f"Error reading part: {e}\n")

        # Final processed body
        f.write("\n" + "=" * 80 + "\n")
        f.write("FINAL PROCESSED BODY:\n")
        f.write("=" * 80 + "\n")
        if final_body:
            f.write(final_body)
        else:
            f.write("No body content extracted")

        # Attachments info
        f.write("\n\n" + "=" * 80 + "\n")
        f.write("ATTACHMENTS INFORMATION:\n")
        f.write("=" * 80 + "\n")
        if attachments:
            for i, attachment in enumerate(attachments):
                f.write(f"\nAttachment {i+1}:\n")
                f.write(f"  Original Filename: {attachment['original_filename']}\n")
                f.write(f"  Saved Filename: {attachment['saved_filename']}\n")
                f.write(f"  Content Type: {attachment['content_type']}\n")
                f.write(f"  Size: {attachment['size']} bytes\n")
        else:
            f.write("No attachments found")

        # Raw email structure
        f.write("\n\n" + "=" * 80 + "\n")
        f.write("EMAIL STRUCTURE SUMMARY:\n")
        f.write("=" * 80 + "\n")
        f.write(f"Total parts: {len(list(mime_msg.walk()))}\n")
        f.write(f"Has plain text: {body_plain_raw is not None}\n")
        f.write(f"Has HTML: {body_html_raw is not None}\n")
        f.write(f"Has attachments: {len(attachments) > 0}\n")
        f.write(f"Body source used: {body_source}\n")

    print(f"Debug file created: {debug_filename}")


# --- MODULE 3: SCHEDULER & MAIN JOB ---
def check_emails_job():
    """The main job to be scheduled."""
    print("Running email check job...")
    service = get_gmail_service()
    print("service fetched")
    emails = fetch_emails(service, max_results=10)  # Process up to 10 emails per run
    # if emails:
    #     # Later, this will be: llm_pipeline(emails)
    #     for email in emails:
    #         print(f"Found email: {email['subject']}")
    #         if email["attachments"]:
    #             print(f"  Attachments: {len(email['attachments'])}")
    #             for attachment in email["attachments"]:
    #                 print(
    #                     f"    - {attachment['original_filename']} -> {attachment['saved_filename']} ({attachment['size']} bytes)"
    #                 )

    #         # Display body information
    #         print(f"  Body source: {email['body_source']}")
    #         print(f"  Body content: {email['body']}...")
    # else:
    #     print("No new emails to process.")
