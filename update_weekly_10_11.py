"""
Update Weekly Sheet - Add Week 10 and Week 11
Week 10: Feb 1-7, 2026
Week 11: Feb 8-14, 2026
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
import requests
from datetime import datetime, timedelta
from collections import defaultdict
import time

# Week definitions
WEEK_10_START = "2026-02-01"
WEEK_10_END = "2026-02-07"
WEEK_11_START = "2026-02-08"
WEEK_11_END = "2026-02-14"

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
        matchedUser(username: $username) {
            profile {
                ranking
            }
            submitStats {
                acSubmissionNum {
                    difficulty
                    count
                }
            }
        }
    }
    """
    
    variables = {"username": username, "limit": 100}
    
    try:
        response = requests.post(
            url, 
            json={"query": query, "variables": variables},
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("data"):
                return data["data"]
        
        return None
        
    except Exception as e:
        return None

def count_problems_in_week(submissions, start_date, end_date):
    """Count unique problems solved in a week"""
    if not submissions:
        return 0
    
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    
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

def get_leetcode_score(username):
    """Get current LeetCode rating/score"""
    url = "https://leetcode.com/graphql"
    
    query = """
    query userPublicProfile($username: String!) {
        matchedUser(username: $username) {
            profile {
                ranking
                reputation
            }
            submitStats {
                acSubmissionNum {
                    difficulty
                    count
                }
            }
        }
    }
    """
    
    try:
        response = requests.post(
            url,
            json={"query": query, "variables": {"username": username}},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            matched_user = data.get("data", {}).get("matchedUser", {})
            
            # Get total problems solved as score
            submit_stats = matched_user.get("submitStats", {}).get("acSubmissionNum", [])
            total_solved = 0
            for stat in submit_stats:
                if stat.get("difficulty") == "All":
                    total_solved = stat.get("count", 0)
                    break
            
            return total_solved if total_solved > 0 else 0
    except:
        pass
    
    return 0

def main():
    print("=" * 100)
    print("WEEKLY SHEET UPDATER - WEEK 10 & WEEK 11")
    print("=" * 100)
    
    # Connect to Google Sheets
    scope = ['https://spreadsheets.google.com/feeds',
             'https://www.googleapis.com/auth/drive']
    
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        'mega-project-leetcode-0f998809114f.json', scope)
    
    client = gspread.authorize(creds)
    
    sheet_id = '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg'
    spreadsheet = client.open_by_key(sheet_id)
    
    # Get the new2 worksheet (has the weekly format)
    worksheet = spreadsheet.worksheet('new2')
    
    print("\n✅ Connected to 'new2' worksheet")
    
    # Get existing data
    existing_data = worksheet.get_all_values()
    
    print(f"✅ Current sheet has {len(existing_data)} rows")
    print(f"   Row 1 (headers): {existing_data[0][:10]}")
    print(f"   Row 2 (subheaders): {existing_data[1][:6]}")
    
    # Extract users (starting from row 3, index 2)
    users_data = []
    for row in existing_data[2:]:
        if len(row) >= 2 and row[0].strip() and row[1].strip():
            users_data.append({
                "name": row[0].strip(),
                "leetcode_id": row[1].strip()
            })
    
    print(f"✅ Found {len(users_data)} users")
    
    # Process users for Week 10 and Week 11
    print("\n" + "=" * 100)
    print("FETCHING DATA FOR WEEK 10 & WEEK 11")
    print("=" * 100)
    
    week_10_data = []
    week_11_data = []
    
    for idx, user in enumerate(users_data, 1):
        name = user['name']
        leetcode_id = user['leetcode_id']
        
        if idx % 20 == 1 or idx % 20 == 0:
            print(f"\n[{idx}/{len(users_data)}] {name} ({leetcode_id})")
        
        # Fetch submissions
        user_data = get_leetcode_submissions(leetcode_id)
        
        if user_data:
            submissions = user_data.get("recentAcSubmissionList", [])
            
            # Count for Week 10
            week_10_count = count_problems_in_week(submissions, WEEK_10_START, WEEK_10_END)
            
            # Count for Week 11
            week_11_count = count_problems_in_week(submissions, WEEK_11_START, WEEK_11_END)
            
            # Get current score
            score = get_leetcode_score(leetcode_id)
            
            week_10_data.append({
                "problems": week_10_count,
                "score": score
            })
            
            week_11_data.append({
                "problems": week_11_count,
                "score": score
            })
            
            if idx % 20 == 1 or idx % 20 == 0:
                print(f"  W10: {week_10_count} problems | W11: {week_11_count} problems | Score: {score}")
        else:
            # No data - use 0s
            week_10_data.append({"problems": 0, "score": 0})
            week_11_data.append({"problems": 0, "score": 0})
        
        time.sleep(0.5)
    
    # Build updated sheet
    print("\n" + "=" * 100)
    print("BUILDING UPDATED SHEET")
    print("=" * 100)
    
    # Update headers (Row 1)
    new_row1 = existing_data[0][:] + ['', '', 'WEEK 10', '', 'WEEK 11', '']
    
    # Update subheaders (Row 2)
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
                str(week_10_data[idx]["score"]),
                str(week_11_data[idx]["problems"]),
                str(week_11_data[idx]["score"])
            ]
            new_data_rows.append(new_row)
        else:
            new_data_rows.append(row)
    
    # Combine all
    updated_sheet = [new_row1, new_row2] + new_data_rows
    
    print(f"✅ Updated sheet: {len(updated_sheet)} rows x {len(updated_sheet[0])} columns")
    
    # Clear and update
    print("\n" + "=" * 100)
    print("UPDATING GOOGLE SHEET")
    print("=" * 100)
    
    worksheet.clear()
    worksheet.update('A1', updated_sheet)
    
    print("\n" + "=" * 100)
    print("✅✅✅ SHEET UPDATED SUCCESSFULLY! ✅✅✅")
    print("=" * 100)
    print(f"\n📊 Summary:")
    print(f"   - Users updated: {len(users_data)}")
    print(f"   - Week 10: {WEEK_10_START} to {WEEK_10_END}")
    print(f"   - Week 11: {WEEK_11_START} to {WEEK_11_END}")
    print(f"   - Total weeks now: up to Week 11")
    
    # Statistics
    total_w10 = sum(d["problems"] for d in week_10_data)
    total_w11 = sum(d["problems"] for d in week_11_data)
    print(f"\n📈 Week 10: {total_w10} total problems")
    print(f"📈 Week 11: {total_w11} total problems")

if __name__ == "__main__":
    main()
