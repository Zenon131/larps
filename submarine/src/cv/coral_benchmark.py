import cv2
import time
import psutil
import threading
import pandas as pd
from ultralytics import YOLO

class ResourceMonitor(threading.Thread):
    """Background thread to monitor CPU and RAM usage."""
    def __init__(self, interval=0.1):
        super().__init__()
        self.interval = interval
        self.stopped = False
        self.cpu_usages = []
        self.ram_usages = []

    def run(self):
        while not self.stopped:
            self.cpu_usages.append(psutil.cpu_percent())
            self.ram_usages.append(psutil.virtual_memory().percent)
            time.sleep(self.interval)

    def stop(self):
        self.stopped = True

    def get_metrics(self):
        return {
            "avg_cpu": sum(self.cpu_usages) / len(self.cpu_usages) if self.cpu_usages else 0,
            "peak_cpu": max(self.cpu_usages) if self.cpu_usages else 0,
            "avg_ram": sum(self.ram_usages) / len(self.ram_usages) if self.ram_usages else 0,
            "peak_ram": max(self.ram_usages) if self.ram_usages else 0,
        }

def run_coral_benchmark(video_source=0, model_path='yolov8n.pt'):
    # 1. Load Model
    print(f"Loading model: {model_path}...")
    model = YOLO(model_path) 
    
    # 2. Initialize Video
    cap = cv2.VideoCapture(video_source)
    if not cap.isOpened():
        print("Error: Could not open video source. If using a webcam, ensure it is connected.")
        return

    # 3. Start Resource Monitoring
    monitor = ResourceMonitor()
    monitor.start()

    fps_list = []
    frame_count = 0
    
    print("Starting benchmark... Press 'q' to stop.")

    try:
        while True:
            start_time = time.time()
            
            ret, frame = cap.read()
            if not ret:
                print("End of video stream.")
                break

            # Run YOLOv8 Inference
            results = model(frame, stream=True, verbose=False)
            
            for r in results:
                annotated_frame = r.plot() 

            # Calculate FPS
            end_time = time.time()
            fps = 1 / (end_time - start_time)
            fps_list.append(fps)
            frame_count += 1

            # Overlay Metrics on Video
            cv2.putText(annotated_frame, f"FPS: {fps:.2f}", (20, 50), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            cv2.imshow("Coral Reef Detection Benchmark", annotated_frame)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        # Stop monitor and release resources
        monitor.stop()
        monitor.join()
        cap.release()
        cv2.destroyAllWindows()

    # 4. Final Analysis
    metrics = monitor.get_metrics()
    avg_fps = sum(fps_list) / len(fps_list) if fps_list else 0
    
    report = {
        "Total Frames": frame_count,
        "Average FPS": round(avg_fps, 2),
        "Average CPU %": round(metrics['avg_cpu'], 2),
        "Peak CPU %": round(metrics['peak_cpu'], 2),
        "Average RAM %": round(metrics['avg_ram'], 2),
        "Peak RAM %": round(metrics['peak_ram'], 2),
    }

    print("\n--- Benchmark Results ---")
    for k, v in report.items():
        print(f"{k}: {v}")

    # Save to CSV for the Technical Report
    df = pd.DataFrame([report])
    df.to_csv("coral_benchmark_results.csv", index=False)
    print("\nResults saved to coral_benchmark_results.csv")

if __name__ == "__main__":
    # 0 for webcam, or 'path/to/video.mp4' for a file
    run_coral_benchmark(video_source=0)
