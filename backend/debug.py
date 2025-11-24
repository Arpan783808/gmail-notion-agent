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
