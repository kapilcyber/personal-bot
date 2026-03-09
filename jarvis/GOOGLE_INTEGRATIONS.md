# Google Services Integration Guide

## Overview

Jarvis now has full integration with Google services using the updated `credentials.json` file. All services use a unified authentication system.

---

## ✅ Implemented Integrations

### 1. Google Calendar ✅
**Status:** Fully Integrated

**Features:**
- View today's events
- View upcoming events (next 24 hours)
- Create calendar events
- Meeting reminders (15-minute advance notifications)
- Natural language queries

**Voice Commands:**
- "What's on my calendar today?"
- "Show my schedule"
- "Do I have any meetings?"
- "What events do I have?"

**Functions:**
- `get_calendar_service()` - Get authenticated Calendar service
- `get_today_events()` - Get today's events
- `get_upcoming_events(hours)` - Get upcoming events
- `create_calendar_event(title, start_time, end_time, description, attendees)` - Create event
- `handle_calendar_query(query)` - Handle calendar queries

---

### 2. Google Meet ✅
**Status:** Fully Integrated

**Features:**
- Create Google Meet links
- Schedule meetings with video conference
- Add attendees automatically
- Get Meet link from calendar event

**Voice Commands:**
- "Create Google Meet"
- "Schedule meet"
- "Create meeting with video"

**Functions:**
- `create_google_meet(title, start_time, end_time, description, attendees)` - Create Meet link

**Example Usage:**
```python
from engine.features import create_google_meet
from datetime import datetime, timedelta

# Create a Meet for tomorrow at 3 PM
start_time = datetime.now() + timedelta(days=1)
start_time = start_time.replace(hour=15, minute=0)

meet_link = create_google_meet(
    title="Team Meeting",
    start_time=start_time,
    attendees=["john@example.com", "jane@example.com"]
)
```

---

### 3. Gmail ✅
**Status:** Fully Integrated

**Features:**
- Send emails
- Check unread emails
- Read email details (subject, sender, date)
- Email notifications
- Background email checking (every 5 minutes)

**Voice Commands:**
- "Check my emails"
- "Show unread emails"
- "Send email to [email]"
- "New emails"

**Functions:**
- `get_gmail_service()` - Get authenticated Gmail service
- `send_email(to, subject, body, attachments)` - Send email
- `get_unread_emails(limit)` - Get unread emails
- `checkNewEmails()` - Background email checker

**Example Usage:**
```python
from engine.features import send_email, get_unread_emails

# Send email
send_email(
    to="john@example.com",
    subject="Meeting Reminder",
    body="Don't forget about our meeting tomorrow at 3 PM.",
    attachments=["document.pdf"]  # Optional
)

# Get unread emails
emails = get_unread_emails(limit=10)
for email in emails:
    print(f"From: {email['from']}")
    print(f"Subject: {email['subject']}")
    print(f"Snippet: {email['snippet']}")
```

---

### 4. Google Drive ✅
**Status:** Fully Integrated

**Features:**
- List files in Drive
- Search files by name
- Get file information (ID, name, type, link)
- Access file web links

**Voice Commands:**
- "List Drive files"
- "Find file in Drive"
- "Search Drive for [filename]"
- "Show Google Drive files"

**Functions:**
- `get_drive_service()` - Get authenticated Drive service
- `list_drive_files(query, limit)` - List files
- `search_drive_file(filename)` - Search for file

**Example Usage:**
```python
from engine.features import list_drive_files, search_drive_file

# List all files
files = list_drive_files(limit=20)
for file in files:
    print(f"{file['name']} ({file['mimeType']})")

# Search for specific file
file_info = search_drive_file("resume.pdf")
if file_info:
    print(f"Found: {file_info['name']}")
    print(f"Link: {file_info['webViewLink']}")
```

---

### 5. Google Sheets ✅
**Status:** Fully Integrated

**Features:**
- Read data from spreadsheets
- Write data to spreadsheets
- Access any sheet by ID and range

**Voice Commands:**
- "Read sheet [spreadsheet_id]"
- "Update sheet [spreadsheet_id]"

**Functions:**
- `get_sheets_service()` - Get authenticated Sheets service
- `read_sheet(spreadsheet_id, range_name)` - Read data
- `write_to_sheet(spreadsheet_id, range_name, values)` - Write data

**Example Usage:**
```python
from engine.features import read_sheet, write_to_sheet

# Read data
spreadsheet_id = "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms"
range_name = "Sheet1!A1:C10"
data = read_sheet(spreadsheet_id, range_name)

# Write data
values = [
    ["Name", "Age", "City"],
    ["John", "30", "New York"],
    ["Jane", "25", "London"]
]
write_to_sheet(spreadsheet_id, "Sheet1!A1", values)
```

---

### 6. Google Contacts ✅
**Status:** Fully Integrated

**Features:**
- Get all contacts
- Search contacts by name
- Access contact details (name, email, phone)
- Sync with local contact database

**Voice Commands:**
- "Show Google contacts"
- "Search contact [name]"
- "Find contact [name]"
- "Sync contacts"

**Functions:**
- `get_contacts_service()` - Get authenticated Contacts service
- `get_google_contacts(limit)` - Get all contacts
- `search_google_contact(name)` - Search contact

**Example Usage:**
```python
from engine.features import get_google_contacts, search_google_contact

# Get all contacts
contacts = get_google_contacts(limit=100)
for contact in contacts:
    print(f"{contact['name']}: {contact['emails']}")

# Search for specific contact
contact = search_google_contact("John Doe")
if contact:
    print(f"Name: {contact['name']}")
    print(f"Email: {contact['emails'][0] if contact['emails'] else 'N/A'}")
    print(f"Phone: {contact['phones'][0] if contact['phones'] else 'N/A'}")
```

---

## Configuration

### Credentials Setup

1. **Place `credentials.json`** in the `jarvis` folder (same level as `main.py`)
2. **First Run:** The app will open a browser for OAuth authentication
3. **Token Storage:** After authentication, `token.json` will be created automatically

### Required Scopes

All required scopes are defined in `jarvis/engine/config.py`:

```python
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
```

---

## Unified Authentication

All Google services use a single authentication system:

1. **Single Credentials File:** `credentials.json` (in jarvis folder)
2. **Single Token File:** `token.json` (auto-generated after first auth)
3. **Shared Credentials:** All services use `get_google_credentials()`
4. **Automatic Refresh:** Tokens refresh automatically when expired

---

## Background Services

### Email Checker
- Runs every 5 minutes
- Checks for new unread emails
- Sends desktop notifications
- Speaks email details

### Meeting Reminder
- Runs every 60 seconds
- Checks for meetings in next 15 minutes
- Sends notifications and speaks reminders

---

## Error Handling

All functions include comprehensive error handling:
- Returns `None` or empty list on error
- Prints error messages to console
- Graceful fallback for missing credentials
- User-friendly error messages

---

## Voice Command Examples

### Calendar
- "What's on my calendar today?"
- "Show my schedule"
- "Do I have any meetings?"

### Gmail
- "Check my emails"
- "Show unread emails"
- "New emails"

### Drive
- "List Drive files"
- "Find file in Drive"
- "Search Drive for resume"

### Contacts
- "Show Google contacts"
- "Search contact John"
- "Find contact Jane"

### Meet
- "Create Google Meet"
- "Schedule meet"

---

## Technical Details

### Service Functions
All services follow the same pattern:
1. Get credentials via `get_google_credentials()`
2. Build service using `build('service_name', 'version', credentials=creds)`
3. Return service object or None

### Thread Safety
- All database operations are thread-safe
- Background services use separate database connections
- Credentials are shared safely across threads

---

## Future Enhancements

### Planned Features
- Email composition via voice
- Calendar event creation via voice
- Drive file upload/download
- Sheets data manipulation via voice
- Contact creation/editing
- Advanced Meet scheduling with natural language

---

## Troubleshooting

### Authentication Issues
1. **Check credentials.json:** Ensure file is in jarvis folder
2. **Delete token.json:** Remove old token and re-authenticate
3. **Check Scopes:** Ensure all required scopes are in credentials.json

### Service Not Available
- Check internet connection
- Verify credentials are valid
- Check console for error messages
- Re-authenticate if token expired

---

## API Limits

### Gmail
- 1 billion quota units per day
- Each email read = 5 quota units

### Calendar
- 1,000,000 queries per day
- 10,000 queries per 100 seconds per user

### Drive
- 1,000 queries per 100 seconds per user
- 10,000 queries per 100 seconds

### Sheets
- 500 requests per 100 seconds per project
- 100 requests per 100 seconds per user

### Contacts
- 1,000 queries per 100 seconds per user

---

**Last Updated:** December 2024  
**Version:** 1.0


