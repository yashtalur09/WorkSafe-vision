# Piper voice models

Place your Piper voice files here (offline):

- `voice.onnx`
- `voice.onnx.json`

Then set in the project `.env`:

- `VISIONARMOR_PIPER_MODEL_PATH=models/piper/voice.onnx`
- `VISIONARMOR_PIPER_CONFIG_PATH=models/piper/voice.onnx.json` (optional; defaults to `<model_path>.json`)
