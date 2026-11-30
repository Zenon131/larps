
import cv2
import numpy as np
import time
import psutil
import threading
import pandas as pd
from ultralytics import YOLO
import os

class ResourceMonitor(threading.Thread):
    def __init__(self, interval=0.05):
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

def run_test(name, model, img, imgsz=640, skip_rate=1, frames=50):
    print(f"\nRunning Test: {name} (Res: {imgsz}, Skip: {skip_rate})...", end=" ")
    
    monitor = ResourceMonitor()
    monitor.start()
    
    fps_list = []
    processed_frames = 0
    
    try:
        for i in range(frames):
            start_time = time.time()
            
            # Logic for Frame Skipping
            if i % skip_rate == 0:
                # Heavy Lift: Run YOLO
                results = model(img, imgsz=imgsz, stream=True, verbose=False)
                for r in results:
                    _ = r.plot()
            else:
                # Light Lift: Simulate lightweight tracking (minimal CPU)
                # In a real scenario, we would run a KCF tracker here.
                time.sleep(0.001) 

            end_time = time.time()
            fps = 1 / (end_time - start_time)
            fps_list.append(fps)
            processed_frames += 1

    finally:
        monitor.stop()
        monitor.join()

    metrics = monitor.get_metrics()
    avg_fps = sum(fps_list) / len(fps_list) if fps_list else 0
    print("Done.")
    
    return {
        "Scenario": name,
        "Avg FPS": round(avg_fps, 2),
        "Avg CPU %": round(metrics['avg_cpu'], 2),
        "Peak CPU %": round(metrics['peak_cpu'], 2),
        "Avg RAM %": round(metrics['avg_ram'], 2),
    }

if __name__ == '__main__':
    # 1. Setup
    model_pt = YOLO('yolov8n.pt')
    
    # Export to ONNX for Quantization Test
    print("Exporting to ONNX for quantization test...")
    model_pt.export(format='onnx') 
    model_onnx = YOLO('yolov8n.onnx')

    # Generate dummy image
    img = np.random.randint(0, 256, (480, 640, 3), dtype=np.uint8)

    # 2. Define Experiments
    experiments = [
        ("Baseline (640px, .pt)", model_pt, 640, 1),
        ("Res-Scaled (320px, .pt)", model_pt, 320, 1),
        ("Quantized (640px, .onnx)", model_onnx, 640, 1),
        ("Frame-Skipped (640px, .pt, skip=3)", model_pt, 640, 3),
        ("Ultimate (320px, .onnx, skip=3)", model_onnx, 320, 3),
    ]

    results = []
    for name, model, res, skip in experiments:
        res_data = run_test(name, model, img, res, skip)
        results.append(res_data)

    # 3. Display Results
    df = pd.DataFrame(results)
    print("\n--- COMPREHENSIVE CPU OPTIMIZATION RESULTS ---")
    print(df.to_string(index=False))
    df.to_csv("cpu_optimization_results.csv", index=False)
