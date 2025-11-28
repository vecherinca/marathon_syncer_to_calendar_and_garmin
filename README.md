# Masha Calendar Sync (CSV → Google Calendar)

Sync your marathon plan from a CSV (your SSOT) into Google Calendar. The script:
- Creates events that are missing
- Updates events that changed
- Optionally deletes events that were removed from the CSV (only those it manages)

## CSV format (auto-detected)
Your file `masha-marathon3.csv` has columns:
- `Subject` (string) — event title
- `Start Date` (YYYY-MM-DD) — the day of the all-day event
- `All Day Event` (True/False) — currently True in your file
- `Description` (string) — event notes

> The script makes all-day events. If you later add timed sessions, see the TODO in the code to extend the mapping.

## Setup

1. **Python deps**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Enable Google Calendar API**
   - Open Google Cloud Console → APIs & Services → Enable APIs → **Google Calendar API**
   - Create **OAuth client ID** (type: Desktop App) and download the JSON
   - Save it in this folder as `credentials.json`

3. **First run (auth)**
   ```bash
   python sync_calendar.py --csv ../masha-marathon3.csv --calendar primary
   ```
   A browser will open to authorize. A `token.json` will be saved for reuse.

## Usage

- **Sync (create/update + cleanup)**:
  ```bash
  python sync_calendar.py --csv ../masha-marathon3.csv --calendar primary --cleanup
  ```

- **Just upsert (no deletions)**:
  ```bash
  python sync_calendar.py --csv ../masha-marathon3.csv --calendar primary
  ```

- **Dry-run** (show what would be done, no writes):
  ```bash
  python sync_calendar.py --csv ../masha-marathon3.csv --calendar primary --dry-run
  ```

- **Use a dedicated calendar**: create a new calendar in Google Calendar and pass its ID instead of `primary`.

## Notes
- The script generates a stable event ID from `Start Date + Subject` (sha1 hex). Re-running keeps events in sync.
- It only deletes events that contain the marker `[MARATHON_SYNC]` in the description and are outside the current CSV.
- Timezone is set to `Europe/Paris`. For all-day events, Calendar uses date-only fields.

## Airflow / GitHub Actions
Once it works locally, you can run this script from Airflow or GH Actions. Remember to provide `credentials.json` and `token.json` via secrets/volumes.
