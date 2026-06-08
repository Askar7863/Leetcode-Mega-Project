"""
Fetch LeetCode stats (Easy/Medium/Hard solved + contest rating) for users
listed in the `staff` worksheet and update the sheet columns.

Usage: python update_staff_stats.py [--dry-run]

By default this writes to the live sheet. Use `--dry-run` to only produce
`staff_stats_backup.json` and print changes.
"""

import argparse
import time
import json
from datetime import datetime
from pathlib import Path

import requests
import os
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# Config
SHEET_ID = '1WjgGoBLi5nmLsun-fEKKuI4lIoTMnTdCB_l6ilhIljg'
CREDENTIALS = 'mega-project-leetcode-0f998809114f.json'
DEFAULT_WORKSHEET = 'staff'

# Columns (1-based)
COL_LEETID = 3
COL_EASY = 4
COL_MED = 5
COL_HARD = 6
COL_TOTAL = 7
COL_RANK = 8

GRAPHQL_URL = 'https://leetcode.com/graphql'
ALPHA_BASE_URL = 'https://alfa-leetcode-api.onrender.com'

# GraphQL query to fetch submission counts and contest rating
GRAPHQL_QUERY = '''
query userProfile($username: String!) {
  matchedUser(username: $username) {
    submitStats {
      acSubmissionNum {
        difficulty
        count
      }
    }
    contestRanking {
      rating
    }
    profile {
      ranking
    }
  }
}
'''


def connect():
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS, scope)
    client = gspread.authorize(creds)
    return client.open_by_key(SHEET_ID)


def get_leetcode_stats(username: str, session_obj: requests.Session = None):
    username = username.strip()
    if not username:
        return None
    # If a requests.Session with authentication is provided, use GraphQL API
    if session_obj:
        try:
            # ensure we have CSRF token by hitting homepage
            session_obj.get('https://leetcode.com/', timeout=10)
            csrf = session_obj.cookies.get('csrftoken') or session_obj.cookies.get('csrf')
        except Exception as e:
            return {'error': f'network_error: {e}'}

        headers = {
            'Content-Type': 'application/json',
            'Referer': f'https://leetcode.com/{username}/',
            'Origin': 'https://leetcode.com',
            'User-Agent': 'Mozilla/5.0',
        }
        if csrf:
            headers['x-csrftoken'] = csrf

        payload = {'query': GRAPHQL_QUERY, 'variables': {'username': username}}
        try:
            r = session_obj.post(GRAPHQL_URL, json=payload, headers=headers, timeout=15)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            return {'error': f'graphql_error: {e}'}

        try:
            mu = data.get('data', {}).get('matchedUser')
            if not mu:
                return {'error': 'user_not_found'}

            submit_stats = mu.get('submitStats', {})
            ac = submit_stats.get('acSubmissionNum', [])
            counts = {'Easy': 0, 'Medium': 0, 'Hard': 0}
            for item in ac:
                diff = item.get('difficulty')
                cnt = item.get('count', 0)
                if diff is None:
                    continue
                if diff.lower() == 'easy':
                    counts['Easy'] = cnt
                elif diff.lower() == 'medium':
                    counts['Medium'] = cnt
                elif diff.lower() == 'hard':
                    counts['Hard'] = cnt

            easy = int(counts.get('Easy', 0))
            medium = int(counts.get('Medium', 0))
            hard = int(counts.get('Hard', 0))
            total = easy + medium + hard

            contest = mu.get('contestRanking') or {}
            rating = contest.get('rating')
            if rating is None:
                rating = mu.get('profile', {}).get('ranking')

            return {'easy': easy, 'medium': medium, 'hard': hard, 'total': total, 'rating': rating}
        except Exception as e:
            return {'error': f'parse_error: {e}'}

    # fallback: scrape public profile page
    try:
        page = requests.get(f'https://leetcode.com/{username}/', headers={'User-Agent': 'Mozilla/5.0'}, timeout=15)
        page.raise_for_status()
        text = page.text
    except Exception as e:
        return {'error': f'network_error: {e}'}

    try:
        idx = text.find('acSubmissionNum')
        if idx != -1:
            arr_start = text.rfind('[', 0, idx)
            arr_end = text.find(']', idx)
            if arr_start != -1 and arr_end != -1:
                arr_json = text[arr_start:arr_end+1]
                try:
                    ac = json.loads(arr_json)
                except Exception:
                    ac = []
                counts = {'Easy': 0, 'Medium': 0, 'Hard': 0}
                for item in ac:
                    diff = item.get('difficulty') if isinstance(item, dict) else None
                    cnt = item.get('count', 0) if isinstance(item, dict) else 0
                    if diff is None:
                        continue
                    if diff.lower() == 'easy':
                        counts['Easy'] = cnt
                    elif diff.lower() == 'medium':
                        counts['Medium'] = cnt
                    elif diff.lower() == 'hard':
                        counts['Hard'] = cnt

                easy = int(counts.get('Easy', 0))
                medium = int(counts.get('Medium', 0))
                hard = int(counts.get('Hard', 0))
                total = easy + medium + hard
            else:
                easy = medium = hard = total = 0
        else:
            easy = medium = hard = total = 0

        import re
        rating = None
        m = re.search(r'"rating"\s*:\s*(\d+)', text)
        if m:
            rating = int(m.group(1))

        return {'easy': easy, 'medium': medium, 'hard': hard, 'total': total, 'rating': rating}
    except Exception as e:
        return {'error': f'parse_error: {e}'}


def get_leetcode_stats_alpha(username: str):
    username = username.strip()
    if not username:
        return None

    try:
        solved_url = f'{ALPHA_BASE_URL}/{username}/solved'
        solved_resp = requests.get(solved_url, timeout=20)
        solved_resp.raise_for_status()
        solved = solved_resp.json()

        easy = int(solved.get('easySolved', 0) or 0)
        medium = int(solved.get('mediumSolved', 0) or 0)
        hard = int(solved.get('hardSolved', 0) or 0)
        total = int(solved.get('solvedProblem', easy + medium + hard) or (easy + medium + hard))
    except Exception as e:
        return {'error': f'alpha_solved_error: {e}'}

    rating = None
    try:
        contest_url = f'{ALPHA_BASE_URL}/{username}/contest'
        contest_resp = requests.get(contest_url, timeout=20)
        if contest_resp.status_code == 200:
            contest = contest_resp.json()
            contest_rating = contest.get('contestRating')
            if contest_rating is not None:
                rating = round(float(contest_rating), 2)
    except Exception:
        # Keep solved counts even if contest endpoint fails
        pass

    return {'easy': easy, 'medium': medium, 'hard': hard, 'total': total, 'rating': rating}


def analyze_and_update(worksheet_name: str, dry_run: bool = False, session_obj: requests.Session = None, provider: str = 'graphql'):
    print(f"Analyzing worksheet '{worksheet_name}' (dry_run={dry_run}, provider={provider})")
    ss = connect()
    try:
        ws = ss.worksheet(worksheet_name)
    except Exception as e:
        print(f"ERROR: cannot open worksheet '{worksheet_name}': {e}")
        return

    all_values = ws.get_all_values()
    if not all_values:
        print('Sheet empty')
        return

    total_rows = len(all_values)

    results = []
    updates = []

    for r in range(2, total_rows):
        # rows in gspread are 1-based
        sheet_row = r + 1
        row = all_values[r]
        # get username from COL_LEETID if present
        username = ''
        if len(row) >= COL_LEETID:
            username = row[COL_LEETID - 1].strip()
        if not username:
            continue

        if provider == 'alpha':
            stats = get_leetcode_stats_alpha(username)
        else:
            stats = get_leetcode_stats(username, session_obj=session_obj)
        # rate-limit
        time.sleep(1)

        entry = {'row': sheet_row, 'username': username, 'stats': stats}
        results.append(entry)

        if isinstance(stats, dict):
            if 'error' in stats:
                # write placeholders and put error message in Rank
                easy = ''
                med = ''
                hard = ''
                total = ''
                rating = str(stats.get('error'))[:100]
            else:
                # prepare update values
                easy = stats.get('easy', 0)
                med = stats.get('medium', 0)
                hard = stats.get('hard', 0)
                total = stats.get('total', easy + med + hard)
                rating = stats.get('rating')

            updates.append((sheet_row, [easy, med, hard, total, rating]))

    # Save backup
    ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    backup_file = f'staff_stats_backup_{ts}.json'
    Path(backup_file).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"Backup written to {backup_file}")

    if dry_run:
        print('\nDry run — not writing to sheet. Sample results:')
        for e in results[:10]:
            print(e)
        return

    # Write updates in batch: prepare cells
    if updates:
        cell_list = []
        for row_num, values in updates:
            # Prepare range row_num and columns COL_EASY..COL_RANK
            # We'll use update to set row slice
            # Build the A1 range
            rng = gspread.utils.rowcol_to_a1(row_num, COL_EASY) + ':' + gspread.utils.rowcol_to_a1(row_num, COL_RANK)
            ws.update(range_name=rng, values=[values])
        print(f"Wrote {len(updates)} rows to sheet")
    else:
        print('No updates to apply')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--worksheet', default=DEFAULT_WORKSHEET)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--session', help='LeetCode session cookie value (LEETCODE_SESSION)')
    parser.add_argument('--provider', choices=['graphql', 'alpha'], default='graphql')
    args = parser.parse_args()
    # prepare requests session if session cookie provided
    session_token = args.session or os.environ.get('LEETCODE_SESSION')
    req_session = None
    if session_token:
        req_session = requests.Session()
        # attach cookie for leetcode.com
        req_session.cookies.set('LEETCODE_SESSION', session_token, domain='leetcode.com')

    analyze_and_update(args.worksheet, dry_run=args.dry_run, session_obj=req_session, provider=args.provider)
