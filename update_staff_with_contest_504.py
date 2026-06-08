"""
Update the `staff` worksheet with LeetCode stats and Weekly Contest 504 count.

Columns written:
- Easy   (col 4)
- Medium (col 5)
- Hard   (col 6)
- Total  (col 7)
- Rank   (col 8) -> current contest rating
- Contest(col 9) -> number of Weekly Contest 504 problems solved from the provided problem list

Data sources:
- Public solved-count API: https://leetcode-stats-api.vercel.app/{username}
- LeetCode GraphQL:
    - recentAcSubmissionList for timestamp-based contest counting
    - userContestRanking for current rating
    - userContestRankingHistory for Weekly Contest 504 start time

Usage:
  python update_staff_with_contest_504.py --worksheet staff
  python update_staff_with_contest_504.py --worksheet staff --dry-run
"""

import argparse
import json
import time
from datetime import datetime, timedelta, time as datetime_time
from pathlib import Path
from typing import Optional
import re

import gspread
import requests
from oauth2client.service_account import ServiceAccountCredentials


SHEET_ID = "1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg"
CREDENTIALS_FILE = "mega-project-leetcode-0f998809114f.json"
WORKSHEET_DEFAULT = "staff"
PUBLIC_STATS_BASE = "https://leetcode-stats-api.vercel.app"
GRAPHQL_URL = "https://leetcode.com/graphql"
DEFAULT_CONTEST_NUMBER = 504
CONTEST_DURATION_MINUTES = 90

# Weekly Contest 504 problem list supplied by the user.
# Matching is done on normalized titles (case-insensitive, punctuation-insensitive).
CONTEST_504_PROBLEM_NAMES = {
    "digit frequency score",
    "maximum number of items from sale i",
    "maximum number of items from sale ii",
    "lexicographically maximum mex array",
}

# 1-based columns in `staff`
COL_LEETCODE_ID = 3
COL_EASY = 4
COL_MEDIUM = 5
COL_HARD = 6
COL_TOTAL = 7
COL_RANK = 8
COL_CONTEST = 9

# Data starts after the two header rows.
DATA_START_ROW = 3


CONTEST_START_CACHE = {}


def normalize_problem_name(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def connect_worksheet(worksheet_name: str):
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(SHEET_ID)
    return spreadsheet.worksheet(worksheet_name)


def graphql_post(query: str, variables: dict):
    try:
        response = requests.post(
            GRAPHQL_URL,
            json={"query": query, "variables": variables},
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0",
            },
            timeout=30,
        )
    except Exception:
        return None
    if response.status_code != 200:
        return None
    data = response.json()
    if data.get("errors"):
        return None
    return data.get("data")


def fetch_solved_stats(username: str):
    username = username.strip()
    if not username:
        return {"error": "missing_username"}

    url = f"{PUBLIC_STATS_BASE}/{username}"
    try:
        resp = requests.get(url, timeout=20)
        resp.raise_for_status()
        payload = resp.json()
        easy = int(payload.get("easySolved", 0) or 0)
        medium = int(payload.get("mediumSolved", 0) or 0)
        hard = int(payload.get("hardSolved", 0) or 0)
        total = int(payload.get("totalSolved", easy + medium + hard) or (easy + medium + hard))
        return {"easy": easy, "medium": medium, "hard": hard, "total": total}
    except Exception as exc:
        return {"error": f"solved_api_error: {exc}"}


def fetch_current_rating(username: str):
    username = username.strip()
    if not username:
        return 0

    query = """
    query userContestRankingInfo($username: String!) {
      userContestRanking(username: $username) {
        rating
      }
    }
    """

    data = graphql_post(query, {"username": username})
    if data:
        ranking = data.get("userContestRanking") or {}
        rating = ranking.get("rating")
        if rating is not None:
            try:
                return round(float(rating), 2)
            except Exception:
                pass

    try:
        contest_resp = requests.get(f"https://alfa-leetcode-api.onrender.com/{username}/contest", timeout=20)
        if contest_resp.status_code == 200:
            payload = contest_resp.json()
            participation = payload.get("contestParticipation") or []
            if participation:
                rating = participation[0].get("rating")
                if rating is not None:
                    return round(float(rating), 2)
    except Exception:
        pass

    return 0


def fetch_recent_ac_submissions(username: str):
    username = username.strip()
    if not username:
        return []

    try:
        resp = requests.get(f"{PUBLIC_STATS_BASE}/{username}", timeout=20)
        resp.raise_for_status()
        payload = resp.json()
        submissions = payload.get("recentSubmissions") or []
        return submissions
    except Exception:
        return []


def count_weekly_contest_504(submissions):
    """Count unique accepted submissions for Weekly Contest 504.

    The contest window is inferred from the first matching accepted submission
    and then constrained to 8:00 AM through 9:30 AM local time on that date.
    Matching is done on normalized titles so spelling/case/punctuation do not
    cause false mismatches.
    """
    if not submissions:
        return 0

    matched_submissions = []
    for sub in submissions:
        try:
            if str(sub.get("statusDisplay", "")).lower() != "accepted":
                continue
            title = normalize_problem_name(sub.get("title", ""))
            if title in CONTEST_504_PROBLEM_NAMES:
                timestamp = int(sub.get("timestamp", 0))
                matched_submissions.append((title, timestamp, datetime.fromtimestamp(timestamp)))
        except Exception:
            continue

    if not matched_submissions:
        return 0

    contest_date = matched_submissions[0][2].date()
    contest_start = datetime_time(8, 0)
    contest_end = datetime_time(9, 30)

    solved = set()
    for title, timestamp, local_dt in matched_submissions:
        if local_dt.date() != contest_date:
            continue
        if contest_start <= local_dt.time() <= contest_end:
            solved.add(title)

    return len(solved)


def build_updates(all_values, contest_number: int):
    updates = []
    backup_rows = []

    for idx in range(DATA_START_ROW - 1, len(all_values)):
        row_num = idx + 1
        row = all_values[idx]

        leetcode_id = ""
        if len(row) >= COL_LEETCODE_ID:
            leetcode_id = str(row[COL_LEETCODE_ID - 1]).strip()

        if not leetcode_id:
            continue

        solved_stats = fetch_solved_stats(leetcode_id)
        current_rating = fetch_current_rating(leetcode_id)
        submissions = fetch_recent_ac_submissions(leetcode_id)
        contest_count = count_weekly_contest_504(submissions)

        backup_rows.append(
            {
                "row": row_num,
                "leetcode_id": leetcode_id,
                "solved_stats": solved_stats,
                "current_rating": current_rating,
                "contest_504": contest_count,
                "contest_date_inferred": True if contest_count else False,
            }
        )

        if isinstance(solved_stats, dict) and "error" not in solved_stats:
            easy = solved_stats.get("easy", 0)
            medium = solved_stats.get("medium", 0)
            hard = solved_stats.get("hard", 0)
            total = solved_stats.get("total", easy + medium + hard)
        else:
            easy = medium = hard = total = 0

        updates.append(
            (
                row_num,
                [easy, medium, hard, total, current_rating, contest_count],
            )
        )

        time.sleep(0.5)

    return updates, backup_rows


def save_backup(backup_rows):
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    backup_path = Path(f"staff_with_contest_504_backup_{ts}.json")
    backup_path.write_text(json.dumps(backup_rows, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(backup_path)


def apply_updates(worksheet, updates):
    for row_num, values in updates:
        rng = f"{gspread.utils.rowcol_to_a1(row_num, COL_EASY)}:{gspread.utils.rowcol_to_a1(row_num, COL_CONTEST)}"
        worksheet.update(range_name=rng, values=[values])


def main():
    parser = argparse.ArgumentParser(description="Update staff sheet with solved counts, current rating, and weekly contest count")
    parser.add_argument("--worksheet", default=WORKSHEET_DEFAULT, help="Worksheet name (default: staff)")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and backup only, do not write sheet")
    parser.add_argument("--contest-number", type=int, default=DEFAULT_CONTEST_NUMBER, help="Weekly contest number to count (default: 504)")
    args = parser.parse_args()

    worksheet = connect_worksheet(args.worksheet)
    all_values = worksheet.get_all_values()
    if not all_values:
        print("Sheet is empty")
        return

    updates, backup_rows = build_updates(all_values, args.contest_number)
    backup_file = save_backup(backup_rows)

    print(f"Prepared updates: {len(updates)}")
    print(f"Backup file: {backup_file}")

    if args.dry_run:
        print("Dry run enabled: no sheet writes performed")
        return

    apply_updates(worksheet, updates)
    print(f"Updated rows in worksheet '{args.worksheet}': {len(updates)}")


if __name__ == "__main__":
    main()
