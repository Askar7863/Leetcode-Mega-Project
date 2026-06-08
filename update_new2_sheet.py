"""
Weekly Update Script for "new2" Sheet
======================================
Updates problems solved and HISTORICAL LeetCode ratings for each week.

Structure of "new2" sheet:
- Row 1: Week headers (WEEK 1, WEEK 2, ...) at columns 3, 5, 7...
- Row 2: Sub-headers (Name, LeetCode ID, then Problems/Score pairs)
- Row 3+: Student data (335 students)

Week to Contest Mapping (Week 1 = December 1st week):
- Week 1 → Contest 478
- Week 2 → Contest 479
- etc.
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import requests
from datetime import datetime, timedelta
import time
import sys

# ============================================================================
# CONFIGURATION
# ============================================================================
CONFIG = {
    'SHEET_ID': '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg',
    'WORKSHEET_NAME': 'new2',
    'CREDENTIALS_FILE': 'mega-project-leetcode-0f998809114f.json',
    'RATE_LIMIT_DELAY': 1.2,
    'MAX_RETRIES': 3,
    'BATCH_SIZE': 40,
}

WEEK_1_START = datetime(2025, 12, 1)
WEEK_1_CONTEST = 478

# ============================================================================
# WEEK/CONTEST MAPPING
# ============================================================================
def get_week_date_range(week_number):
    start_date = WEEK_1_START + timedelta(weeks=week_number - 1)
    end_date = start_date + timedelta(days=6)
    return start_date, end_date

def get_contest_for_week(week_number):
    return WEEK_1_CONTEST + (week_number - 1)

def get_current_week_number():
    today = datetime.now()
    days_since_week1 = (today - WEEK_1_START).days
    return max(1, (days_since_week1 // 7) + 1)

def get_week_column(week_number):
    """
    For new2 sheet:
    Week 1 → Columns 3 (problems) and 4 (score)
    Week 2 → Columns 5 (problems) and 6 (score)
    """
    problems_col = 3 + (week_number - 1) * 2
    score_col = problems_col + 1
    return problems_col, score_col

# ============================================================================
# LEETCODE API FUNCTIONS
# ============================================================================
def fetch_submission_calendar(username, max_retries=3):
    """
    Fetch submission calendar which shows submission counts per day.
    This API returns ALL historical data, unlike recentAcSubmissionList.
    Returns dict with {timestamp: count} for each active day.
    """
    import json as json_module
    url = "https://leetcode.com/graphql"
    query = """
    query userProfileCalendar($username: String!, $year: Int) {
        matchedUser(username: $username) {
            userCalendar(year: $year) {
                submissionCalendar
            }
        }
    }
    """
    all_submissions = {}
    # Fetch for 2025 and 2026
    for year in [2025, 2026]:
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    url,
                    json={"query": query, "variables": {"username": username, "year": year}},
                    headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
                    timeout=30
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("data") and data["data"].get("matchedUser"):
                        calendar = data["data"]["matchedUser"].get("userCalendar", {})
                        if calendar and calendar.get("submissionCalendar"):
                            sub_cal = json_module.loads(calendar["submissionCalendar"])
                            all_submissions.update(sub_cal)
                    break
                if response.status_code == 429:
                    time.sleep(10 * (attempt + 1))
                    continue
            except:
                if attempt < max_retries - 1:
                    time.sleep(5)
                continue
    return all_submissions if all_submissions else None

def fetch_leetcode_submissions(username, max_retries=3):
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
                headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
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
        except:
            if attempt < max_retries - 1:
                time.sleep(5)
            continue
    return None

def fetch_contest_history(username, max_retries=3):
    url = "https://leetcode.com/graphql"
    query = """
    query userContestRankingInfo($username: String!) {
        userContestRanking(username: $username) { rating }
        userContestRankingHistory(username: $username) {
            attended
            rating
            contest { title startTime }
        }
    }
    """
    for attempt in range(max_retries):
        try:
            response = requests.post(
                url,
                json={"query": query, "variables": {"username": username}},
                headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                result = {'current_rating': 0, 'contest_ratings': {}}
                ranking_info = data.get("data", {}).get("userContestRanking")
                if ranking_info and ranking_info.get("rating"):
                    result['current_rating'] = int(round(ranking_info["rating"]))
                history = data.get("data", {}).get("userContestRankingHistory", [])
                if history:
                    for entry in history:
                        if entry.get("attended"):
                            contest = entry.get("contest", {})
                            title = contest.get("title", "")
                            rating = entry.get("rating")
                            if "Weekly Contest" in title and rating:
                                try:
                                    contest_num = int(title.split()[-1])
                                    result['contest_ratings'][contest_num] = int(round(rating))
                                except:
                                    pass
                return result
            if response.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            return None
        except:
            if attempt < max_retries - 1:
                time.sleep(5)
            continue
    return None

def get_rating_for_week(contest_history, week_number):
    if not contest_history or not contest_history.get('contest_ratings'):
        return 0
    target_contest = get_contest_for_week(week_number)
    contest_ratings = contest_history['contest_ratings']
    weekly_contests = sorted([c for c in contest_ratings.keys() if c > 0])
    if not weekly_contests:
        return 0
    if target_contest in contest_ratings:
        return contest_ratings[target_contest]
    past_contests = [c for c in weekly_contests if c <= target_contest]
    if past_contests:
        return contest_ratings[max(past_contests)]
    return 0

def count_problems_in_week_from_calendar(submission_calendar, week_number):
    """
    Count problems from submission calendar (more accurate for historical data).
    submission_calendar: dict with {timestamp_str: count}
    """
    if not submission_calendar:
        return 0
    start_date, end_date = get_week_date_range(week_number)
    total_count = 0
    for ts_str, count in submission_calendar.items():
        try:
            dt = datetime.fromtimestamp(int(ts_str))
            if start_date <= dt <= end_date:
                total_count += count
        except:
            continue
    return total_count

def count_problems_in_week(submissions, week_number):
    """Legacy function using recentAcSubmissionList - kept for compatibility"""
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
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(CONFIG['CREDENTIALS_FILE'], scope)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(CONFIG['SHEET_ID'])
    return spreadsheet.worksheet(CONFIG['WORKSHEET_NAME'])

def get_all_students(worksheet):
    """Get all students from new2 sheet (Name in col 1, LeetCode ID in col 2)"""
    all_values = worksheet.get_all_values()
    students = []
    # Data starts from row 3 (index 2)
    for i in range(2, len(all_values)):
        row = all_values[i]
        if len(row) >= 2 and row[0].strip():
            name = row[0].strip()
            leetcode_id = row[1].strip() if len(row) > 1 else ""
            students.append({
                'row': i + 1,
                'name': name,
                'leetcode_id': leetcode_id
            })
    return students

# ============================================================================
# MAIN UPDATE LOGIC
# ============================================================================
def update_weekly_data():
    print("\n" + "="*80)
    print("WEEKLY DATA UPDATE FOR 'new2' SHEET")
    print("Using HISTORICAL ratings per week (not latest rating)")
    print("="*80)
    
    current_week = get_current_week_number()
    # new2 has 11 weeks (columns 3-24 = 22 cols / 2 = 11 weeks)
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
        contest = get_contest_for_week(w)
        problems_col, score_col = get_week_column(w)
        print(f"  Week {w}: {start.strftime('%b %d')} - {end.strftime('%b %d, %Y')} → "
              f"Contest #{contest} (Cols {problems_col}-{score_col})")
    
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
    print("FETCHING DATA FROM LEETCODE API")
    print("-"*80 + "\n")
    
    for idx, student in enumerate(students, 1):
        row = student['row']
        name = student['name']
        leetcode_id = student['leetcode_id']
        
        print(f"[{idx}/{total_students}] {name} ({leetcode_id})...", end=' ', flush=True)
        
        if not leetcode_id:
            print("SKIP (no LeetCode ID)")
            continue
        
        # Check for invalid LeetCode ID format
        if 'leetcode.com' in leetcode_id or ' ' in leetcode_id or '/' in leetcode_id:
            print("SKIP (invalid ID format)")
            continue
        
        # Use submission calendar API for accurate historical data
        submission_calendar = fetch_submission_calendar(leetcode_id)
        
        if submission_calendar is None:
            # Fallback: try legacy API
            submissions = fetch_leetcode_submissions(leetcode_id)
            if submissions is None:
                print("INVALID USER")
                continue
            use_calendar = False
        else:
            use_calendar = True
        
        contest_history = fetch_contest_history(leetcode_id)
        
        # Build week-by-week data
        week_info = []
        for week in range(1, max_week + 1):
            if use_calendar:
                problems = count_problems_in_week_from_calendar(submission_calendar, week)
            else:
                problems = count_problems_in_week(submissions, week)
            rating = get_rating_for_week(contest_history, week)
            week_info.append(f"W{week}:{problems}p/{rating}r")
        
        current_rating = contest_history.get('current_rating', 0) if contest_history else 0
        print(f"Current:{current_rating} | {' '.join(week_info[:5])}...")
        
        if row not in all_updates:
            all_updates[row] = {}
        
        for week in range(1, max_week + 1):
            problems_col, score_col = get_week_column(week)
            if use_calendar:
                problems = count_problems_in_week_from_calendar(submission_calendar, week)
            else:
                problems = count_problems_in_week(submissions, week)
            rating = get_rating_for_week(contest_history, week)
            all_updates[row][problems_col] = problems
            all_updates[row][score_col] = rating
        
        time.sleep(CONFIG['RATE_LIMIT_DELAY'])
    
    # Batch update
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
            batch_data.append({'range': cell_addr, 'values': [[value]]})
    
    batch_size = CONFIG['BATCH_SIZE']
    total_batches = (len(batch_data) + batch_size - 1) // batch_size
    
    print(f"Total cells to update: {len(batch_data)}")
    print(f"Batch size: {batch_size}")
    print(f"Total batches: {total_batches}")
    
    for i in range(0, len(batch_data), batch_size):
        batch_num = (i // batch_size) + 1
        batch = batch_data[i:i + batch_size]
        
        print(f"\nBatch {batch_num}/{total_batches} ({len(batch)} cells)...", end=' ', flush=True)
        
        for attempt in range(3):
            try:
                worksheet.batch_update(batch, value_input_option='RAW')
                print("✓")
                break
            except Exception as e:
                if attempt < 2:
                    print(f"retry...", end=' ')
                    time.sleep(15)
                else:
                    print(f"✗ Error: {e}")
        
        time.sleep(2)
    
    print("\n" + "="*80)
    print("UPDATE COMPLETE!")
    print("="*80)
    print(f"\nSummary:")
    print(f"  Students processed: {len(all_updates)}")
    print(f"  Weeks updated: 1 to {max_week}")
    print(f"  Total cells updated: {len(batch_data)}")

if __name__ == "__main__":
    try:
        update_weekly_data()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
