"""
Test LeetCode Contest History API
==================================
Explore how to fetch historical contest ratings from LeetCode
"""

import requests
import json
from datetime import datetime

def fetch_contest_history(username):
    """
    Fetch user's contest participation history from LeetCode.
    Returns list of contests with ratings after each contest.
    """
    url = "https://leetcode.com/graphql"
    
    query = """
    query userContestRankingInfo($username: String!) {
        userContestRanking(username: $username) {
            attendedContestsCount
            rating
            globalRanking
        }
        userContestRankingHistory(username: $username) {
            attended
            rating
            ranking
            contest {
                title
                startTime
            }
        }
    }
    """
    
    try:
        response = requests.post(
            url,
            json={"query": query, "variables": {"username": username}},
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            return data.get("data", {})
        else:
            print(f"HTTP Error: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"Error: {e}")
        return None


def analyze_contest_history(username):
    """Analyze and display contest history for a user"""
    print(f"\n{'='*60}")
    print(f"Contest History for: {username}")
    print(f"{'='*60}\n")
    
    data = fetch_contest_history(username)
    
    if not data:
        print("Failed to fetch data")
        return
    
    # Current ranking info
    ranking_info = data.get("userContestRanking")
    if ranking_info:
        print(f"Current Rating: {ranking_info.get('rating')}")
        print(f"Contests Attended: {ranking_info.get('attendedContestsCount')}")
        print(f"Global Ranking: {ranking_info.get('globalRanking')}")
    
    # Contest history
    history = data.get("userContestRankingHistory", [])
    
    if not history:
        print("\nNo contest history found")
        return
    
    print(f"\n{'='*60}")
    print("Contest History (Most Recent First):")
    print(f"{'='*60}")
    
    # Filter attended contests and sort by date
    attended_contests = []
    for entry in history:
        if entry.get("attended"):
            contest = entry.get("contest", {})
            title = contest.get("title", "Unknown")
            start_time = contest.get("startTime")
            rating = entry.get("rating")
            ranking = entry.get("ranking")
            
            if start_time:
                date = datetime.fromtimestamp(start_time)
                attended_contests.append({
                    "title": title,
                    "date": date,
                    "rating": rating,
                    "ranking": ranking,
                    "timestamp": start_time
                })
    
    # Sort by date descending
    attended_contests.sort(key=lambda x: x["timestamp"], reverse=True)
    
    print(f"\nTotal Attended Contests: {len(attended_contests)}")
    print(f"\n{'Title':<35} {'Date':<12} {'Rating':<10} {'Rank'}")
    print("-" * 70)
    
    for contest in attended_contests[:20]:  # Show last 20
        print(f"{contest['title']:<35} {contest['date'].strftime('%Y-%m-%d'):<12} {contest['rating']:<10} {contest['ranking']}")
    
    # Analyze weekly contest numbers
    print(f"\n{'='*60}")
    print("Weekly Contest Number Analysis:")
    print(f"{'='*60}")
    
    for contest in attended_contests[:15]:
        title = contest['title']
        if 'Weekly Contest' in title:
            # Extract contest number
            try:
                num = int(title.split()[-1])
                print(f"  {title}: Contest #{num} on {contest['date'].strftime('%Y-%m-%d')}")
            except:
                pass
    
    return attended_contests


if __name__ == "__main__":
    # Test with a few users
    test_users = ["tharun_2k5", "Lathikav", "Badrinathan_tv"]
    
    for user in test_users:
        analyze_contest_history(user)
        print("\n" + "="*80 + "\n")
