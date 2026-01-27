# Offline translation models (Argos Translate)

WorkSafe Vision can translate the spoken instruction text **offline** before TTS.

This uses **Argos Translate** language packages (`.argosmodel`).

## Where to put packages

Copy your `.argosmodel` files into this folder:

- `models/translate/`

Example (names vary):
- `translate-en_hi-*.argosmodel` (English → Hindi)

Common mistake:
- `translate-hi_en-*.argosmodel` is Hindi → English (wrong direction for voice translation)

## How it is used

- Voice endpoint accepts: `GET /voice/instruction?...&lang=hi`
- If the required offline translation package is not installed, the endpoint will return a helpful error.

## Notes

- No internet is required **at runtime**.
- You must provide the `.argosmodel` packages locally.
