import argparse
from sync_calendar.utils import get_service, read_csv_rows, normalize_bool, make_event_id
from datetime import datetime, timedelta
from typing import Dict, List, Set

from googleapiclient.errors import HttpError


SCOPES = ["https://www.googleapis.com/auth/calendar"]
SYNC_MARKER = "[MARATHON_SYNC]"
DEFAULT_TZ = "Europe/Paris"


def build_all_day_event(row: Dict[str, str], event_id: str) -> Dict:
    """Build an all-day event body from a CSV row."""
    start_date_str = (row.get("Start Date") or "").strip()
    if not start_date_str:
        raise ValueError("Missing Start Date")

    start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
    end_date = start_date + timedelta(days=1)  # all-day end is exclusive

    base_description = (row.get("Description") or "").strip()

    # ensure our marker is present so cleanup can safely target only managed events
    if SYNC_MARKER not in base_description:
        if base_description:
            description = f"{base_description}\n\n{SYNC_MARKER} id={event_id}"
        else:
            description = f"{SYNC_MARKER} id={event_id}"
    else:
        description = base_description

    return {
        "id": event_id,
        "summary": (row.get("Subject") or "").strip(),
        "description": description,
        "start": {"date": start_date.isoformat(), "timeZone": DEFAULT_TZ},
        "end": {"date": end_date.isoformat(), "timeZone": DEFAULT_TZ},
    }


def upsert_events(
    service,
    calendar_id: str,
    rows: List[Dict[str, str]],
    dry_run: bool,
) -> Set[str]:
    """
    For each CSV row:
      - compute stable event_id
      - if event exists → update
      - else → create
    Returns the set of all event_ids present in CSV (keep_ids for cleanup).
    """
    event_ids_in_csv: Set[str] = set()

    for row in rows:
        start_date = (row.get("Start Date") or "").strip()
        subject = (row.get("Subject") or "").strip()

        if not start_date or not subject:
            continue

        all_day = normalize_bool(row.get("All Day Event", True))
        event_id = make_event_id(row)
        event_ids_in_csv.add(event_id)

        if all_day:
            body = build_all_day_event(row, event_id)
        else:
            # TODO: extend for timed events if your CSV ever includes Start/End Time
            body = build_all_day_event(row, event_id)

        try:
            # Check if event with this ID already exists
            service.events().get(calendarId=calendar_id, eventId=event_id).execute()
            # Exists → UPDATE
            if dry_run:
                print(f"[DRY] Would update: {start_date} – {subject}")
            else:
                service.events().update(
                    calendarId=calendar_id,
                    eventId=event_id,
                    body=body,
                ).execute()
                print(f"Updated {start_date} – {subject}")
        except HttpError as e:
            if e.resp is not None and e.resp.status == 404:
                # Not found → CREATE
                if dry_run:
                    print(f"[DRY] Would create: {start_date} – {subject}")
                else:
                    service.events().insert(
                        calendarId=calendar_id,
                        body=body,
                    ).execute()
                    print(f"Created {start_date} – {subject}")
            else:
                print(f"Error for {start_date} – {subject}: {e}")

    return event_ids_in_csv


def cleanup_missing_events(
    service,
    calendar_id: str,
    rows: List[Dict[str, str]],
    keep_ids: Set[str],
    dry_run: bool,
) -> None:
    """
    Delete events that:
      - have our SYNC_MARKER in description
      - fall within the CSV date range
      - but whose IDs are not in keep_ids (i.e. removed from CSV).
    """
    if not rows:
        return

    dates = []
    for r in rows:
        s = (r.get("Start Date") or "").strip()
        if not s:
            continue
        try:
            dates.append(datetime.strptime(s, "%Y-%m-%d").date())
        except Exception:
            pass

    if not dates:
        return

    # RFC3339 – naive -> treat as UTC for simplicity
    time_min = datetime.combine(min(dates), datetime.min.time()).isoformat() + "Z"
    time_max = datetime.combine(max(dates) + timedelta(days=1), datetime.min.time()).isoformat() + "Z"

    page_token = None
    targets: Set[str] = set()

    while True:
        events_result = service.events().list(
            calendarId=calendar_id,
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=False,
            showDeleted=False,
            maxResults=2500,
            pageToken=page_token,
        ).execute()

        for ev in events_result.get("items", []):
            eid = ev.get("id", "")
            desc = (ev.get("description") or "") or ""
            if SYNC_MARKER in desc and eid not in keep_ids:
                targets.add(eid)

        page_token = events_result.get("nextPageToken")
        if not page_token:
            break

    for eid in targets:
        if dry_run:
            print(f"[DRY] Would delete orphan: {eid}")
        else:
            try:
                service.events().delete(
                    calendarId=calendar_id,
                    eventId=eid,
                ).execute()
                print(f"Deleted orphan event {eid}")
            except HttpError as e:
                print(f"Failed to delete {eid}: {e}")


def main():
    parser = argparse.ArgumentParser(
        description="Sync CSV to Google Calendar with upsert + optional cleanup",
    )
    parser.add_argument("--csv", required=True, help="Path to the CSV")
    parser.add_argument(
        "--calendar",
        default="primary",
        help="Calendar ID (default: primary). Use your marathon calendar ID if you don't want to touch primary.",
    )
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Delete events removed from CSV (only those created by this sync, identified by marker).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print actions without modifying calendar.",
    )
    args = parser.parse_args()

    service = get_service()
    rows = read_csv_rows(args.csv)
    import pdb; pdb.set_trace()
    keep_ids = upsert_events(service, args.calendar, rows, dry_run=args.dry_run)

    if args.cleanup:
        cleanup_missing_events(
            service,
            args.calendar,
            rows,
            keep_ids,
            dry_run=args.dry_run,
        )



if __name__ == "__main__":
    main()