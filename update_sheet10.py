"""
Update Sheet10 with 9 weeks of problem counts
Structure: Col A = LeetCode ID, Col B = Name, Col C onwards = Week data
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import requests
import time
from datetime import datetime, timedelta

# ============== CONFIGURATION ==============
SHEET_ID = '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg'
WORKSHEET_NAME = 'Sheet10'
CREDENTIALS_FILE = 'mega-project-leetcode-0f998809114f.json'

# Week 1 starts December 1, 2025
WEEK1_START = datetime(2025, 12, 1)
TOTAL_WEEKS = 9

# ============== API FUNCTIONS ==============

def fetch_submission_calendar(username):
    """Fetch submission calendar for 2025 and 2026 - gives complete historical data"""
    url = "https://leetcode.com/graphql"
    all_submissions = {}
    
    for year in [2025, 2026]:
        query = """
        query userProfileCalendar($username: String!, $year: Int) {
            matchedUser(username: $username) {
                userCalendar(year: $year) {
                    submissionCalendar
                }
            }
        }
        """
        
        try:
            response = requests.post(url, json={
                "query": query,
                "variables": {"username": username, "year": year}
            }, headers={"Content-Type": "application/json"}, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("data", {}).get("matchedUser", {}).get("userCalendar", {}).get("submissionCalendar"):
                    import json
                    calendar_str = data["data"]["matchedUser"]["userCalendar"]["submissionCalendar"]
                    calendar = json.loads(calendar_str)
                    all_submissions.update(calendar)
        except:
            pass
    
    return all_submissions

def count_problems_in_week_from_calendar(calendar, week_num):
    """Count problems solved in a specific week using calendar data"""
    week_start = WEEK1_START + timedelta(weeks=week_num - 1)
    week_end = week_start + timedelta(days=7)
    
    total = 0
    current = week_start
    while current < week_end:
        timestamp = str(int(current.timestamp()))
        if timestamp in calendar:
            total += calendar[timestamp]
        current += timedelta(days=1)
    
    return total

def fetch_recent_submissions(username):
    """Fallback: Fetch recent submissions (limited to ~20)"""
    url = "https://leetcode.com/graphql"
    query = """
    query recentAcSubmissions($username: String!, $limit: Int!) {
        recentAcSubmissionList(username: $username, limit: $limit) {
            timestamp
            title
        }
    }
    """
    
    try:
        response = requests.post(url, json={
            "query": query,
            "variables": {"username": username, "limit": 100}
        }, headers={"Content-Type": "application/json"}, timeout=15)
        
        if response.status_code == 200:
            data = response.json()
            return data.get("data", {}).get("recentAcSubmissionList", [])
    except:
        pass
    return []

def count_problems_in_week_legacy(submissions, week_num):
    """Count unique problems solved in a specific week (fallback method)"""
    week_start = WEEK1_START + timedelta(weeks=week_num - 1)
    week_end = week_start + timedelta(days=7)
    
    start_ts = week_start.timestamp()
    end_ts = week_end.timestamp()
    
    problems = set()
    for sub in submissions:
        ts = int(sub.get("timestamp", 0))
        if start_ts <= ts < end_ts:
            problems.add(sub.get("title"))
    
    return len(problems)

# ============== MAIN SCRIPT ==============

def main():
    print("=" * 80)
    print("SHEET10 WEEKLY PROBLEMS UPDATE")
    print("=" * 80)
    
    # Calculate current week
    today = datetime.now()
    days_since_start = (today - WEEK1_START).days
    current_week = min((days_since_start // 7) + 1, TOTAL_WEEKS)
    
    print(f"\nCurrent Date: {today.strftime('%Y-%m-%d')}")
    print(f"Week 1 Start: {WEEK1_START.strftime('%Y-%m-%d')}")
    print(f"Current Week: {current_week}")
    print(f"Weeks to Update: 1 to {current_week}")
    
    # Week info
    print("\n" + "-" * 80)
    print("WEEK INFORMATION:")
    print("-" * 80)
    for w in range(1, current_week + 1):
        ws = WEEK1_START + timedelta(weeks=w-1)
        we = ws + timedelta(days=6)
        col = 3 + (w - 1)  # Week 1 = Col C (3), Week 2 = Col D (4), etc.
        print(f"  Week {w}: {ws.strftime('%b %d')} - {we.strftime('%b %d, %Y')} → Col {col}")
    
    # Connect to Google Sheets
    print("\n" + "-" * 80)
    print("Connecting to Google Sheets...")
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    
    spreadsheet = client.open_by_key(SHEET_ID)
    ws = spreadsheet.worksheet(WORKSHEET_NAME)
    
    # Get all data
    all_data = ws.get_all_values()
    print(f"Found {len(all_data)} rows")
    
    # First, add headers in a new row at top (shift everything down)
    # Actually, let's add week columns starting from column C
    # We'll add headers first
    
    # Prepare header row
    headers = ['LeetCode ID', 'Name']
    for w in range(1, current_week + 1):
        headers.append(f'Week {w}')
    
    # Check if first row already has headers
    first_row = all_data[0] if all_data else []
    has_headers = first_row[0] == 'LeetCode ID' if first_row else False
    
    if has_headers:
        print("Headers already exist")
        data_start_row = 2
        students = all_data[1:]
    else:
        print("Adding headers row...")
        # Insert header row at top
        ws.insert_row(headers, 1)
        time.sleep(1)
        data_start_row = 2
        students = all_data
    
    print(f"Processing {len(students)} students...")
    
    # Collect all updates
    updates = []
    
    print("\n" + "-" * 80)
    print("FETCHING DATA FROM LEETCODE API")
    print("-" * 80)
    
    for idx, row in enumerate(students):
        if len(row) < 2:
            continue
            
        leetcode_id = row[0].strip()
        name = row[1].strip()
        
        if not leetcode_id or leetcode_id.isdigit():  # Skip empty or numeric IDs
            print(f"[{idx+1}/{len(students)}] {name} ({leetcode_id})... SKIP (invalid ID)")
            continue
        
        # Check for invalid characters
        if ' ' in leetcode_id or '/' in leetcode_id:
            print(f"[{idx+1}/{len(students)}] {name} ({leetcode_id})... SKIP (invalid format)")
            continue
        
        print(f"[{idx+1}/{len(students)}] {name} ({leetcode_id})...", end=" ", flush=True)
        
        # Fetch calendar data (primary method)
        calendar = fetch_submission_calendar(leetcode_id)
        time.sleep(0.3)
        
        week_counts = []
        output_parts = []
        
        for week in range(1, current_week + 1):
            if calendar:
                count = count_problems_in_week_from_calendar(calendar, week)
            else:
                # Fallback to recent submissions
                submissions = fetch_recent_submissions(leetcode_id)
                count = count_problems_in_week_legacy(submissions, week)
            
            week_counts.append(count)
            output_parts.append(f"W{week}:{count}p")
            
            # Add to updates (row number in sheet, column, value)
            sheet_row = data_start_row + idx
            col = 3 + (week - 1)  # Week 1 = Col C (3)
            updates.append({
                'row': sheet_row,
                'col': col,
                'value': count
            })
        
        print(" | ".join(output_parts))
    
    # Update sheet in batches
    print("\n" + "-" * 80)
    print("UPDATING GOOGLE SHEETS")
    print("-" * 80)
    
    print(f"Total cells to update: {len(updates)}")
    
    # Batch update
    batch_size = 50
    cells_to_update = []
    
    for update in updates:
        cells_to_update.append(gspread.Cell(update['row'], update['col'], update['value']))
    
    # Update in batches
    for i in range(0, len(cells_to_update), batch_size):
        batch = cells_to_update[i:i+batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (len(cells_to_update) + batch_size - 1) // batch_size
        print(f"Updating batch {batch_num}/{total_batches} ({len(batch)} cells)...", end=" ", flush=True)
        ws.update_cells(batch)
        print("✓ Done")
        time.sleep(1)
    
    print("\n" + "=" * 80)
    print("UPDATE COMPLETE!")
    print("=" * 80)
    print(f"\nSummary:")
    print(f"  Students processed: {len(students)}")
    print(f"  Weeks updated: 1 to {current_week}")
    print(f"  Total cells updated: {len(updates)}")

if __name__ == "__main__":
    main()
