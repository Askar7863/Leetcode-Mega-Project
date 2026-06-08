"""
Weekly Update Script for "new" Sheet - FIXED RATING LOGIC
==========================================================
Updates problems solved and LeetCode ratings for each week.

RATING LOGIC (CORRECTED):
- Each week shows the rating the student had DURING that specific week
- Week 1 (Dec 1-7, 2025) corresponds to Weekly Contest 427
- Ratings are fetched from contest history, not current rating

Week → Contest Mapping:
- Week 1 (Dec 1-7, 2025)   → Weekly Contest 427 (Dec 1, 2025)
- Week 2 (Dec 8-14, 2025)  → Weekly Contest 428 (Dec 8, 2025)
- Week 3 (Dec 15-21, 2025) → Weekly Contest 429 (Dec 15, 2025)
- Week 4 (Dec 22-28, 2025) → Weekly Contest 430 (Dec 22, 2025)
- Week 5 (Dec 29 - Jan 4)  → Weekly Contest 431 (Dec 29, 2025)
- Week 6 (Jan 5-11, 2026)  → Weekly Contest 432 (Jan 5, 2026)
- Week 7 (Jan 12-18, 2026) → Weekly Contest 433 (Jan 12, 2026)
- Week 8 (Jan 19-25, 2026) → Weekly Contest 434 (Jan 19, 2026)
- Week 9 (Jan 26 - Feb 1)  → Weekly Contest 435 (Jan 26, 2026)
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import requests
from datetime import datetime, timedelta
import time
import sys
import json
from pathlib import Path

# ============================================================================
# CONFIGURATION
# ============================================================================
CONFIG = {
    'SHEET_ID': '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg',
    'WORKSHEET_NAME': 'new',
    'CREDENTIALS_FILE': 'mega-project-leetcode-0f998809114f.json',
    'RATE_LIMIT_DELAY': 1.2,  # Seconds between API calls
    'MAX_RETRIES': 3,
    'BATCH_SIZE': 50,  # Rows per batch update
}

# Week 1 starts on December 1, 2025
WEEK_1_START = datetime(2025, 12, 1)

# Weekly Contest 427 was on December 1, 2025 (Week 1)
# So Week N corresponds to Weekly Contest (426 + N)
WEEK_1_CONTEST = 427  # Weekly Contest number for Week 1

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================
def get_week_date_range(week_number):
    """Get the start and end dates for a given week number."""
    start_date = WEEK_1_START + timedelta(weeks=week_number - 1)
    end_date = start_date + timedelta(days=6)
    return start_date, end_date


def get_current_week_number():
    """Get the current week number based on today's date."""
    today = datetime.now()
    days_since_week1 = (today - WEEK_1_START).days
    current_week = (days_since_week1 // 7) + 1
    return max(1, current_week)


def get_week_column(week_number):
    """Get the column indices for a given week."""
    problems_col = 4 + (week_number - 1) * 2  # 4, 6, 8, 10...
    score_col = problems_col + 1              # 5, 7, 9, 11...
    return problems_col, score_col


def get_contest_number_for_week(week_number):
    """
    Get the Weekly Contest number for a given week.
    Week 1 = Contest 427, Week 2 = Contest 428, etc.
    """
    return WEEK_1_CONTEST + (week_number - 1)


# ============================================================================
# LEETCODE API FUNCTIONS
# ============================================================================
def fetch_leetcode_submissions(username, max_retries=3):
    """Fetch recent accepted submissions from LeetCode GraphQL API."""
    url = "https://leetcode.com/graphql"
    
    query = """
    query recentAcSubmissions($username: String!, $limit: Int!) {
        recentAcSubmissionList(username: $username, limit: $limit) {
            id
            title
            titleSlug
            timestamp
        }
    }
    """
    
    for attempt in range(max_retries):
        try:
            response = requests.post(
                url,
                json={"query": query, "variables": {"username": username, "limit": 200}},
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("errors"):
                    return None
                if data.get("data") and data["data"].get("recentAcSubmissionList") is not None:
                    return data["data"]["recentAcSubmissionList"]
                return None
            
            if response.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            
            return None
            
        except Exception:
            if attempt < max_retries - 1:
                time.sleep(5)
                continue
            return None
    
    return None


def fetch_contest_history(username, max_retries=3):
    """
    Fetch user's complete contest participation history.
    Returns list of contests with ratings AFTER each contest.
    """
    url = "https://leetcode.com/graphql"
    
    query = """
    query userContestRankingInfo($username: String!) {
        userContestRanking(username: $username) {
            rating
            globalRanking
            attendedContestsCount
        }
        userContestRankingHistory(username: $username) {
            attended
            rating
            ranking
            contest {
                title
                startTime
            }
        }
    }
    """
    
    for attempt in range(max_retries):
        try:
            response = requests.post(
                url,
                json={"query": query, "variables": {"username": username}},
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get("errors"):
                    return None, None
                
                current_rating = None
                history = []
                
                if data.get("data"):
                    # Current rating
                    if data["data"].get("userContestRanking"):
                        current_rating = data["data"]["userContestRanking"].get("rating")
                        if current_rating:
                            current_rating = int(round(current_rating))
                    
                    # Contest history
                    if data["data"].get("userContestRankingHistory"):
                        history = data["data"]["userContestRankingHistory"]
                
                return current_rating, history
            
            if response.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            
            return None, None
            
        except Exception:
            if attempt < max_retries - 1:
                time.sleep(5)
                continue
            return None, None
    
    return None, None


def extract_contest_number(contest_title):
    """
    Extract the contest number from contest title.
    E.g., "Weekly Contest 427" -> 427
          "Biweekly Contest 145" -> None (we only care about weekly)
    """
    if not contest_title:
        return None
    
    title_lower = contest_title.lower()
    
    # Only process Weekly Contests
    if "weekly contest" in title_lower:
        try:
            # Extract number after "Weekly Contest "
            parts = contest_title.split()
            for i, part in enumerate(parts):
                if part.lower() == "contest" and i + 1 < len(parts):
                    return int(parts[i + 1])
        except:
            pass
    
    return None


def get_rating_for_week(contest_history, week_number, current_rating):
    """
    Get the rating a user had at the END of a specific week.
    
    Logic:
    1. Find the Weekly Contest for this week (Week N -> Contest 426+N)
    2. Look for that contest in history
    3. If attended, use the rating AFTER that contest
    4. If not attended, use the most recent rating BEFORE that week
    5. If no prior contests, return 0 or starting rating
    """
    if not contest_history:
        return 0
    
    target_contest = get_contest_number_for_week(week_number)
    
    # Parse contest history into a more usable format
    # Each entry has: attended, rating (after contest), contest title, start time
    parsed_history = []
    
    for entry in contest_history:
        if not entry.get("contest"):
            continue
        
        contest_title = entry["contest"].get("title", "")
        contest_num = extract_contest_number(contest_title)
        
        if contest_num is None:
            continue  # Skip biweekly and other contests
        
        start_time = entry["contest"].get("startTime")
        attended = entry.get("attended", False)
        rating_after = entry.get("rating")
        
        if rating_after:
            rating_after = int(round(rating_after))
        
        parsed_history.append({
            "contest_num": contest_num,
            "attended": attended,
            "rating_after": rating_after,
            "start_time": start_time
        })
    
    # Sort by contest number
    parsed_history.sort(key=lambda x: x["contest_num"])
    
    # Find the rating at the end of the target week
    # We want the rating AFTER the contest that corresponds to this week
    # OR the most recent rating before this week if they didn't attend
    
    latest_rating_up_to_week = 0
    
    for entry in parsed_history:
        contest_num = entry["contest_num"]
        
        # Only consider contests up to and including this week's contest
        if contest_num > target_contest:
            break
        
        # If they attended and have a rating, update
        if entry["attended"] and entry["rating_after"]:
            latest_rating_up_to_week = entry["rating_after"]
        elif entry["rating_after"]:
            # Even if not attended, the rating field might show their rating at that time
            latest_rating_up_to_week = entry["rating_after"]
    
    return latest_rating_up_to_week


def count_problems_in_week(submissions, week_number):
    """Count unique problems solved during a specific week."""
    if not submissions:
        return 0
    
    start_date, end_date = get_week_date_range(week_number)
    
    start_ts = start_date.timestamp()
    end_ts = (end_date + timedelta(days=1)).timestamp()
    
    solved_problems = set()
    
    for sub in submissions:
        try:
            timestamp = int(sub['timestamp'])
            if start_ts <= timestamp < end_ts:
                solved_problems.add(sub['titleSlug'])
        except:
            continue
    
    return len(solved_problems)


# ============================================================================
# GOOGLE SHEETS FUNCTIONS
# ============================================================================
def connect_to_sheets():
    """Establish connection to Google Sheets"""
    scope = ['https://spreadsheets.google.com/feeds',
             'https://www.googleapis.com/auth/drive']
    
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        CONFIG['CREDENTIALS_FILE'], scope)
    
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(CONFIG['SHEET_ID'])
    worksheet = spreadsheet.worksheet(CONFIG['WORKSHEET_NAME'])
    
    return worksheet


def get_all_students(worksheet):
    """Get all students from the sheet."""
    all_values = worksheet.get_all_values()
    students = []
    
    for i in range(2, len(all_values)):
        row = all_values[i]
        if len(row) >= 3 and row[0].strip():
            register = row[0].strip()
            name = row[1].strip() if len(row) > 1 else ""
            leetcode_id = row[2].strip() if len(row) > 2 else ""
            students.append({
                'row': i + 1,
                'register': register,
                'name': name,
                'leetcode_id': leetcode_id
            })
    
    return students


# ============================================================================
# MAIN UPDATE LOGIC
# ============================================================================
def update_weekly_data():
    """Main function to update all weeks with CORRECT historical ratings."""
    print("\n" + "="*80)
    print("WEEKLY DATA UPDATE - FIXED RATING LOGIC")
    print("="*80)
    
    current_week = get_current_week_number()
    max_week = min(current_week, 11)
    
    print(f"\nCurrent Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Week 1 Start: {WEEK_1_START.strftime('%Y-%m-%d')} (December 1, 2025)")
    print(f"Current Week: {current_week}")
    print(f"Weeks to Update: 1 to {max_week}")
    
    print("\n" + "-"*80)
    print("WEEK → CONTEST MAPPING:")
    print("-"*80)
    for w in range(1, max_week + 1):
        start, end = get_week_date_range(w)
        contest = get_contest_number_for_week(w)
        problems_col, score_col = get_week_column(w)
        print(f"  Week {w}: {start.strftime('%b %d')} - {end.strftime('%b %d')} → Weekly Contest {contest} (Cols {problems_col}-{score_col})")
    
    print("\nConnecting to Google Sheets...")
    worksheet = connect_to_sheets()
    
    print("Fetching student list...")
    students = get_all_students(worksheet)
    total_students = len(students)
    print(f"Found {total_students} students")
    
    if total_students == 0:
        print("ERROR: No students found!")
        return
    
    all_updates = {}
    
    print("\n" + "-"*80)
    print("FETCHING DATA FROM LEETCODE API (With Historical Ratings)")
    print("-"*80 + "\n")
    
    for idx, student in enumerate(students, 1):
        row = student['row']
        name = student['name']
        leetcode_id = student['leetcode_id']
        
        print(f"[{idx}/{total_students}] {name} ({leetcode_id})...", end=' ', flush=True)
        
        if not leetcode_id:
            print("SKIP (no LeetCode ID)")
            continue
        
        # Clean up leetcode_id (remove URLs, spaces, etc.)
        clean_id = leetcode_id.strip()
        if "leetcode.com" in clean_id:
            # Extract username from URL
            parts = clean_id.rstrip('/').split('/')
            clean_id = parts[-1] if parts else leetcode_id
        if ' ' in clean_id or ',' in clean_id:
            # Invalid ID with spaces
            print("INVALID ID FORMAT")
            continue
        
        # Fetch submissions
        submissions = fetch_leetcode_submissions(clean_id)
        
        if submissions is None:
            print("INVALID USER")
            continue
        
        # Fetch contest history (this gives us historical ratings)
        current_rating, contest_history = fetch_contest_history(clean_id)
        
        # Calculate data for each week
        week_data = []
        for week in range(1, max_week + 1):
            problems = count_problems_in_week(submissions, week)
            rating = get_rating_for_week(contest_history, week, current_rating)
            week_data.append(f"W{week}:{problems}|R{rating}")
        
        # Show current rating vs historical
        if current_rating:
            print(f"Current:{current_rating} | " + " ".join(week_data))
        else:
            print(f"No rating | " + " ".join(week_data))
        
        # Store updates
        if row not in all_updates:
            all_updates[row] = {}
        
        for week in range(1, max_week + 1):
            problems_col, score_col = get_week_column(week)
            problems = count_problems_in_week(submissions, week)
            rating = get_rating_for_week(contest_history, week, current_rating)
            
            all_updates[row][problems_col] = problems
            all_updates[row][score_col] = rating
        
        time.sleep(CONFIG['RATE_LIMIT_DELAY'])
    
    # Batch update to Google Sheets
    print("\n" + "-"*80)
    print("UPDATING GOOGLE SHEETS (Batch Mode)")
    print("-"*80)
    
    if not all_updates:
        print("No updates to perform!")
        return
    
    batch_data = []
    
    for row, cols in all_updates.items():
        for col, value in cols.items():
            cell_addr = gspread.utils.rowcol_to_a1(row, col)
            batch_data.append({
                'range': cell_addr,
                'values': [[value]]
            })
    
    batch_size = CONFIG['BATCH_SIZE']
    total_batches = (len(batch_data) + batch_size - 1) // batch_size
    
    print(f"Total cells to update: {len(batch_data)}")
    print(f"Batch size: {batch_size}")
    print(f"Total batches: {total_batches}")
    
    for i in range(0, len(batch_data), batch_size):
        batch_num = (i // batch_size) + 1
        batch = batch_data[i:i + batch_size]
        
        print(f"\nUpdating batch {batch_num}/{total_batches} ({len(batch)} cells)...", end=' ', flush=True)
        
        try:
            worksheet.batch_update(batch, value_input_option='RAW')
            print("✓ Done")
        except Exception as e:
            print(f"✗ Error: {e}")
            time.sleep(60)
            try:
                worksheet.batch_update(batch, value_input_option='RAW')
                print("  ✓ Retry successful")
            except Exception as e2:
                print(f"  ✗ Retry failed: {e2}")
        
        if batch_num < total_batches:
            time.sleep(2)
    
    print("\n" + "="*80)
    print("UPDATE COMPLETE WITH HISTORICAL RATINGS!")
    print("="*80)
    
    print(f"\nSummary:")
    print(f"  Students processed: {len(all_updates)}")
    print(f"  Weeks updated: 1 to {max_week}")
    print(f"  Total cells updated: {len(batch_data)}")
    print(f"\nRating Logic Applied:")
    print(f"  - Each week shows rating AFTER that week's contest")
    print(f"  - Week 1 → Contest {WEEK_1_CONTEST}, Week 2 → Contest {WEEK_1_CONTEST+1}, etc.")
    print(f"  - If student didn't attend, previous rating is carried forward")


if __name__ == "__main__":
    try:
        update_weekly_data()
    except KeyboardInterrupt:
        print("\n\nUpdate interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
