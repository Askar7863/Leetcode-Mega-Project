"""
Windows Task Scheduler Setup v2.0
=================================
Creates a scheduled task to run daily_auto_update_v2.py at 6:00 AM

Run this script as Administrator for best results.
"""

import subprocess
import sys
from pathlib import Path
import os
import getpass

def get_script_paths():
    """Get paths for the scripts"""
    current_dir = Path(__file__).parent.absolute()
    python_exe = current_dir / ".venv" / "Scripts" / "python.exe"
    
    # Fallback to system Python if venv not found
    if not python_exe.exists():
        python_exe = Path(sys.executable)
    
    script_path = current_dir / "daily_auto_update_v2.py"
    batch_file = current_dir / "run_daily_update.bat"
    
    return current_dir, python_exe, script_path, batch_file

def create_batch_file():
    """Create a batch file to run the Python script"""
    current_dir, python_exe, script_path, batch_file = get_script_paths()
    
    batch_content = f'''@echo off
REM LeetCode Daily Update - Auto-generated batch file
REM Runs daily at 6:00 AM via Windows Task Scheduler

cd /d "{current_dir}"
"{python_exe}" "{script_path}"

REM Log exit code
echo Exit Code: %ERRORLEVEL% >> "{current_dir}\\logs\\batch_execution.log"
'''
    
    with open(batch_file, 'w') as f:
        f.write(batch_content)
    
    print(f"✅ Created batch file: {batch_file}")
    return batch_file

def create_scheduled_task(batch_file):
    """Create Windows scheduled task"""
    task_name = "LeetCode_Daily_Update_6AM"
    
    # Delete existing task if present
    try:
        subprocess.run(
            ['schtasks', '/Delete', '/TN', task_name, '/F'],
            capture_output=True, check=False
        )
    except:
        pass
    
    # Create new task
    # /SC DAILY - Run daily
    # /ST 06:00 - Start time 6:00 AM
    # /RI 60 - If missed, retry every 60 minutes
    # /DU 0023:59 - Duration (almost 24 hours to allow retries)
    
    command = [
        'schtasks', '/Create',
        '/SC', 'DAILY',
        '/TN', task_name,
        '/TR', f'"{batch_file}"',
        '/ST', '06:00',
        '/F',  # Force overwrite
        '/RL', 'HIGHEST',  # Run with highest privileges
    ]
    
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        print(f"\n✅ Scheduled task created successfully!")
        print(f"   Task Name: {task_name}")
        print(f"   Schedule: Daily at 6:00 AM")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Failed to create scheduled task:")
        print(f"   Error: {e.stderr}")
        print("\n💡 Try running this script as Administrator")
        return False

def verify_task():
    """Verify the scheduled task"""
    task_name = "LeetCode_Daily_Update_6AM"
    
    try:
        result = subprocess.run(
            ['schtasks', '/Query', '/TN', task_name, '/FO', 'LIST', '/V'],
            capture_output=True, text=True, check=True
        )
        print("\n📋 Task Details:")
        # Parse and show key info
        for line in result.stdout.split('\n'):
            if any(k in line for k in ['Task Name', 'Status', 'Next Run Time', 'Schedule Type', 'Start Time']):
                print(f"   {line.strip()}")
        return True
    except:
        print("\n⚠️ Could not verify task")
        return False

def test_run():
    """Test run the script manually"""
    current_dir, python_exe, script_path, _ = get_script_paths()
    
    print("\n🧪 Testing script execution...")
    print(f"   Python: {python_exe}")
    print(f"   Script: {script_path}")
    
    response = input("\nRun test now? (yes/no): ")
    if response.lower() == 'yes':
        os.chdir(current_dir)
        subprocess.run([str(python_exe), str(script_path)])

def main():
    print("=" * 70)
    print("WINDOWS TASK SCHEDULER SETUP v2.0")
    print("=" * 70)
    print(f"\nThis will create a scheduled task to run at 6:00 AM daily.")
    print(f"Current user: {getpass.getuser()}")
    
    # Check if running as admin
    try:
        is_admin = os.getuid() == 0
    except AttributeError:
        import ctypes
        is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
    
    if is_admin:
        print("✅ Running as Administrator")
    else:
        print("⚠️  NOT running as Administrator (may have limited functionality)")
    
    response = input("\nProceed with setup? (yes/no): ")
    if response.lower() != 'yes':
        print("❌ Cancelled")
        return
    
    print("\n" + "-" * 70)
    print("STEP 1: Creating batch file...")
    print("-" * 70)
    batch_file = create_batch_file()
    
    print("\n" + "-" * 70)
    print("STEP 2: Creating scheduled task...")
    print("-" * 70)
    if create_scheduled_task(batch_file):
        print("\n" + "-" * 70)
        print("STEP 3: Verifying task...")
        print("-" * 70)
        verify_task()
    
    print("\n" + "=" * 70)
    print("SETUP COMPLETE")
    print("=" * 70)
    print("""
📌 MANAGEMENT COMMANDS:

   View task:
   > schtasks /Query /TN LeetCode_Daily_Update_6AM /V

   Run manually:
   > schtasks /Run /TN LeetCode_Daily_Update_6AM

   Delete task:
   > schtasks /Delete /TN LeetCode_Daily_Update_6AM /F

   View in GUI:
   > taskschd.msc
""")
    
    # Offer test run
    test_run()

if __name__ == "__main__":
    main()
