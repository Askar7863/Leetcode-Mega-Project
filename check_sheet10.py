import gspread
from oauth2client.service_account import ServiceAccountCredentials

scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
creds = ServiceAccountCredentials.from_json_keyfile_name('mega-project-leetcode-0f998809114f.json', scope)
client = gspread.authorize(creds)

sheet = client.open_by_key('1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg')
ws = sheet.worksheet('Sheet10')

print('=== SHEET10 STRUCTURE ===')
print(f'Total rows: {ws.row_count}')
print(f'Total cols: {ws.col_count}')
print()

# Get all values
all_vals = ws.get_all_values()

print('Row 1 (headers):')
row1 = all_vals[0] if len(all_vals) > 0 else []
for i, val in enumerate(row1[:30], 1):
    if val:
        print(f'  Col {i}: {repr(val)}')

print()
print('Row 2:')
row2 = all_vals[1] if len(all_vals) > 1 else []
for i, val in enumerate(row2[:30], 1):
    if val:
        print(f'  Col {i}: {repr(val)}')

print()
print('Row 3 (first data row):')
row3 = all_vals[2] if len(all_vals) > 2 else []
for i, val in enumerate(row3[:30], 1):
    if val:
        print(f'  Col {i}: {repr(val)}')

print()
print(f'Total data rows: {len(all_vals) - 2}')

# Sample a few students
print()
print('=== SAMPLE STUDENTS ===')
for i in range(2, min(7, len(all_vals))):
    row = all_vals[i]
    print(f'Row {i+1}: Name={row[0] if len(row) > 0 else "?"}, ID={row[1] if len(row) > 1 else "?"}')
