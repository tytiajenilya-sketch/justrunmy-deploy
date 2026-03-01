"""
Bot instance manager to prevent multiple instances
"""

import os
import sys
import time
import subprocess

def check_bot_instance():
    """Check if bot is already running"""
    try:
        # Try to create lock file
        lock_file = "bot.lock"
        
        if os.path.exists(lock_file):
            # Try to read the lock file
            try:
                with open(lock_file, 'r') as f:
                    content = f.read().strip()
                    if content.isdigit():
                        pid = int(content)
                        # Check if process is still running using Windows tasklist
                        try:
                            # On Windows, use tasklist to check if process exists
                            result = subprocess.run(['tasklist', '/FI', f'PID eq {pid}'], 
                                                  capture_output=True, text=True, timeout=5)
                            if str(pid) in result.stdout:
                                print(f"🤖 Bot is already running with PID {pid}")
                                print("❌ Please stop the current instance first")
                                return False
                            else:
                                # Process doesn't exist, remove the lock file
                                os.remove(lock_file)
                                return True
                        except (subprocess.TimeoutExpired, subprocess.SubprocessError):
                            # Error checking process, assume it doesn't exist
                            os.remove(lock_file)
                            return True
                    else:
                        # Lock file exists but doesn't contain a valid PID
                        os.remove(lock_file)
                        return True
            except (OSError, IOError):
                # Can't read lock file, remove it and continue
                try:
                    os.remove(lock_file)
                except:
                    pass
                return True
        
        # Create lock file with current PID
        with open(lock_file, 'w') as f:
            f.write(str(os.getpid()))
        
        return True
        
    except Exception as e:
        print(f"Error checking bot instance: {e}")
        return True

def release_bot_lock():
    """Release the bot lock file"""
    try:
        lock_file = "bot.lock"
        if os.path.exists(lock_file):
            os.remove(lock_file)
    except Exception as e:
        print(f"Error releasing lock: {e}")

if __name__ == "__main__":
    if not check_bot_instance():
        sys.exit(1)
