"""
Weekly Update Script for "new" Sheet
=====================================
Updates problems solved and LeetCode ratings for each week.

Sheet Structure:
- Row 1: Week headers (WEEK 1, WEEK 2, ... at columns 4, 6, 8, ...)
- Row 2: Sub-headers (Register, Name, LeetCode ID, then Problems/Score pairs)
- Row 3+: Student data

Week Mapping (Week 1 = December 1st week, 2025):
- Week 1: Dec 1-7, 2025
- Week 2: Dec 8-14, 2025
- Week 3: Dec 15-21, 2025
- Week 4: Dec 22-28, 2025
- Week 5: Dec 29 - Jan 4, 2026
- Week 6: Jan 5-11, 2026
- Week 7: Jan 12-18, 2026
- Week 8: Jan 19-25, 2026
- Week 9: Jan 26 - Feb 1, 2026 (Current week as of Jan 29, 2026)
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
    'RATE_LIMIT_DELAY': 1.0,  # Seconds between API calls
    'MAX_RETRIES': 3,
    'BATCH_SIZE': 50,  # Rows per batch update
}

# Week 1 starts on December 1, 2025 (Monday of that week)
WEEK_1_START = datetime(2025, 12, 1)  # December 1, 2025

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================
def get_week_date_range(week_number):
    """
    Get the start and end dates for a given week number.
    Week 1 starts December 1, 2025.
    """
    # Calculate start date of the week
    start_date = WEEK_1_START + timedelta(weeks=week_number - 1)
    end_date = start_date + timedelta(days=6)
    return start_date, end_date


def get_current_week_number():
    """
    Get the current week number based on today's date.
    """
    today = datetime.now()
    days_since_week1 = (today - WEEK_1_START).days
    current_week = (days_since_week1 // 7) + 1
    return max(1, current_week)


def get_week_column(week_number):
    """
    Get the column indices for a given week.
    Week 1 -> Columns 4 (problems) and 5 (score)
    Week 2 -> Columns 6 (problems) and 7 (score)
    etc.
    """
    problems_col = 4 + (week_number - 1) * 2  # 4, 6, 8, 10...
    score_col = problems_col + 1              # 5, 7, 9, 11...
    return problems_col, score_col


# ============================================================================
# LEETCODE API FUNCTIONS
# ============================================================================
def fetch_leetcode_submissions(username, max_retries=3):
    """
    Fetch recent accepted submissions from LeetCode GraphQL API.
    Returns list of submissions with timestamps.
    """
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
                    return None  # Invalid user
                if data.get("data") and data["data"].get("recentAcSubmissionList") is not None:
                    return data["data"]["recentAcSubmissionList"]
                return None
            
            if response.status_code == 429:  # Rate limited
                wait_time = 10 * (attempt + 1)
                print(f"    Rate limited, waiting {wait_time}s...")
                time.sleep(wait_time)
                continue
            
            return None
            
        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                time.sleep(5)
                continue
            return None
        except requests.exceptions.ConnectionError:
            if attempt < max_retries - 1:
                time.sleep(10)
                continue
            return None
        except Exception as e:
            return None
    
    return None


def fetch_leetcode_rating(username, max_retries=3):
    """
    Fetch user's LeetCode contest rating.
    """
    url = "https://leetcode.com/graphql"
    
    query = """
    query userContestRankingInfo($username: String!) {
        userContestRanking(username: $username) {
            rating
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
                if data.get("data") and data["data"].get("userContestRanking"):
                    rating = data["data"]["userContestRanking"].get("rating")
                    if rating is not None:
                        return int(round(rating))
                return 0  # No rating or never participated
            
            if response.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            
            return 0
            
        except:
            if attempt < max_retries - 1:
                time.sleep(5)
                continue
            return 0
    
    return 0


def count_problems_in_week(submissions, week_number):
    """
    Count unique problems solved during a specific week.
    """
    if not submissions:
        return 0
    
    start_date, end_date = get_week_date_range(week_number)
    
    # Convert to timestamps for comparison
    start_ts = start_date.timestamp()
    end_ts = (end_date + timedelta(days=1)).timestamp()  # Include full end day
    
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
    """
    Get all students from the sheet.
    Returns list of (row_index, register, name, leetcode_id)
    """
    all_values = worksheet.get_all_values()
    students = []
    
    # Data starts from row 3 (index 2)
    for i in range(2, len(all_values)):
        row = all_values[i]
        if len(row) >= 3 and row[0].strip():  # Has register number
            register = row[0].strip()
            name = row[1].strip() if len(row) > 1 else ""
            leetcode_id = row[2].strip() if len(row) > 2 else ""
            students.append({
                'row': i + 1,  # 1-indexed for Google Sheets
                'register': register,
                'name': name,
                'leetcode_id': leetcode_id
            })
    
    return students


# ============================================================================
# MAIN UPDATE LOGIC
# ============================================================================
def update_weekly_data():
    """
    Main function to update all weeks from Week 1 to current week.
    """
    print("\n" + "="*80)
    print("WEEKLY DATA UPDATE FOR 'new' SHEET")
    print("="*80)
    
    # Calculate weeks to update
    current_week = get_current_week_number()
    max_week = min(current_week, 11)  # Sheet only has 11 weeks
    
    print(f"\nCurrent Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Week 1 Start: {WEEK_1_START.strftime('%Y-%m-%d')} (December 1, 2025)")
    print(f"Current Week: {current_week}")
    print(f"Weeks to Update: 1 to {max_week}")
    
    # Show week date ranges
    print("\nWeek Date Ranges:")
    for w in range(1, max_week + 1):
        start, end = get_week_date_range(w)
        problems_col, score_col = get_week_column(w)
        print(f"  Week {w}: {start.strftime('%b %d')} - {end.strftime('%b %d, %Y')} (Cols {problems_col}-{score_col})")
    
    # Connect to sheet
    print("\nConnecting to Google Sheets...")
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
    # Structure: {row: {col: value}}
    all_updates = {}
    
    print("\n" + "-"*80)
    print("FETCHING DATA FROM LEETCODE API")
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
        
        # Fetch submissions
        submissions = fetch_leetcode_submissions(leetcode_id)
        
        if submissions is None:
            print("INVALID USER")
            continue
        
        # Fetch current rating (same for all weeks - it's the current rating)
        rating = fetch_leetcode_rating(leetcode_id)
        
        # Calculate problems for each week
        week_data = []
        for week in range(1, max_week + 1):
            problems = count_problems_in_week(submissions, week)
            week_data.append(f"W{week}:{problems}")
        
        print(f"Rating:{rating} | {' '.join(week_data)}")
        
        # Store updates for this student
        if row not in all_updates:
            all_updates[row] = {}
        
        for week in range(1, max_week + 1):
            problems_col, score_col = get_week_column(week)
            problems = count_problems_in_week(submissions, week)
            
            all_updates[row][problems_col] = problems
            all_updates[row][score_col] = rating  # Current rating for all weeks
        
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
    # Using gspread's batch_update for efficiency
    batch_data = []
    
    for row, cols in all_updates.items():
        for col, value in cols.items():
            # gspread uses A1 notation
            cell_addr = gspread.utils.rowcol_to_a1(row, col)
            batch_data.append({
                'range': cell_addr,
                'values': [[value]]
            })
    
    # Split into batches to avoid API limits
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
            # Retry after delay
            time.sleep(60)
            try:
                worksheet.batch_update(batch, value_input_option='RAW')
                print("  ✓ Retry successful")
            except Exception as e2:
                print(f"  ✗ Retry failed: {e2}")
        
        # Rate limiting between batches
        if batch_num < total_batches:
            time.sleep(2)
    
    print("\n" + "="*80)
    print("UPDATE COMPLETE!")
    print("="*80)
    
    # Summary
    print(f"\nSummary:")
    print(f"  Students processed: {len(all_updates)}")
    print(f"  Weeks updated: 1 to {max_week}")
    print(f"  Total cells updated: {len(batch_data)}")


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
