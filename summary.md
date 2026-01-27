# Project Summary: WorkSafe Vision

WorkSafe Vision is an AI-powered web application focused on enhancing safety at construction sites by automatically detecting Personal Protective Equipment (PPE) on workers. The system leverages a deep learning model (YOLO) trained on a comprehensive construction site safety image dataset to identify whether workers are wearing essential safety gear such as helmets, vests, and gloves.

## Key Features
- **Automated PPE Detection:** Upload images to the web app and receive instant feedback on PPE compliance for each detected person.
- **User-Friendly Interface:** Built with Streamlit, the app offers an intuitive and interactive experience for safety managers and site supervisors.
- **Custom Trained Model:** Utilizes a YOLO-based model trained on a large, labeled dataset specific to construction site scenarios.
- **Deployment Ready:** The application can be run locally or accessed via a live deployment for real-time use.

## How It Works
1. **Image Upload:** Users upload images of construction sites through the web interface.
2. **Detection:** The backend model processes the image, detecting workers and checking for the presence of PPE.
3. **Results:** The app displays the image with bounding boxes and labels indicating detected PPE items, highlighting any missing equipment.

## Use Cases
- Monitoring safety compliance on construction sites
- Assisting safety officers in real-time PPE checks
- Generating reports for safety audits

## Technologies Used
- **Streamlit:** For building the web application interface
- **YOLO (You Only Look Once):** For real-time object detection
- **Python:** Core programming language
- **Ultralytics:** For model training and inference

## Dataset
The model is trained on the Construction Site Safety Image Dataset, which contains thousands of labeled images representing various PPE scenarios. This ensures robust detection performance in real-world conditions.

## Impact
WorkSafe Vision helps construction companies and safety professionals automate the process of PPE monitoring, reducing manual effort and improving overall site safety.
