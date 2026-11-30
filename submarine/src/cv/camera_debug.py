
import cv2

def test_cameras():
    print("--- Camera Hardware Diagnostic ---")
    found = False
    for i in range(5):
        print(f"Testing Index {i}...", end=" ")
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                print(f"✅ SUCCESS! Resolution: {frame.shape[1]}x{frame.shape[0]}")
                found = True
            else:
                print("⚠️ Opened, but no frame captured (Check Permissions).")
        else:
            print("❌ Device not found.")
        cap.release()
    
    if not found:
        print("\nNo working cameras found. Please check System Settings -> Privacy -> Camera.")
    else:
        print("\nSuccess! Use the index marked with ✅ in your scripts.")

if __name__ == '__main__':
    test_cameras()
