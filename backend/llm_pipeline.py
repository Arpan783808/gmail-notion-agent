import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.prompts import ChatPromptTemplate
from langchain_core.pydantic_v1 import BaseModel, Field
from typing import List

# Load environment variables from .env file
load_dotenv()


# The Pydantic contract
class EmailAnalysis(BaseModel):
    is_actionable: bool = Field(
        description="Is there a specific task, request, or question that requires action? True or False."
    )
    priority: str = Field(
        description="The priority of the email, can be 'High', 'Medium', or 'Low'."
    )
    summary: str = Field(description="A two-three word description of the mail")
    action_items: List[str] = Field(
        description="""A list of specific, clear actions to be taken. If there are any links ,include them
        If none, return an empty list. List these action items such that the person who has no idea of the mail 
        is able to know what is demanded from him."""
    )
    due_date: str = Field(
        description="The due date for the action items in YYYY-MM-DD format. If not mentioned, return "
        "N/A"
        "."
    )


# The Prompt Template
prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """You are a hyper-efficient executive email intelligence AI. 
            Your task is to analyze an email and extract structured,
            actionable information based on the provided JSON schema 
            so that we can segregate the important emails from the regular ones . 
            Respond ONLY with the JSON object.""",
        ),
        (
            "human",
            "Please analyze the following email content:\n\n---\n\n{email_content}",
        ),
    ]
)

llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

structured_llm = llm.with_structured_output(EmailAnalysis)
chain = prompt | structured_llm


def analyze_email(email_content: str) -> EmailAnalysis:
    """
    Analyzes the email content using the LLM chain and returns a structured EmailAnalysis object.
    """
    print("  > Analyzing email with Gemini Flash...")
    try:
        response = chain.invoke({"email_content": email_content})
        print("  > Gemini analysis successful.")
        return response
    except Exception as e:
        print(f"  > Gemini analysis failed: {e}")
        return None
