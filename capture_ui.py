import os
import time
from pathlib import Path

def trigger_native_screenshot():
    trigger_file = Path(".gemini-capture-trigger")
    
    # Create the trigger file
    trigger_file.touch()
    print("Triggered native screenshot...")
    
    # Wait for the file to be deleted by Electron (signaling capture started)
    # and then wait a bit more for the file to be saved.
    # The native screenshot is saved to the 'current directory' in Electron.
    # In App.tsx, setCurrentPath is called with memoPath.
    
    time.sleep(3)
    
    print("Check your 'Memo' directory or the project root for the latest Screenshot_*.png")

if __name__ == "__main__":
    trigger_native_screenshot()
