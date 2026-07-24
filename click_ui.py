import pyautogui
import sys
import time

def click_at(x, y):
    print(f"Clicking at ({x}, {y})...")
    # 座標に移動してクリック
    # pyautogui.moveTo(x, y, duration=0.2)
    pyautogui.click(x, y)
    print("Clicked.")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python click_ui.py <x> <y>")
        sys.exit(1)
    
    try:
        x = int(sys.argv[1])
        y = int(sys.argv[2])
        # アプリにフォーカスが戻る時間を確保
        time.sleep(1)
        click_at(x, y)
    except ValueError:
        print("Error: x and y must be integers.")
        sys.exit(1)
