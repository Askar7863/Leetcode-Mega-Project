"""
Analyze "new" Sheet Structure
==============================
This script analyzes the structure of the "new" sheet in Google Sheets
to understand its layout before making any updates.
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
from pathlib import Path

# Configuration
CONFIG = {
    'SHEET_ID': '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg',
    'WORKSHEET_NAME': 'new',
    'CREDENTIALS_FILE': 'mega-project-leetcode-0f998809114f.json',
}

def connect_to_sheets():
    """Establish connection to Google Sheets"""
    scope = ['https://spreadsheets.google.com/feeds',
             'https://www.googleapis.com/auth/drive']
    
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        CONFIG['CREDENTIALS_FILE'], scope)
    
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(CONFIG['SHEET_ID'])
    worksheet = spreadsheet.worksheet(CONFIG['WORKSHEET_NAME'])
    
    return worksheet, spreadsheet

def analyze_sheet_structure():
    """Analyze and display the structure of the 'new' sheet"""
    print("\n" + "="*80)
    print("ANALYZING 'new' SHEET STRUCTURE")
    print("="*80 + "\n")
    
    worksheet, spreadsheet = connect_to_sheets()
    
    # Get all values
    all_values = worksheet.get_all_values()
    
    if not all_values:
        print("ERROR: Sheet is empty!")
        return
    
    print(f"Total Rows: {len(all_values)}")
    print(f"Total Columns: {len(all_values[0]) if all_values else 0}")
    
    # Analyze first few rows (headers)
    print("\n" + "-"*80)
    print("HEADER ROWS ANALYSIS (First 5 rows):")
    print("-"*80)
    
    for i, row in enumerate(all_values[:5]):
        print(f"\nRow {i+1}:")
        # Show first 20 cells to understand structure
        for j, cell in enumerate(row[:30]):
            if cell:
                print(f"  Col {j+1}: '{cell}'")
    
    # Find week headers
    print("\n" + "-"*80)
    print("WEEK STRUCTURE ANALYSIS:")
    print("-"*80)
    
    week_columns = {}
    for row_idx, row in enumerate(all_values[:3]):  # Check first 3 rows for headers
        for col_idx, cell in enumerate(row):
            cell_lower = str(cell).lower()
            if 'week' in cell_lower:
                week_num = cell.strip()
                if week_num not in week_columns:
                    week_columns[week_num] = {'row': row_idx + 1, 'col': col_idx + 1}
                    print(f"Found '{week_num}' at Row {row_idx+1}, Column {col_idx+1}")
    
    # Find sub-headers (Problems, Rating)
    print("\n" + "-"*80)
    print("SUB-HEADERS ANALYSIS:")
    print("-"*80)
    
    subheader_row = None
    for row_idx, row in enumerate(all_values[:5]):
        for cell in row:
            cell_lower = str(cell).lower()
            if 'problem' in cell_lower or 'rating' in cell_lower or 'count' in cell_lower:
                subheader_row = row_idx
                print(f"Sub-headers found at Row {row_idx + 1}")
                break
        if subheader_row is not None:
            break
    
    if subheader_row is not None:
        print(f"\nSub-header row content (Row {subheader_row + 1}):")
        for j, cell in enumerate(all_values[subheader_row][:40]):
            if cell:
                print(f"  Col {j+1}: '{cell}'")
    
    # Find student names column
    print("\n" + "-"*80)
    print("STUDENT NAMES ANALYSIS:")
    print("-"*80)
    
    # Usually names are in first few columns
    name_col = None
    for col_idx in range(min(5, len(all_values[0]))):
        # Check if column has name-like data (after headers)
        sample_values = [all_values[r][col_idx] for r in range(3, min(10, len(all_values))) if col_idx < len(all_values[r])]
        if sample_values and any(v.strip() for v in sample_values):
            print(f"\nColumn {col_idx + 1} sample values:")
            for v in sample_values[:5]:
                if v.strip():
                    print(f"  '{v}'")
    
    # Count total students
    print("\n" + "-"*80)
    print("STUDENT COUNT:")
    print("-"*80)
    
    # Find data start row
    data_start = 0
    for i, row in enumerate(all_values):
        if i > 0 and len(row) > 0:
            # Check if first cell looks like a student name or number
            first_cell = str(row[0]).strip() if row else ""
            if first_cell and not any(kw in first_cell.lower() for kw in ['week', 'name', 'no', 's.no', 'sl', '#', 'problem', 'rating', 'count']):
                if len(first_cell) > 2:  # Likely a name
                    data_start = i
                    break
    
    student_count = 0
    for i in range(data_start, len(all_values)):
        if all_values[i] and all_values[i][0] and str(all_values[i][0]).strip():
            student_count += 1
    
    print(f"Estimated data start row: {data_start + 1}")
    print(f"Estimated student count: {student_count}")
    
    # Show sample student rows
    print("\n" + "-"*80)
    print("SAMPLE DATA ROWS:")
    print("-"*80)
    
    for i in range(data_start, min(data_start + 3, len(all_values))):
        print(f"\nRow {i+1}:")
        for j, cell in enumerate(all_values[i][:20]):
            if cell:
                print(f"  Col {j+1}: '{cell}'")
    
    # Save full structure to JSON for reference
    structure = {
        'total_rows': len(all_values),
        'total_columns': len(all_values[0]) if all_values else 0,
        'headers': all_values[:5] if len(all_values) >= 5 else all_values,
        'week_columns': week_columns,
        'data_start_row': data_start + 1,
        'student_count': student_count
    }
    
    with open('new_sheet_structure.json', 'w', encoding='utf-8') as f:
        json.dump(structure, f, indent=2, ensure_ascii=False)
    
    print("\n" + "="*80)
    print("Structure saved to: new_sheet_structure.json")
    print("="*80)
    
    return all_values, structure

if __name__ == "__main__":
    analyze_sheet_structure()
