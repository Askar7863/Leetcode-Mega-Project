"""
Analyze Google Sheet structure and check for missing dates
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime, timedelta

def main():
    # Setup credentials
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name('mega-project-leetcode-0f998809114f.json', scope)
    client = gspread.authorize(creds)
    
    # Open sheet
    sheet = client.open_by_key('1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg').worksheet("Daily-Updation")
    all_data = sheet.get_all_values()
    headers = all_data[0]
    
    print("=" * 60)
    print("SHEET ANALYSIS")
    print("=" * 60)
    print(f"Total columns: {len(headers)}")
    print(f"Total users: {len(all_data) - 2}")  # Minus header rows
    
    # Find date columns
    date_columns = [(i, h) for i, h in enumerate(headers) 
                    if h and '-' in h and any(m in h for m in ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])]
    
    if date_columns:
        print(f"\nDates in sheet: {len(date_columns)}")
        print(f"First date: {date_columns[0][1]}")
        print(f"Last date: {date_columns[-1][1]}")
    
    # Check for missing dates
    existing_dates = set()
    for _, date_str in date_columns:
        try:
            existing_dates.add(datetime.strptime(f"{date_str}-2026", "%d-%b-%Y").date())
        except:
            pass
    
    start_date = datetime(2026, 1, 1).date()
    yesterday = (datetime.now() - timedelta(days=1)).date()
    
    missing = []
    current = start_date
    while current <= yesterday:
        if current not in existing_dates:
            missing.append(current)
        current += timedelta(days=1)
    
    print(f"\n{'=' * 60}")
    if missing:
        print(f"⚠️ Missing {len(missing)} dates:")
        for d in missing:
            print(f"  - {d.strftime('%d-%b')}")
    else:
        print("✅ All dates present (01-Jan to yesterday)")
    print("=" * 60)

if __name__ == "__main__":
    main()
