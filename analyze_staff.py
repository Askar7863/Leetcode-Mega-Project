"""
Analyze a specified Google Sheets worksheet structure (default: 'staff').
Usage: python analyze_staff.py [worksheet_name]

This is based on analyze_new_sheet.py but parameterized and saves output to
`staff_sheet_structure.json` (or `<worksheet>_sheet_structure.json`).
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
import argparse
from pathlib import Path

# Default configuration (matches existing project)
CONFIG = {
    'SHEET_ID': '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg',
    'CREDENTIALS_FILE': 'mega-project-leetcode-0f998809114f.json',
}


def connect_to_sheets():
    scope = ['https://spreadsheets.google.com/feeds',
             'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        CONFIG['CREDENTIALS_FILE'], scope)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(CONFIG['SHEET_ID'])
    return spreadsheet


def analyze_sheet(worksheet_name: str):
    print(f"\nAnalyzing worksheet: '{worksheet_name}'\n")
    spreadsheet = connect_to_sheets()
    try:
        worksheet = spreadsheet.worksheet(worksheet_name)
    except Exception as e:
        print(f"ERROR: Cannot open worksheet '{worksheet_name}': {e}")
        return None, None

    all_values = worksheet.get_all_values()
    if not all_values:
        print("ERROR: Sheet is empty!")
        return all_values, None

    total_rows = len(all_values)
    total_cols = len(all_values[0]) if all_values else 0

    print(f"Total Rows: {total_rows}")
    print(f"Total Columns: {total_cols}\n")

    # Print first 5 rows headers/sample
    print("HEADER/SAMPLE (first 5 rows):")
    for i, row in enumerate(all_values[:5]):
        print(f"Row {i+1}:")
        for j, cell in enumerate(row[:40]):
            if cell:
                print(f"  Col {j+1}: '{cell}'")
        print("")

    # Find possible week/date columns
    date_like = []
    months = ['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec']
    for i, h in enumerate(all_values[0]):
        if h and any(m in str(h).lower() for m in months):
            date_like.append((i+1, h))

    if date_like:
        print(f"Found {len(date_like)} date-like columns (sample):")
        for idx, h in date_like[:10]:
            print(f"  Col {idx}: {h}")
    else:
        print("No obvious date-like columns found in header row.")

    # Attempt to locate names column (first few cols)
    print("\nChecking first 5 columns for name-like samples:")
    for col_idx in range(min(5, total_cols)):
        sample_values = []
        for r in range(2, min(12, total_rows)):
            if col_idx < len(all_values[r]):
                sample_values.append(all_values[r][col_idx])
        if any(v.strip() for v in sample_values if isinstance(v, str)):
            print(f"\nColumn {col_idx+1} samples:")
            for s in sample_values[:6]:
                if s:
                    print(f"  '{s}'")

    # Estimate data start row and student count
    data_start = 0
    for i, row in enumerate(all_values):
        if i > 0 and row:
            first_cell = str(row[0]).strip() if row else ""
            if first_cell and not any(kw in first_cell.lower() for kw in ['week','name','no','s.no','sl','#','problem','rating','count']):
                if len(first_cell) > 1:
                    data_start = i
                    break

    student_count = 0
    for i in range(data_start, total_rows):
        if i < len(all_values) and all_values[i] and all_values[i][0] and str(all_values[i][0]).strip():
            student_count += 1

    print(f"\nEstimated data start row: {data_start+1}")
    print(f"Estimated student count: {student_count}")

    # Sample a few data rows
    print("\nSAMPLE DATA ROWS:")
    for i in range(data_start, min(data_start+3, total_rows)):
        print(f"Row {i+1}:")
        for j, cell in enumerate(all_values[i][:30]):
            if cell:
                print(f"  Col {j+1}: '{cell}'")
        print("")

    structure = {
        'total_rows': total_rows,
        'total_columns': total_cols,
        'headers_sample': all_values[:5],
        'date_like_columns': date_like,
        'data_start_row': data_start + 1,
        'student_count': student_count,
    }

    out_file = f"{worksheet_name}_sheet_structure.json"
    Path(out_file).write_text(json.dumps(structure, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"\nStructure saved to: {out_file}")

    return all_values, structure


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Analyze a worksheet structure')
    parser.add_argument('worksheet', nargs='?', default='staff', help='Worksheet name to analyze')
    args = parser.parse_args()
    analyze_sheet(args.worksheet)
