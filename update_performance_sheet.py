"""
Update the Performance worksheet only.

This script fills the following columns on the Performance sheet:
- No of problems solved
- Rating
- Badge

It does not modify any other worksheet.
"""

import time

import gspread
import requests
from oauth2client.service_account import ServiceAccountCredentials
import json


SHEET_ID = '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg'
CREDENTIALS_FILE = 'mega-project-leetcode-0f998809114f.json'
PERFORMANCE_SHEET_NAME = 'Performance'
RATE_LIMIT_DELAY = 0.4


def get_worksheet_case_insensitive(spreadsheet, title):
    target = title.strip().lower()
    for worksheet in spreadsheet.worksheets():
        if worksheet.title.strip().lower() == target:
            return worksheet
    return None


def fetch_leetcode_profile(username):
    url = 'https://leetcode.com/graphql'
    query = '''
    query userProfile($username: String!) {
      matchedUser(username: $username) {
        submitStats {
          acSubmissionNum {
            difficulty
            count
          }
        }
      }
      userContestRanking(username: $username) {
        rating
        attendedContestsCount
                badge {
                    id
                    name
                }
      }
    }
    '''

    try:
        response = requests.post(
            url,
            json={'query': query, 'variables': {'username': username}},
            headers={
                'Content-Type': 'application/json',
                'User-Agent': 'Mozilla/5.0',
            },
            timeout=20,
        )

        if response.status_code != 200:
            return None

        data = response.json().get('data', {})
        matched_user = data.get('matchedUser') or {}
        ranking = data.get('userContestRanking') or {}

        solved_total = 0
        submit_stats = matched_user.get('submitStats', {})
        for entry in submit_stats.get('acSubmissionNum', []):
            if entry.get('difficulty') == 'All':
                solved_total = int(entry.get('count', 0) or 0)
                break

        rating = float(ranking.get('rating') or 0)
        badge_info = ranking.get('badge') or {}
        badge_name = (badge_info.get('name') or '').strip()
        if badge_name not in {'Knight', 'Guardian'}:
            badge_name = 'nil'

        return {
            'solved_total': solved_total,
            'rating': rating,
            'badge': badge_name,
        }
    except Exception:
        return None


def update_performance_sheet():
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(SHEET_ID)

    worksheet = get_worksheet_case_insensitive(spreadsheet, PERFORMANCE_SHEET_NAME)
    if not worksheet:
        print("Performance worksheet not found.")
        return

    rows = worksheet.get_all_values()
    if not rows:
        print("Performance worksheet is empty.")
        return

    header = [cell.strip().lower() for cell in rows[0]]

    def find_col(*names):
        for name in names:
            normalized = name.strip().lower()
            if normalized in header:
                return header.index(normalized)
        return None

    name_col = find_col('name')
    leetcode_col = find_col('leetcode-id', 'leetcode id')
    problems_col = find_col('no of problems solved', 'problem solved', 'total problems solved')
    rating_col = find_col('rating', 'leetcode score')
    badge_col = find_col('badge')

    if None in (name_col, leetcode_col, problems_col, rating_col, badge_col):
        print('Performance sheet headers do not match the expected columns.')
        print(f'Headers found: {rows[0]}')
        return

    print(f"Found {len(rows) - 1} performance rows")

    updated_rows = [rows[0][:]]
    updated_count = 0
    invalid_ids = []
    na_list = []

    for row in rows[1:]:
        new_row = row[:]
        if len(new_row) < len(rows[0]):
            new_row.extend([''] * (len(rows[0]) - len(new_row)))

        leetcode_id = row[leetcode_col].strip() if len(row) > leetcode_col else ''
        if leetcode_id:
            profile = fetch_leetcode_profile(leetcode_id)
            if profile:
                new_row[problems_col] = str(profile['solved_total'])
                new_row[rating_col] = str(round(profile['rating'], 2))
                new_row[badge_col] = profile['badge']
                updated_count += 1
                # If all key values are zero/nil, consider this NA and record the name
                if profile['solved_total'] == 0 and int(round(profile['rating'], 0)) == 0 and profile['badge'] == 'nil':
                    na_list.append({
                        'row_name': row[name_col].strip() if len(row) > name_col else '',
                        'leetcode_id': leetcode_id,
                        'row': len(updated_rows) + 1,
                    })
                print(
                    f"{row[name_col].strip() if len(row) > name_col else leetcode_id}: "
                    f"solved={profile['solved_total']} rating={round(profile['rating'], 2)} badge={profile['badge']}"
                )
            else:
                print(f"{leetcode_id}: profile fetch failed")
                invalid_ids.append({
                    'row_name': row[name_col].strip() if len(row) > name_col else '',
                    'leetcode_id': leetcode_id,
                    'row': len(updated_rows) + 1,
                    'reason': 'fetch_failed',
                })

        updated_rows.append(new_row)
        time.sleep(RATE_LIMIT_DELAY)

    worksheet.update('A1', updated_rows)
    print(f"Updated {updated_count} performance rows.")

    # Write invalid ids to a JSON file for later inspection
    out_path = 'invalid_ids_performance.json'
    try:
        with open(out_path, 'w', encoding='utf-8') as fh:
            json.dump(invalid_ids, fh, ensure_ascii=False, indent=2)
        print(f"Wrote {len(invalid_ids)} invalid ids to {out_path}")
    except Exception as e:
        print(f"Failed to write invalid ids file: {e}")

    # Write NA list (rows where solved=0, rating=0, badge=nil)
    na_out = 'na_list_performance.json'
    try:
        with open(na_out, 'w', encoding='utf-8') as fh:
            json.dump(na_list, fh, ensure_ascii=False, indent=2)
        print(f"Wrote {len(na_list)} NA entries to {na_out}")
    except Exception as e:
        print(f"Failed to write NA list file: {e}")


if __name__ == '__main__':
    update_performance_sheet()