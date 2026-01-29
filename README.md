# LeetCode Daily Update Automation

Automatically updates the Google Sheet with daily LeetCode problem counts for all 335 users.

## 📁 Project Structure

```
Mega Project-Leet code/
├── daily_auto_update_v2.py      # Main automation script (runs at 6 AM)
├── setup_scheduler_v2.py        # Sets up Windows Task Scheduler
├── analyze_sheet_structure.py   # Diagnostic tool to check sheet status
├── users_list.json              # User data (335 users)
├── mega-project-leetcode-*.json # Google API credentials
├── .venv/                       # Python virtual environment
└── logs/                        # Execution logs
```

## 🚀 Quick Start

### Run Daily Update Manually
```powershell
cd "C:\Users\mugam\Desktop\Mega Project-Leet code"
.\.venv\Scripts\python.exe daily_auto_update_v2.py
```

### Set Up Automatic Daily Updates (6 AM)
```powershell
# Run as Administrator
.\.venv\Scripts\python.exe setup_scheduler_v2.py
```

### Check Sheet Status
```powershell
.\.venv\Scripts\python.exe analyze_sheet_structure.py
```

## ⚙️ Task Scheduler Commands

| Action | Command |
|--------|---------|
| View task | `schtasks /Query /TN LeetCode_Daily_Update_6AM /V` |
| Run now | `schtasks /Run /TN LeetCode_Daily_Update_6AM` |
| Delete task | `schtasks /Delete /TN LeetCode_Daily_Update_6AM /F` |
| Open GUI | `taskschd.msc` |

## 📊 What It Does

1. Runs daily at 6:00 AM
2. Fetches yesterday's LeetCode submissions for each user
3. Counts problems by difficulty (Easy, Medium, Hard)
4. Updates the Google Sheet with the data
5. Logs everything to `logs/` folder

## 📝 Logs

Logs are saved as: `logs/daily_update_YYYYMMDD_HHMMSS.log`
