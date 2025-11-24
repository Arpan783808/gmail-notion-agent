# notion_handler.py
import os
from notion_client import Client
from llm_pipeline import EmailAnalysis

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
DATABASE_ID = os.getenv("NOTION_DATABASE_ID")

notion = Client(auth=NOTION_TOKEN)


def add_email_to_notion(analysis: EmailAnalysis, email_data: dict):
    """
    Adds a new page to the Notion database, setting the summary as the title
    and adding action items as a to-do list inside the page content.
    """
    print(f"  > Adding enriched email to Notion: {analysis.summary[:50]}...")

    # --- Handle the date payload correctly ---
    due_date_payload = None
    if analysis.due_date and analysis.due_date != "N/A":
        due_date_payload = {"start": analysis.due_date}

    # --- NEW: Build the page content (children blocks) ---
    children_blocks = [
        {
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [{"type": "text", "text": {"content": "Action Items"}}]
            },
        },
        # Create a to_do block for each action item
        *[
            {
                "object": "block",
                "type": "to_do",
                "to_do": {
                    "rich_text": [{"type": "text", "text": {"content": item}}],
                    "checked": False,
                },
            }
            for item in analysis.action_items
        ],
        {"object": "block", "type": "divider", "divider": {}},
        {
            "object": "block",
            "type": "paragraph",
            "paragraph": {
                "rich_text": [
                    {
                        "type": "text",
                        "text": {
                            "content": f"Original Sender: {email_data.get('sender', 'N/A')}"
                        },
                    }
                ]
            },
        },
    ]

    try:
        notion.pages.create(
            parent={"database_id": DATABASE_ID},
            # --- MODIFIED: Update the properties payload ---
            properties={
                "title": {"title": [{"text": {"content": analysis.summary}}]},
                "priority": {"select": {"name": analysis.priority}},
                "due_date": {"date": due_date_payload},
                "sender": {
                    "rich_text": [
                        {
                            "text": {
                                "content": email_data.get("sender", "Unknown Sender")
                            }
                        }
                    ]
                },
            },
            # --- NEW: Add the children blocks to create page content ---
            children=children_blocks,
        )
        print("  > Successfully added to Notion with structured content.")
    except Exception as e:
        print(f"  > FAILED to add to Notion: {e}")
