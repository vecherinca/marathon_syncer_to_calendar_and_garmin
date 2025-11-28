import argparse
import csv
import hashlib
import os
from datetime import datetime, timedelta
from typing import Dict, List, Set

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


SCOPES = ["https://www.googleapis.com/auth/calendar"]
SYNC_MARKER = "[MARATHON_SYNC]"
DEFAULT_TZ = "Europe/Paris"

def get_service():
    """Authorize and return Google Calendar service."""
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

    return build("calendar", "v3", credentials=creds)


def read_csv_rows(path: str) -> List[Dict[str, str]]:
    """Read all rows from the CSV as dicts."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def normalize_bool(val) -> bool:
    """Turn CSV 'All Day Event' etc into bool."""
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    s = str(val).strip().lower()
    return s in {"true", "1", "yes", "y"}


def make_event_id(row: Dict[str, str]) -> str:
    """
    Stable ID for an event, based on Start Date + Subject.

    Google event IDs must be 5–1024 chars, chars [a-v0-9].
    SHA1 hex digest (0-9a-f) fits into that range.
    """
    key = f"{row.get('Start Date', '').strip()}|{row.get('Subject', '').strip()}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()