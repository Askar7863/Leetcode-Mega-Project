"""
Update the `staff` worksheet with latest LeetCode stats.

Updates these columns per user row:
- Easy   (col 4)
- Medium (col 5)
- Hard   (col 6)
- Total  (col 7)
- Rank   (col 8) -> current contest rating

Data sources:
- Public solved-count API (`https://leetcode-stats-api.vercel.app`)
- Alpha contest API (`https://alfa-leetcode-api.onrender.com`) for current rating

Usage:
  python update_staff_problems_and_rank.py
  python update_staff_problems_and_rank.py --worksheet staff --dry-run
"""

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import gspread
import requests
from oauth2client.service_account import ServiceAccountCredentials


SHEET_ID = "1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg"
CREDENTIALS_FILE = "mega-project-leetcode-0f998809114f.json"
WORKSHEET_DEFAULT = "staff"
ALPHA_BASE = "https://alfa-leetcode-api.onrender.com"
PUBLIC_STATS_BASE = "https://leetcode-stats-api.vercel.app"

# 1-based columns
COL_LEETCODE_ID = 3
COL_EASY = 4
COL_MEDIUM = 5
COL_HARD = 6
COL_TOTAL = 7
COL_RANK = 8

# Staff sheet has 2 header rows (row 1 and row 2)
DATA_START_ROW = 3


def connect_worksheet(worksheet_name: str):
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(SHEET_ID)
    return spreadsheet.worksheet(worksheet_name)


def fetch_public_solved_stats(username: str):
    username = username.strip()
    if not username:
        return None

    solved_url = f"{PUBLIC_STATS_BASE}/{username}"

    try:
        solved_resp = requests.get(solved_url, timeout=20)
        solved_resp.raise_for_status()
        solved_data = solved_resp.json()

        easy = int(solved_data.get("easySolved", 0) or 0)
        medium = int(solved_data.get("mediumSolved", 0) or 0)
        hard = int(solved_data.get("hardSolved", 0) or 0)
        total = int(solved_data.get("totalSolved", easy + medium + hard) or (easy + medium + hard))
    except Exception as exc:
        return {"error": f"public_stats_error: {exc}"}

    return {
        "easy": easy,
        "medium": medium,
        "hard": hard,
        "total": total,
    }


def fetch_current_rating(username: str):
    username = username.strip()
    if not username:
        return 0

    contest_url = f"{ALPHA_BASE}/{username}/contest"

    try:
        contest_resp = requests.get(contest_url, timeout=20)
        if contest_resp.status_code == 200:
            contest_data = contest_resp.json()
            participation = contest_data.get("contestParticipation") or []
            if participation:
                latest = participation[0]
                contest_rating = latest.get("rating")
                if contest_rating is not None:
                    return round(float(contest_rating), 2)
    except Exception:
        # Keep rating blank when contest endpoint is unavailable.
        pass

    return 0


def build_updates(all_values):
    updates = []
    backup_rows = []

    for idx in range(DATA_START_ROW - 1, len(all_values)):
        sheet_row = idx + 1
        row = all_values[idx]

        username = ""
        if len(row) >= COL_LEETCODE_ID:
            username = str(row[COL_LEETCODE_ID - 1]).strip()

        if not username:
            continue

        stats = fetch_public_solved_stats(username)
        rating = fetch_current_rating(username)

        backup_rows.append({"row": sheet_row, "username": username, "stats": stats, "rating": rating})

        if isinstance(stats, dict) and "error" not in stats:
            values = [
                stats.get("easy", 0),
                stats.get("medium", 0),
                stats.get("hard", 0),
                stats.get("total", 0),
                rating,
            ]
        else:
            # Keep the row numeric even if the API lookup failed.
            values = [0, 0, 0, 0, rating if rating != "" else 0]

        updates.append((sheet_row, values))
        time.sleep(0.5)

    return updates, backup_rows


def save_backup(backup_rows):
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    backup_path = Path(f"staff_alpha_stats_backup_{ts}.json")
    backup_path.write_text(json.dumps(backup_rows, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(backup_path)


def apply_updates(worksheet, updates):
    for row_num, values in updates:
        rng = f"{gspread.utils.rowcol_to_a1(row_num, COL_EASY)}:{gspread.utils.rowcol_to_a1(row_num, COL_RANK)}"
        worksheet.update(range_name=rng, values=[values])


def main():
    parser = argparse.ArgumentParser(description="Update staff sheet problems solved and rating rank")
    parser.add_argument("--worksheet", default=WORKSHEET_DEFAULT, help="Worksheet name (default: staff)")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and backup only, do not write sheet")
    args = parser.parse_args()

    ws = connect_worksheet(args.worksheet)
    all_values = ws.get_all_values()
    if not all_values:
        print("Sheet is empty")
        return

    updates, backup_rows = build_updates(all_values)
    backup_file = save_backup(backup_rows)

    print(f"Prepared updates: {len(updates)}")
    print(f"Backup file: {backup_file}")

    if args.dry_run:
        print("Dry run enabled: no sheet writes performed")
        return

    apply_updates(ws, updates)
    print(f"Updated rows in worksheet '{args.worksheet}': {len(updates)}")


if __name__ == "__main__":
    main()
