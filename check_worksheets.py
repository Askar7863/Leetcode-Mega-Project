"""
Check current Google Sheet structure for weekly tracking
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json

# Setup credentials
scope = ['https://spreadsheets.google.com/feeds',
         'https://www.googleapis.com/auth/drive']

creds = ServiceAccountCredentials.from_json_keyfile_name(
    'mega-project-leetcode-0f998809114f.json', scope)

client = gspread.authorize(creds)

# Open the spreadsheet
sheet_id = '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg'
spreadsheet = client.open_by_key(sheet_id)

print("=" * 100)
print("CHECKING ALL WORKSHEETS IN THE SPREADSHEET")
print("=" * 100)

for idx, worksheet in enumerate(spreadsheet.worksheets(), 1):
    print(f"\n[{idx}] Worksheet: '{worksheet.title}'")
    print(f"    Rows: {worksheet.row_count}, Columns: {worksheet.col_count}")
    
    # Get first few rows to see structure
    try:
        data = worksheet.get_all_values()
        non_empty = [row for row in data if any(cell.strip() for cell in row)]
        
        if non_empty:
            print(f"    Non-empty rows: {len(non_empty)}")
            print(f"    Row 1: {non_empty[0][:10]}")
            if len(non_empty) > 1:
                print(f"    Row 2: {non_empty[1][:10]}")
            if len(non_empty) > 2:
                print(f"    Row 3: {non_empty[2][:10]}")
        else:
            print(f"    Status: EMPTY")
    except:
        print(f"    Status: ERROR reading data")

print("\n" + "=" * 100)
print("Which sheet should we update for Week 10 and Week 11?")
print("=" * 100)
