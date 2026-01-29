"""
Backfill Missing Dates - One-time script to fill historical LeetCode data
Use daily_auto_update_v2.py for regular daily updates instead
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
import requests
from datetime import datetime, timedelta
from collections import defaultdict
import time

# Configuration
SHEET_ID = '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg'
CREDENTIALS_FILE = 'mega-project-leetcode-0f998809114f.json'

def fetch_leetcode_data(username, max_retries=3):
    """Fetch LeetCode submissions with retry logic"""
    query = """
    query recentAcSubmissions($username: String!, $limit: Int!) {
        recentAcSubmissionList(username: $username, limit: $limit) {
            title
            titleSlug
            timestamp
        }
    }
    """
    
    for attempt in range(max_retries):
        try:
            response = requests.post(
                "https://leetcode.com/graphql",
                json={"query": query, "variables": {"username": username, "limit": 200}},
                headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
                timeout=20
            )
            if response.status_code == 200:
                data = response.json()
                return data.get("data", {}).get("recentAcSubmissionList") or []
            if response.status_code == 429:
                time.sleep(5 * (attempt + 1))
                continue
        except:
            time.sleep(2)
    return []

def get_difficulty(title_slug, cache={}):
    """Get problem difficulty with caching"""
    if title_slug in cache:
        return cache[title_slug]
    
    query = """query questionData($titleSlug: String!) { question(titleSlug: $titleSlug) { difficulty } }"""
    try:
        response = requests.post("https://leetcode.com/graphql",
            json={"query": query, "variables": {"titleSlug": title_slug}}, timeout=10)
        if response.status_code == 200:
            cache[title_slug] = response.json().get("data", {}).get("question", {}).get("difficulty", "Medium")
            return cache[title_slug]
    except:
        pass
    cache[title_slug] = "Medium"
    return "Medium"

def process_submissions(submissions, start_date, end_date):
    """Process submissions into daily counts by difficulty"""
    start_dt, end_dt = datetime.strptime(start_date, "%Y-%m-%d"), datetime.strptime(end_date, "%Y-%m-%d")
    
    daily_data = {}
    current = start_dt
    while current <= end_dt:
        daily_data[current.strftime("%Y-%m-%d")] = {"Easy": 0, "Medium": 0, "Hard": 0, "Total": 0}
        current += timedelta(days=1)
    
    solved_per_day = defaultdict(set)
    for sub in submissions:
        date_str = datetime.fromtimestamp(int(sub['timestamp'])).strftime("%Y-%m-%d")
        if date_str in daily_data and sub['titleSlug'] not in solved_per_day[date_str]:
            solved_per_day[date_str].add(sub['titleSlug'])
            difficulty = get_difficulty(sub['titleSlug'])
            daily_data[date_str][difficulty] += 1
            daily_data[date_str]["Total"] += 1
    return daily_data

def main():
    print("=" * 60)
    print("BACKFILL MISSING DATES")
    print("=" * 60)
    
    START_DATE = "2026-01-01"
    END_DATE = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    print(f"Date Range: {START_DATE} to {END_DATE}")
    
    # Setup Google Sheets
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    worksheet = gspread.authorize(creds).open_by_key(SHEET_ID).worksheet('Daily-Updation')
    
    # Get existing dates
    header_row = worksheet.row_values(1)
    existing_dates = []
    for i, cell in enumerate(header_row):
        if cell and i > 2:
            try:
                existing_dates.append(datetime.strptime(f"{cell}-2026", "%d-%b-%Y").strftime("%Y-%m-%d"))
            except:
                pass
    
    # Find missing dates
    all_dates = []
    current = datetime.strptime(START_DATE, "%Y-%m-%d")
    end = datetime.strptime(END_DATE, "%Y-%m-%d")
    while current <= end:
        all_dates.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)
    
    missing_dates = sorted([d for d in all_dates if d not in existing_dates])
    
    if not missing_dates:
        print("\n✅ No missing dates! All data is up to date.")
        return
    
    print(f"\nMissing dates: {len(missing_dates)} ({missing_dates[0]} to {missing_dates[-1]})")
    
    # Load users and fetch data
    with open('users_list.json', 'r', encoding='utf-8') as f:
        users_list = json.load(f)
    
    print(f"Processing {len(users_list)} users...")
    users_data = []
    
    for idx, user in enumerate(users_list, 1):
        print(f"[{idx}/{len(users_list)}] {user['name']}")
        submissions = fetch_leetcode_data(user['leetcode_id'])
        daily_data = process_submissions(submissions, START_DATE, END_DATE)
        users_data.append({'row_index': user['row_index'], 'daily_data': daily_data})
        time.sleep(1.5)
    
    # Update sheet
    print("\nUpdating sheet...")
    all_rows = worksheet.get_all_values()
    header_row, subheader_row, data_rows = all_rows[0], all_rows[1], all_rows[2:]
    
    for missing_date in missing_dates:
        formatted = datetime.strptime(missing_date, "%Y-%m-%d").strftime("%d-%b")
        header_row.extend([formatted, '', '', ''])
        subheader_row.extend(['Easy', 'Medium', 'Hard', 'Total'])
    
    for user_data in users_data:
        row_idx = user_data['row_index'] - 3
        if 0 <= row_idx < len(data_rows):
            for missing_date in missing_dates:
                d = user_data['daily_data'].get(missing_date, {"Easy": 0, "Medium": 0, "Hard": 0, "Total": 0})
                data_rows[row_idx].extend([str(d['Easy']), str(d['Medium']), str(d['Hard']), str(d['Total'])])
    
    worksheet.clear()
    worksheet.update('A1', [header_row, subheader_row] + data_rows)
    
    print(f"\n✅ Added {len(missing_dates)} date columns for {len(users_list)} users")

if __name__ == "__main__":
    main()
