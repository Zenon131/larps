
import cv2
import numpy as np
import time
import psutil
import threading
import pandas as pd
from ultralytics import YOLO
import os

class ResourceMonitor(threading.Thread):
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

def run_coral_benchmark_headless(model_path='yolov8n.pt', frames=50):
    print(f"Loading model: {model_path}...")
    model = YOLO(model_path) 
    
    # Generate dummy image in memory instead of writing to disk to avoid path issues
    print("Generating dummy image in memory...")
    img = np.random.randint(0, 256, (480, 640, 3), dtype=np.uint8)

    monitor = ResourceMonitor()
    monitor.start()

    fps_list = []
    
    print(f"Starting headless benchmark for {frames} frames...")

    try:
        for i in range(frames):
            start_time = time.time()
            
            results = model(img, stream=True, verbose=False)
            for r in results:
                _ = r.plot() 

            end_time = time.time()
            fps = 1 / (end_time - start_time)
            fps_list.append(fps)

    finally:
        monitor.stop()
        monitor.join()

    metrics = monitor.get_metrics()
    avg_fps = sum(fps_list) / len(fps_list) if fps_list else 0
    
    report = {
        "Total Frames": frames,
        "Average FPS": round(avg_fps, 2),
        "Average CPU %": round(metrics['avg_cpu'], 2),
        "Peak CPU %": round(metrics['peak_cpu'], 2),
        "Average RAM %": round(metrics['avg_ram'], 2),
        "Peak RAM %": round(metrics['peak_ram'], 2),
    }

    print("\n--- Mac Headless Benchmark Results ---")
    for k, v in report.items():
        print(f"{k}: {v}")
    
    return report

if __name__ == '__main__':
    run_coral_benchmark_headless()
