import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the same directory as this file
_env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(_env_path)

ASSISTANT_NAME = os.getenv("ASSISTANT_NAME", "jarvis")

# Eel web server port (change if 8080 is in use)
PORT = int(os.getenv("PORT", "8080"))

# OpenAI API key (get it from https://platform.openai.com/api-keys)
LLM_KEY = os.getenv("LLM_KEY", "")

# Google API Configuration
# Credentials file location (relative to jarvis folder)
GOOGLE_CREDENTIALS_FILE = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
GOOGLE_TOKEN_FILE = os.getenv("GOOGLE_TOKEN_FILE", "token.json")

# Google API Scopes - All required scopes for Calendar, Meet,
# Gmail, Drive, Sheets, Contacts
GOOGLE_SCOPES = [
    'https://www.googleapis.com/auth/calendar',
    'https://www.googleapis.com/auth/calendar.events',
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.compose',
    'https://www.googleapis.com/auth/drive.readonly',
    'https://www.googleapis.com/auth/drive.file',
    'https://www.googleapis.com/auth/spreadsheets.readonly',
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/contacts.readonly',
    'https://www.googleapis.com/auth/contacts',
]