
import cv2
import time
import psutil
import threading
from ultralytics import YOLO

# ==========================================
# stuff that makes it work
# ==========================================
CAMERA_INDICES = [0, 1, 2] 
MODEL_PATH = 'yolov8n.pt'
INPUT_RES = 320
SKIP_RATE = 3
TARGET_CLASS = 0 
CONFIDENCE_THRESHOLD = 0.6 
# ==========================================

class ResourceMonitor(threading.Thread):
    def __init__(self, interval=0.1):
        super().__init__()
        self.interval = interval
        self.stopped = False
        self.cpu_usages = []
        self.ram_usages = []

    def run(self):
        # just watching the cpu so it doesnt explode
        while not self.stopped:
            self.cpu_usages.append(psutil.cpu_percent())
            self.ram_usages.append(psutil.virtual_memory().percent)
            time.sleep(self.interval)

    def stop(self):
        self.stopped = True

    def get_metrics(self):
        return {
            "avg_cpu": sum(self.cpu_usages) / len(self.cpu_usages) if self.cpu_usages else 0,
            "avg_ram": sum(self.ram_usages) / len(self.ram_usages) if self.ram_usages else 0,
        }

def run_face_pipeline():
    print("waking up the brain...")
    
    model = YOLO(MODEL_PATH)
    cap = None
    
    # trying to find a camera that actually works
    for idx in CAMERA_INDICES:
        print(f"checking camera {idx}...")
        cap = cv2.VideoCapture(idx)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                print(f"✅ found it at index {idx}")
                break
            cap.release()
    
    if cap is None or not cap.isOpened():
        print("❌ no camera found. maybe check your privacy settings?")
        return

    monitor = ResourceMonitor()
    monitor.start()

    frame_count = 0
    fps_list = []

    try:
        while True:
            start_time = time.time()
            ret, frame = cap.read()
            if not ret: break

            # shrinking the image so the pi doesn't cry
            resized_frame = cv2.resize(frame, (INPUT_RES, INPUT_RES))

            # skipping frames because we aren't in a hurry
            if frame_count % SKIP_RATE == 0:
                results = model(resized_frame, conf=CONFIDENCE_THRESHOLD, stream=True, verbose=False)
                
                for r in results:
                    for box in r.boxes:
                        if int(box.cls) == TARGET_CLASS:
                            b = box.xyxy[0].cpu().numpy()
                            scale = frame.shape[1] / INPUT_RES
                            cv2.rectangle(frame, (int(b[0]*scale), int(b[1]*scale)), 
                                          (int(b[2]*scale), int(b[3]*scale)), (0, 255, 0), 2)
                            cv2.putText(frame, "target: face", (int(b[0]*scale), int(b[1]*scale-10)), 
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

            end_time = time.time()
            fps = 1 / (end_time - start_time)
            fps_list.append(fps)
            frame_count += 1

            # putting the stats on the screen for the humans
            cv2.putText(frame, f"fps: {fps:.2f} | mode: optimized", (20, 50), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
            cv2.imshow("face tracking", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'): break

    finally:
        monitor.stop()
        monitor.join()
        cap.release()
        cv2.destroyAllWindows()

    metrics = monitor.get_metrics()
    print(f"\n--- stats ---\navg fps: {sum(fps_list)/len(fps_list):.2f}")
    print(f"avg cpu: {metrics['avg_cpu']:.2f}% | avg ram: {metrics['avg_ram']:.2f}%")

if __name__ == '__main__':
    run_face_pipeline()
