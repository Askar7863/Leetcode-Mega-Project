import requests
from datetime import datetime, timedelta
import json

usernames_to_check = ['NITHIVALAVAN', 'AKASSH_M', 'Harshan-coder']
url = 'https://leetcode.com/graphql'

# Get submission calendar for 2025
query = '''
query userProfileCalendar($username: String!, $year: Int) {
    matchedUser(username: $username) {
        userCalendar(year: $year) {
            activeYears
            streak
            totalActiveDays
            submissionCalendar
        }
    }
}
'''

# Define week ranges
week1_start = datetime(2025, 12, 1)
weeks = {}
for w in range(1, 10):
    start = week1_start + timedelta(weeks=w-1)
    end = start + timedelta(days=7)
    weeks[w] = (start, end)

for username in usernames_to_check:
    print(f"\n{'='*60}")
    print(f"=== Checking {username}'s submission calendar ===")
    print(f"{'='*60}\n")

    # Collect from both 2025 and 2026
    all_subs = {}
    for year in [2025, 2026]:
        response = requests.post(url, json={
            'query': query,
            'variables': {'username': username, 'year': year}
        })
        data = response.json()
        if 'data' in data and data['data']['matchedUser']:
            calendar = data['data']['matchedUser']['userCalendar']
            if calendar.get('submissionCalendar'):
                sub_cal = json.loads(calendar['submissionCalendar'])
                all_subs.update(sub_cal)

    # Count by week
    week_counts = {w: 0 for w in range(1, 10)}
    
    for ts, count in all_subs.items():
        dt = datetime.fromtimestamp(int(ts))
        for w, (start, end) in weeks.items():
            if start <= dt < end:
                week_counts[w] += count
                break

    print(f"Problems per week (from calendar API):")
    for w in range(1, 10):
        start, end = weeks[w]
        print(f"  Week {w} ({start.strftime('%b %d')} - {end.strftime('%b %d')}): {week_counts[w]} submissions")
