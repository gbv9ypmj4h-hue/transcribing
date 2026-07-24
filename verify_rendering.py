import cv2
import numpy as np
import sys
import os

def verify_staff_lines(image_path):
    if not os.path.exists(image_path):
        print(f"Error: File {image_path} not found.")
        return False

    # 画像をグレースケールで読み込み
    img = cv2.imread(image_path)
    if img is None:
        print(f"Error: Could not decode image {image_path}.")
        return False
    
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # エッジ検出 (Canny)
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    
    # ハフ変換で直線を検出
    # 五線譜は長い水平線なので、minLineLengthを長めに設定
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=100, minLineLength=100, maxLineGap=10)
    
    horizontal_lines = []
    if lines is not None:
        for line in lines:
            x1, y1, x2, y2 = line[0]
            if abs(y1 - y2) < 2:
                horizontal_lines.append(y1)
    
    # y座標でソートして、近接する5本の線のグループ（五線譜）を探す
    horizontal_lines.sort()
    staff_count = 0
    i = 0
    while i < len(horizontal_lines) - 4:
        if horizontal_lines[i+4] - horizontal_lines[i] < 50:
            staff_count += 1
            i += 5
        else:
            i += 1

    # 音符（黒い塊）の検出
    _, binary = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    note_candidate_count = 0
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        # 楽譜上の音符や度数ラベルっぽいサイズ
        if 4 < w < 40 and 4 < h < 40:
            note_candidate_count += 1

    # エラー（赤い文字）の検出
    # HSV色空間で赤色を抽出
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    
    # 画面下部（ターミナルなど）を除外して判定
    h, w, _ = hsv.shape
    roi_h = max(0, h - 200)
    hsv_roi = hsv[0:roi_h, 0:w]
    
    lower_red1 = np.array([0, 100, 100])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([160, 100, 100])
    upper_red2 = np.array([180, 255, 255])
    mask1 = cv2.inRange(hsv_roi, lower_red1, upper_red1)
    mask2 = cv2.inRange(hsv_roi, lower_red2, upper_red2)
    red_mask = mask1 + mask2
    red_pixel_count = cv2.countNonZero(red_mask)

    print(f"DEBUG: Staves={staff_count}, Notes={note_candidate_count}, RedPixels={red_pixel_count}")

    if red_pixel_count > 3000:
        print(f"❌ Failure: Error detected (Red text).")
        return False

    if staff_count >= 1 and note_candidate_count >= 1:
        print(f"✅ Success: Score detected (Staves: {staff_count}, Elements: {note_candidate_count}).")
        return True
    else:
        print(f"❌ Failure: No musical elements found. UI might be empty.")
        return False

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python verify_rendering.py <image_path>")
        sys.exit(1)
    
    success = verify_staff_lines(sys.argv[1])
    sys.exit(0 if success else 1)
