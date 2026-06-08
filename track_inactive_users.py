"""
Track Invalid and Inactive LeetCode Users
==========================================
Generates two PDF reports:
1. Invalid IDs - Users with invalid/non-existent LeetCode usernames
2. Inactive IDs - Users with no submissions in the past 2 months

Run: python track_inactive_users.py
"""

import json
import requests
from datetime import datetime, timedelta
import time
import sys
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.enums import TA_CENTER, TA_LEFT

# ============================================================================
# CONFIGURATION
# ============================================================================
CONFIG = {
    'USERS_FILE': 'users_list.json',
    'RATE_LIMIT_DELAY': 1.0,  # Seconds between API calls
    'MAX_RETRIES': 3,
    'INACTIVE_DAYS': 60,  # 2 months = ~60 days
}

# ============================================================================
# LEETCODE API FUNCTIONS
# ============================================================================
def check_user_validity_and_activity(username, max_retries=3):
    """
    Check if a LeetCode user exists and get their last submission date.
    Returns: (is_valid, last_submission_date or None, error_message or None)
    """
    url = "https://leetcode.com/graphql"
    
    query = """
    query recentAcSubmissions($username: String!, $limit: Int!) {
        recentAcSubmissionList(username: $username, limit: $limit) {
            id
            title
            timestamp
        }
    }
    """
    
    for attempt in range(max_retries):
        try:
            response = requests.post(
                url,
                json={"query": query, "variables": {"username": username, "limit": 20}},
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Check for errors (usually means invalid user)
                if data.get("errors"):
                    error_msg = data["errors"][0].get("message", "Unknown error")
                    if "not exist" in error_msg.lower() or "does not exist" in error_msg.lower():
                        return (False, None, "User does not exist")
                    return (False, None, error_msg)
                
                submissions = data.get("data", {}).get("recentAcSubmissionList")
                
                # Valid user but no submissions ever
                if submissions is None:
                    return (False, None, "User does not exist or API error")
                
                if len(submissions) == 0:
                    return (True, None, "No submissions found")
                
                # Get most recent submission date
                latest_timestamp = max(int(sub['timestamp']) for sub in submissions)
                last_submission_date = datetime.fromtimestamp(latest_timestamp)
                return (True, last_submission_date, None)
            
            if response.status_code == 429:  # Rate limited
                wait_time = 10 * (attempt + 1)
                print(f"  Rate limited, waiting {wait_time}s...")
                time.sleep(wait_time)
                continue
            
            if response.status_code == 404:
                return (False, None, "User not found (404)")
            
            return (False, None, f"HTTP {response.status_code}")
            
        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                time.sleep(5)
                continue
            return (False, None, "Timeout")
        except requests.exceptions.ConnectionError:
            if attempt < max_retries - 1:
                time.sleep(10)
                continue
            return (False, None, "Connection error")
        except Exception as e:
            return (False, None, str(e))
    
    return (False, None, "Max retries exceeded")


def load_users():
    """Load users from JSON file"""
    users_file = Path(__file__).parent / CONFIG['USERS_FILE']
    with open(users_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def scan_all_users():
    """
    Scan all users and categorize them into:
    - Invalid IDs
    - Inactive IDs (no submissions in past 2 months)
    - Active IDs
    """
    users = load_users()
    total_users = len(users)
    
    invalid_users = []
    inactive_users = []
    active_users = []
    
    cutoff_date = datetime.now() - timedelta(days=CONFIG['INACTIVE_DAYS'])
    
    print(f"\n{'='*60}")
    print(f"Scanning {total_users} users...")
    print(f"Inactive threshold: No submissions since {cutoff_date.strftime('%Y-%m-%d')}")
    print(f"{'='*60}\n")
    
    for idx, user in enumerate(users, 1):
        name = user.get('name', 'Unknown')
        leetcode_id = user.get('leetcode_id', '')
        row_index = user.get('row_index', 'N/A')
        
        if not leetcode_id or leetcode_id.strip() == '':
            invalid_users.append({
                'row_index': row_index,
                'name': name,
                'leetcode_id': '(empty)',
                'reason': 'LeetCode ID is empty'
            })
            print(f"[{idx}/{total_users}] {name}: INVALID (empty ID)")
            continue
        
        print(f"[{idx}/{total_users}] Checking {name} ({leetcode_id})...", end=' ')
        
        is_valid, last_submission, error = check_user_validity_and_activity(leetcode_id)
        
        if not is_valid:
            invalid_users.append({
                'row_index': row_index,
                'name': name,
                'leetcode_id': leetcode_id,
                'reason': error or 'Invalid user'
            })
            print(f"INVALID - {error}")
        elif last_submission is None:
            inactive_users.append({
                'row_index': row_index,
                'name': name,
                'leetcode_id': leetcode_id,
                'last_submission': 'Never',
                'days_inactive': 'N/A'
            })
            print(f"INACTIVE (Never submitted)")
        elif last_submission < cutoff_date:
            days_inactive = (datetime.now() - last_submission).days
            inactive_users.append({
                'row_index': row_index,
                'name': name,
                'leetcode_id': leetcode_id,
                'last_submission': last_submission.strftime('%Y-%m-%d'),
                'days_inactive': days_inactive
            })
            print(f"INACTIVE ({days_inactive} days)")
        else:
            active_users.append({
                'row_index': row_index,
                'name': name,
                'leetcode_id': leetcode_id,
                'last_submission': last_submission.strftime('%Y-%m-%d')
            })
            print(f"Active (Last: {last_submission.strftime('%Y-%m-%d')})")
        
        # Rate limiting
        time.sleep(CONFIG['RATE_LIMIT_DELAY'])
    
    return invalid_users, inactive_users, active_users


def create_invalid_users_pdf(invalid_users, output_path):
    """Create PDF report for invalid LeetCode IDs"""
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    elements = []
    styles = getSampleStyleSheet()
    
    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=20,
        alignment=TA_CENTER,
        spaceAfter=20,
        textColor=colors.darkred
    )
    elements.append(Paragraph("Invalid LeetCode IDs Report", title_style))
    
    # Subtitle with date
    subtitle_style = ParagraphStyle(
        'Subtitle',
        parent=styles['Normal'],
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=10,
        textColor=colors.gray
    )
    elements.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", subtitle_style))
    elements.append(Paragraph(f"Total Invalid IDs: {len(invalid_users)}", subtitle_style))
    elements.append(Spacer(1, 20))
    
    if invalid_users:
        # Table header
        table_data = [['S.No', 'Row', 'Name', 'LeetCode ID', 'Reason']]
        
        # Table rows
        for idx, user in enumerate(invalid_users, 1):
            table_data.append([
                str(idx),
                str(user['row_index']),
                user['name'][:30],  # Truncate long names
                user['leetcode_id'][:20],
                user['reason'][:30]
            ])
        
        # Create table
        table = Table(table_data, colWidths=[0.5*inch, 0.5*inch, 2*inch, 1.5*inch, 2*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkred),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        
        elements.append(table)
    else:
        elements.append(Paragraph("No invalid IDs found! All users have valid LeetCode accounts.", 
                                  styles['Normal']))
    
    doc.build(elements)
    print(f"\n✓ Invalid IDs PDF saved: {output_path}")


def create_inactive_users_pdf(inactive_users, output_path):
    """Create PDF report for inactive LeetCode users (no submissions in 2 months)"""
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    elements = []
    styles = getSampleStyleSheet()
    
    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=20,
        alignment=TA_CENTER,
        spaceAfter=20,
        textColor=colors.darkorange
    )
    elements.append(Paragraph("Inactive LeetCode Users Report", title_style))
    
    # Subtitle with date
    subtitle_style = ParagraphStyle(
        'Subtitle',
        parent=styles['Normal'],
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=10,
        textColor=colors.gray
    )
    elements.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", subtitle_style))
    elements.append(Paragraph(f"Criteria: No submissions in the past {CONFIG['INACTIVE_DAYS']} days (2 months)", subtitle_style))
    elements.append(Paragraph(f"Total Inactive Users: {len(inactive_users)}", subtitle_style))
    elements.append(Spacer(1, 20))
    
    if inactive_users:
        # Sort by days inactive (most inactive first)
        inactive_users_sorted = sorted(
            inactive_users, 
            key=lambda x: x['days_inactive'] if x['days_inactive'] != 'N/A' else 9999,
            reverse=True
        )
        
        # Table header
        table_data = [['S.No', 'Row', 'Name', 'LeetCode ID', 'Last Submission', 'Days Inactive']]
        
        # Table rows
        for idx, user in enumerate(inactive_users_sorted, 1):
            days_str = str(user['days_inactive']) if user['days_inactive'] != 'N/A' else 'Never'
            table_data.append([
                str(idx),
                str(user['row_index']),
                user['name'][:25],
                user['leetcode_id'][:18],
                user['last_submission'],
                days_str
            ])
        
        # Create table
        table = Table(table_data, colWidths=[0.5*inch, 0.5*inch, 1.8*inch, 1.4*inch, 1.2*inch, 1*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkorange),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        
        elements.append(table)
    else:
        elements.append(Paragraph("Great news! All users are active with recent submissions.", 
                                  styles['Normal']))
    
    doc.build(elements)
    print(f"✓ Inactive Users PDF saved: {output_path}")


def save_json_backup(invalid_users, inactive_users, active_users):
    """Save results to JSON for reference"""
    output_dir = Path(__file__).parent
    
    results = {
        'scan_date': datetime.now().isoformat(),
        'inactive_threshold_days': CONFIG['INACTIVE_DAYS'],
        'summary': {
            'total_users': len(invalid_users) + len(inactive_users) + len(active_users),
            'invalid_count': len(invalid_users),
            'inactive_count': len(inactive_users),
            'active_count': len(active_users)
        },
        'invalid_users': invalid_users,
        'inactive_users': inactive_users
    }
    
    json_path = output_dir / 'user_status_report.json'
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"✓ JSON backup saved: {json_path}")


def main():
    """Main function to run the user tracking scan"""
    print("\n" + "="*60)
    print("   LeetCode User Status Tracker")
    print("   Invalid & Inactive Users Detection")
    print("="*60)
    
    start_time = datetime.now()
    
    # Scan all users
    invalid_users, inactive_users, active_users = scan_all_users()
    
    # Summary
    total = len(invalid_users) + len(inactive_users) + len(active_users)
    print(f"\n{'='*60}")
    print(f"SCAN COMPLETE")
    print(f"{'='*60}")
    print(f"Total Users Scanned: {total}")
    print(f"  ✗ Invalid IDs:     {len(invalid_users)} ({100*len(invalid_users)/total:.1f}%)")
    print(f"  ⚠ Inactive Users:  {len(inactive_users)} ({100*len(inactive_users)/total:.1f}%)")
    print(f"  ✓ Active Users:    {len(active_users)} ({100*len(active_users)/total:.1f}%)")
    print(f"{'='*60}\n")
    
    # Generate PDFs
    output_dir = Path(__file__).parent
    
    invalid_pdf = output_dir / f'invalid_leetcode_ids_{datetime.now().strftime("%Y%m%d")}.pdf'
    inactive_pdf = output_dir / f'inactive_leetcode_users_{datetime.now().strftime("%Y%m%d")}.pdf'
    
    print("Generating PDF reports...")
    create_invalid_users_pdf(invalid_users, invalid_pdf)
    create_inactive_users_pdf(inactive_users, inactive_pdf)
    
    # Save JSON backup
    save_json_backup(invalid_users, inactive_users, active_users)
    
    # Time taken
    elapsed = datetime.now() - start_time
    print(f"\n✓ Total time: {elapsed.total_seconds():.1f} seconds")
    print(f"\nOutput files:")
    print(f"  1. {invalid_pdf}")
    print(f"  2. {inactive_pdf}")
    

if __name__ == "__main__":
    main()
