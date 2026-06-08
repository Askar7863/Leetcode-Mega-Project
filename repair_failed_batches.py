"""
Repair Script - Fix Failed Batches
===================================
Re-updates only the students that were affected by network failures
in batches 8, 11, and 12 (approximately rows 22-38).
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import requests
from datetime import datetime, timedelta
import time

# ============================================================================
# CONFIGURATION
# ============================================================================
CONFIG = {
    'SHEET_ID': '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg',
    'WORKSHEET_NAME': 'new',
    'CREDENTIALS_FILE': 'mega-project-leetcode-0f998809114f.json',
    'RATE_LIMIT_DELAY': 1.5,
}

WEEK_1_START = datetime(2025, 12, 1)
WEEK_1_CONTEST = 478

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
    problems_col = 4 + (week_number - 1) * 2
    score_col = problems_col + 1
    return problems_col, score_col

def fetch_leetcode_submissions(username):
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
    except:
        return None

def fetch_contest_history(username):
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
        return None
    except:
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

def count_problems_in_week(submissions, week_number):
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

def connect_to_sheets():
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(CONFIG['CREDENTIALS_FILE'], scope)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(CONFIG['SHEET_ID'])
    return spreadsheet.worksheet(CONFIG['WORKSHEET_NAME'])

def repair_failed_batches():
    print("\n" + "="*60)
    print("REPAIR SCRIPT - Fixing Failed Batches")
    print("="*60)
    
    # Failed batches were 8, 11, 12
    # Each batch = 50 cells, each student = 18 cells (9 weeks * 2 cols)
    # Batch 8: cells 351-400 → students around row 22-24
    # Batch 11: cells 501-550 → students around row 30-32
    # Batch 12: cells 551-600 → students around row 33-35
    # To be safe, we'll repair rows 20-40 (students 18-38)
    
    REPAIR_START_ROW = 20
    REPAIR_END_ROW = 40
    
    print(f"\nRepairing rows {REPAIR_START_ROW} to {REPAIR_END_ROW}")
    
    worksheet = connect_to_sheets()
    all_values = worksheet.get_all_values()
    
    max_week = min(get_current_week_number(), 11)
    
    # Get students in repair range
    students_to_repair = []
    for i in range(REPAIR_START_ROW - 1, min(REPAIR_END_ROW, len(all_values))):
        row = all_values[i]
        if len(row) >= 3 and row[0].strip():
            leetcode_id = row[2].strip() if len(row) > 2 else ""
            if leetcode_id and 'leetcode.com' not in leetcode_id and ' ' not in leetcode_id and '/' not in leetcode_id:
                students_to_repair.append({
                    'row': i + 1,
                    'name': row[1].strip(),
                    'leetcode_id': leetcode_id
                })
    
    print(f"Found {len(students_to_repair)} students to repair\n")
    
    all_updates = {}
    
    for idx, student in enumerate(students_to_repair, 1):
        row = student['row']
        name = student['name']
        leetcode_id = student['leetcode_id']
        
        print(f"[{idx}/{len(students_to_repair)}] {name} ({leetcode_id})...", end=' ', flush=True)
        
        submissions = fetch_leetcode_submissions(leetcode_id)
        if submissions is None:
            print("SKIP")
            continue
        
        contest_history = fetch_contest_history(leetcode_id)
        
        if row not in all_updates:
            all_updates[row] = {}
        
        for week in range(1, max_week + 1):
            problems_col, score_col = get_week_column(week)
            problems = count_problems_in_week(submissions, week)
            rating = get_rating_for_week(contest_history, week)
            all_updates[row][problems_col] = problems
            all_updates[row][score_col] = rating
        
        current = contest_history.get('current_rating', 0) if contest_history else 0
        print(f"✓ Current:{current}")
        
        time.sleep(CONFIG['RATE_LIMIT_DELAY'])
    
    # Update sheet
    print("\n" + "-"*60)
    print("Updating Google Sheets...")
    
    batch_data = []
    for row, cols in all_updates.items():
        for col, value in cols.items():
            cell_addr = gspread.utils.rowcol_to_a1(row, col)
            batch_data.append({'range': cell_addr, 'values': [[value]]})
    
    print(f"Cells to update: {len(batch_data)}")
    
    # Update in smaller batches with longer delays
    batch_size = 30
    for i in range(0, len(batch_data), batch_size):
        batch = batch_data[i:i + batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (len(batch_data) + batch_size - 1) // batch_size
        
        print(f"Batch {batch_num}/{total_batches}...", end=' ', flush=True)
        
        for attempt in range(3):
            try:
                worksheet.batch_update(batch, value_input_option='RAW')
                print("✓")
                break
            except Exception as e:
                if attempt < 2:
                    print(f"retry...", end=' ')
                    time.sleep(10)
                else:
                    print(f"✗ Failed: {e}")
        
        time.sleep(3)  # Longer delay between batches
    
    print("\n" + "="*60)
    print("REPAIR COMPLETE!")
    print("="*60)

if __name__ == "__main__":
    repair_failed_batches()
