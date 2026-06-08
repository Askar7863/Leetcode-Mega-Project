"""
Weekly Update Script for "new" Sheet - CORRECTED VERSION
=========================================================
Updates problems solved and HISTORICAL LeetCode ratings for each week.

IMPORTANT CORRECTION:
- Each week now uses the rating AFTER the corresponding weekly contest
- NOT the latest/current rating

Week to Contest Mapping (Week 1 = December 1st week):
- Week 1 → Contest 478 (Nov 30, 2025) - rating after this contest
- Week 2 → Contest 479 (Dec 7, 2025)
- Week 3 → Contest 480 (Dec 14, 2025)
- Week 4 → Contest 481 (Dec 21, 2025)
- Week 5 → Contest 482 (Dec 28, 2025)
- Week 6 → Contest 483 (Jan 4, 2026)
- Week 7 → Contest 484 (Jan 11, 2026)
- Week 8 → Contest 485 (Jan 18, 2026)
- Week 9 → Contest 486 (Jan 25, 2026)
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

# Week 1 corresponds to Weekly Contest 478
# Contest 478 was on November 30, 2025 (just before Dec 1st week)
WEEK_1_CONTEST = 478

# ============================================================================
# WEEK/CONTEST MAPPING
# ============================================================================
def get_week_date_range(week_number):
    """Get the start and end dates for a given week number."""
    start_date = WEEK_1_START + timedelta(weeks=week_number - 1)
    end_date = start_date + timedelta(days=6)
    return start_date, end_date


def get_contest_for_week(week_number):
    """
    Get the weekly contest number for a given week.
    Week 1 → Contest 478, Week 2 → Contest 479, etc.
    """
    return WEEK_1_CONTEST + (week_number - 1)


def get_current_week_number():
    """Get the current week number based on today's date."""
    today = datetime.now()
    days_since_week1 = (today - WEEK_1_START).days
    current_week = (days_since_week1 // 7) + 1
    return max(1, current_week)


def get_week_column(week_number):
    """
    Get the column indices for a given week.
    Week 1 → Columns 4 (problems) and 5 (score)
    Week 2 → Columns 6 (problems) and 7 (score)
    """
    problems_col = 4 + (week_number - 1) * 2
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
            
        except:
            if attempt < max_retries - 1:
                time.sleep(5)
            continue
    return None


def fetch_contest_history(username, max_retries=3):
    """
    Fetch user's complete contest participation history.
    Returns dict mapping contest number → rating after that contest.
    """
    url = "https://leetcode.com/graphql"
    
    query = """
    query userContestRankingInfo($username: String!) {
        userContestRanking(username: $username) {
            rating
        }
        userContestRankingHistory(username: $username) {
            attended
            rating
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
                result = {
                    'current_rating': 0,
                    'contest_ratings': {},  # contest_number → rating after contest
                    'contest_dates': {}     # contest_number → date
                }
                
                # Current rating
                ranking_info = data.get("data", {}).get("userContestRanking")
                if ranking_info and ranking_info.get("rating"):
                    result['current_rating'] = int(round(ranking_info["rating"]))
                
                # Contest history
                history = data.get("data", {}).get("userContestRankingHistory", [])
                
                if history:
                    for entry in history:
                        if entry.get("attended"):
                            contest = entry.get("contest", {})
                            title = contest.get("title", "")
                            rating = entry.get("rating")
                            start_time = contest.get("startTime")
                            
                            # Extract weekly contest number
                            if "Weekly Contest" in title and rating:
                                try:
                                    contest_num = int(title.split()[-1])
                                    result['contest_ratings'][contest_num] = int(round(rating))
                                    if start_time:
                                        result['contest_dates'][contest_num] = datetime.fromtimestamp(start_time)
                                except:
                                    pass
                            
                            # Also track biweekly contests (might be useful)
                            elif "Biweekly Contest" in title and rating:
                                try:
                                    contest_num = int(title.split()[-1])
                                    # Store with negative number to differentiate
                                    result['contest_ratings'][-contest_num] = int(round(rating))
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
    """
    Get the rating for a specific week based on contest history.
    
    Logic:
    1. Find the contest number for this week (Week N → Contest 477+N)
    2. If user attended that contest, use that rating
    3. If not, find the most recent past contest they attended and use that rating
    4. If no past contest found, return 0 (user never participated before this week)
    
    IMPORTANT: Never use a future rating for a past week!
    """
    if not contest_history or not contest_history.get('contest_ratings'):
        return 0
    
    target_contest = get_contest_for_week(week_number)
    contest_ratings = contest_history['contest_ratings']
    
    # Get all weekly contest numbers (positive numbers only)
    weekly_contests = sorted([c for c in contest_ratings.keys() if c > 0])
    
    if not weekly_contests:
        return 0
    
    # Find rating for this week
    # Priority 1: If attended this week's contest, use that rating
    if target_contest in contest_ratings:
        return contest_ratings[target_contest]
    
    # Priority 2: Find the most recent contest BEFORE or AT the target contest
    # (carry forward the most recent past rating)
    past_contests = [c for c in weekly_contests if c <= target_contest]
    
    if past_contests:
        most_recent = max(past_contests)
        return contest_ratings[most_recent]
    
    # Priority 3: No past contest found - user had no rating before this week
    return 0


def count_problems_in_week(submissions, week_number):
    """Count unique problems solved during a specific week (legacy function)."""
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
    print("WEEKLY DATA UPDATE - CORRECTED VERSION")
    print("Using HISTORICAL ratings per week (not latest rating)")
    print("="*80)
    
    # Calculate weeks to update
    current_week = get_current_week_number()
    max_week = min(current_week, 11)  # Sheet has 11 weeks
    
    print(f"\nCurrent Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Week 1 Start: {WEEK_1_START.strftime('%Y-%m-%d')} (December 1, 2025)")
    print(f"Current Week: {current_week}")
    print(f"Weeks to Update: 1 to {max_week}")
    
    # Show week → contest mapping
    print("\n" + "-"*80)
    print("WEEK → CONTEST MAPPING:")
    print("-"*80)
    for w in range(1, max_week + 1):
        start, end = get_week_date_range(w)
        contest = get_contest_for_week(w)
        problems_col, score_col = get_week_column(w)
        print(f"  Week {w}: {start.strftime('%b %d')} - {end.strftime('%b %d, %Y')} → "
              f"Contest #{contest} (Cols {problems_col}-{score_col})")
    
    # Connect to sheet
    print("\n" + "-"*80)
    print("Connecting to Google Sheets...")
    worksheet = connect_to_sheets()
    
    # Get all students
    print("Fetching student list...")
    students = get_all_students(worksheet)
    total_students = len(students)
    print(f"Found {total_students} students")
    
    if total_students == 0:
        print("ERROR: No students found!")
        return
    
    # Prepare batch update data
    all_updates = {}
    
    print("\n" + "-"*80)
    print("FETCHING DATA FROM LEETCODE API")
    print("(Problems solved per week + Historical rating per contest)")
    print("-"*80 + "\n")
    
    # Process each student
    for idx, student in enumerate(students, 1):
        row = student['row']
        name = student['name']
        leetcode_id = student['leetcode_id']
        
        print(f"[{idx}/{total_students}] {name} ({leetcode_id})...", end=' ', flush=True)
        
        if not leetcode_id:
            print("SKIP (no LeetCode ID)")
            continue
        
        # Check for invalid LeetCode ID format (URLs, etc.)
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
        
        # Fetch contest history (for historical ratings)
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
        
        # Current rating for reference
        current_rating = contest_history.get('current_rating', 0) if contest_history else 0
        
        print(f"Current:{current_rating} | {' '.join(week_info)}")
        
        # Store updates for this student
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
        
        # Rate limiting
        time.sleep(CONFIG['RATE_LIMIT_DELAY'])
    
    # Batch update to Google Sheets
    print("\n" + "-"*80)
    print("UPDATING GOOGLE SHEETS (Batch Mode)")
    print("-"*80)
    
    if not all_updates:
        print("No updates to perform!")
        return
    
    # Convert to batch update format
    batch_data = []
    
    for row, cols in all_updates.items():
        for col, value in cols.items():
            cell_addr = gspread.utils.rowcol_to_a1(row, col)
            batch_data.append({
                'range': cell_addr,
                'values': [[value]]
            })
    
    # Split into batches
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
    print("UPDATE COMPLETE!")
    print("="*80)
    print(f"\nSummary:")
    print(f"  Students processed: {len(all_updates)}")
    print(f"  Weeks updated: 1 to {max_week}")
    print(f"  Total cells updated: {len(batch_data)}")
    print(f"\nRATING LOGIC USED:")
    print(f"  - Each week uses the rating AFTER that week's contest")
    print(f"  - Week 1 → Contest 478 rating")
    print(f"  - Week 2 → Contest 479 rating")
    print(f"  - If student didn't attend, carry forward most recent past rating")
    print(f"  - Never uses future ratings for past weeks")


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
