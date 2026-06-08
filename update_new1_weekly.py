"""
Update new1 Sheet - Week 10 and Week 11
With LeetCode Contest Rating for each week
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
import requests
from datetime import datetime
import time

# Week definitions
WEEK_10_START = "2026-02-01"
WEEK_10_END = "2026-02-07"
WEEK_11_START = "2026-02-08"
WEEK_11_END = "2026-02-14"

def get_leetcode_contest_rating(username):
    """Fetch current contest rating from LeetCode GraphQL API"""
    url = "https://leetcode.com/graphql"
    
    query = """
    query userContestRankingInfo($username: String!) {
        userContestRanking(username: $username) {
            rating
        }
    }
    """
    
    try:
        response = requests.post(
            url,
            json={"query": query, "variables": {"username": username}},
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            contest_data = data.get("data", {}).get("userContestRanking", {})
            
            if contest_data:
                rating = contest_data.get("rating", 0)
                return round(rating, 2) if rating else 0
        
        return 0
        
    except:
        return 0

def get_leetcode_submissions(username):
    """Fetch submissions from LeetCode GraphQL API"""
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
            json={"query": query, "variables": {"username": username, "limit": 100}},
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("data") and data["data"].get("recentAcSubmissionList"):
                return data["data"]["recentAcSubmissionList"]
        
        return []
        
    except:
        return []

def count_problems_in_week(submissions, start_date, end_date):
    """Count unique problems solved in a week"""
    if not submissions:
        return 0
    
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    end = end.replace(hour=23, minute=59, second=59)
    
    unique_problems = set()
    
    for submission in submissions:
        try:
            timestamp = int(submission["timestamp"])
            sub_date = datetime.fromtimestamp(timestamp)
            
            if start <= sub_date <= end:
                unique_problems.add(submission["titleSlug"])
        except:
            continue
    
    return len(unique_problems)

def main():
    print("=" * 100)
    print("UPDATING 'new1' SHEET - WEEK 10 & WEEK 11 (WITH CONTEST RATINGS)")
    print("=" * 100)
    
    # Connect to Google Sheets
    scope = ['https://spreadsheets.google.com/feeds',
             'https://www.googleapis.com/auth/drive']
    
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        'mega-project-leetcode-0f998809114f.json', scope)
    
    client = gspread.authorize(creds)
    
    sheet_id = '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg'
    spreadsheet = client.open_by_key(sheet_id)
    
    # Get the new1 worksheet
    worksheet = spreadsheet.worksheet('new1')
    
    print("\n✅ Connected to 'new1' worksheet")
    
    # Get existing data
    existing_data = worksheet.get_all_values()
    
    print(f"✅ Current sheet has {len(existing_data)} rows")
    print(f"   Row 1: {existing_data[0][:10]}")
    print(f"   Row 2: {existing_data[1][:10]}")
    
    # Extract users (starting from row 3, index 2)
    # new1 has: Register number, Name, Leetcode Id in first 3 columns
    users_data = []
    for row in existing_data[2:]:
        if len(row) >= 3 and row[0].strip() and row[1].strip() and row[2].strip():
            users_data.append({
                "register_number": row[0].strip(),
                "name": row[1].strip(),
                "leetcode_id": row[2].strip()
            })
    
    print(f"✅ Found {len(users_data)} users")
    print(f"\n📅 Week 10: {WEEK_10_START} to {WEEK_10_END}")
    print(f"📅 Week 11: {WEEK_11_START} to {WEEK_11_END}")
    
    # Process users
    print("\n" + "=" * 100)
    print("FETCHING DATA FOR ALL USERS")
    print("=" * 100)
    
    week_10_data = []
    week_11_data = []
    
    for idx, user in enumerate(users_data, 1):
        name = user['name']
        leetcode_id = user['leetcode_id']
        
        print(f"\n[{idx}/{len(users_data)}] {name} ({leetcode_id})")
        
        # Fetch contest rating
        rating = get_leetcode_contest_rating(leetcode_id)
        
        # Fetch submissions
        submissions = get_leetcode_submissions(leetcode_id)
        
        # Count for Week 10
        week_10_count = count_problems_in_week(submissions, WEEK_10_START, WEEK_10_END)
        
        # Count for Week 11
        week_11_count = count_problems_in_week(submissions, WEEK_11_START, WEEK_11_END)
        
        week_10_data.append({
            "problems": week_10_count,
            "rating": rating
        })
        
        week_11_data.append({
            "problems": week_11_count,
            "rating": rating
        })
        
        print(f"  W10: {week_10_count} problems | W11: {week_11_count} problems | Rating: {rating}")
        
        time.sleep(0.6)  # Rate limiting
        
        # Progress summary
        if idx % 50 == 0:
            print(f"\n{'=' * 100}")
            print(f"PROGRESS: {idx}/{len(users_data)} users completed")
            print(f"{'=' * 100}\n")
    
    # Build updated sheet
    print("\n" + "=" * 100)
    print("BUILDING UPDATED SHEET")
    print("=" * 100)
    
    # Update headers (Row 1)
    # Pattern: '', '', '', 'WEEK 1', '', 'WEEK 2', '', ...
    new_row1 = existing_data[0][:] + ['WEEK 10', '', 'WEEK 11', '']
    
    # Update subheaders (Row 2)
    # Pattern: 'Register number', 'Name', 'Leetcode Id', 'Problem solved...', 'Leetcode score', ...
    new_row2 = existing_data[1][:] + [
        'Problem solved in this week', 'Leetcode score',
        'Problem solved in this week', 'Leetcode score'
    ]
    
    # Update data rows
    new_data_rows = []
    for idx, row in enumerate(existing_data[2:]):
        if idx < len(week_10_data):
            new_row = row[:] + [
                str(week_10_data[idx]["problems"]),
                str(week_10_data[idx]["rating"]),
                str(week_11_data[idx]["problems"]),
                str(week_11_data[idx]["rating"])
            ]
            new_data_rows.append(new_row)
        else:
            new_data_rows.append(row)
    
    # Combine all
    updated_sheet = [new_row1, new_row2] + new_data_rows
    
    print(f"✅ Updated sheet: {len(updated_sheet)} rows x {len(updated_sheet[0])} columns")
    
    # Save to JSON for backup
    with open('new1_week_10_11_data.json', 'w', encoding='utf-8') as f:
        json.dump({
            "sheet_data": updated_sheet,
            "week_10": week_10_data,
            "week_11": week_11_data,
            "users_count": len(users_data)
        }, f, indent=2, ensure_ascii=False)
    
    print("✅ Backup saved to 'new1_week_10_11_data.json'")
    
    # Update Google Sheet
    print("\n" + "=" * 100)
    print("UPDATING GOOGLE SHEET")
    print("=" * 100)
    
    worksheet.clear()
    worksheet.update('A1', updated_sheet)
    
    print("\n" + "=" * 100)
    print("✅✅✅ 'new1' SHEET UPDATED SUCCESSFULLY! ✅✅✅")
    print("=" * 100)
    print(f"\n📊 Summary:")
    print(f"   - Users updated: {len(users_data)}")
    print(f"   - Week 10: {WEEK_10_START} to {WEEK_10_END}")
    print(f"   - Week 11: {WEEK_11_START} to {WEEK_11_END}")
    
    # Statistics
    total_w10 = sum(d["problems"] for d in week_10_data)
    total_w11 = sum(d["problems"] for d in week_11_data)
    avg_w10 = total_w10 / len(week_10_data) if week_10_data else 0
    avg_w11 = total_w11 / len(week_11_data) if week_11_data else 0
    
    print(f"\n📈 Week 10 Stats:")
    print(f"   - Total problems: {total_w10}")
    print(f"   - Average per user: {avg_w10:.1f}")
    
    print(f"\n📈 Week 11 Stats:")
    print(f"   - Total problems: {total_w11}")
    print(f"   - Average per user: {avg_w11:.1f}")

if __name__ == "__main__":
    main()
