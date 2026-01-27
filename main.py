from ultralytics import YOLO  
  
# Load trained model  
model = YOLO("models/best.pt")  
  
# Run evaluation on the dataset  
metrics = model.val(  
    data="data.yaml",   # path to your dataset config  
    split="test",       # evaluate on test set  
    imgsz=640,  
    batch=8,  
    conf=0.25  
)  
  
# Print main metrics  
print("Precision:", metrics.box.p)  
print("Recall:", metrics.box.r)  
print("mAP@0.5:", metrics.box.map50)  
print("mAP@0.5:0.95:", metrics.box.map)  
  
# Per-class AP values  
print("\nPer-class AP:")  
for cls, ap in zip(metrics.names.values(), metrics.box.maps):  
    print(f"{cls}: {ap}")