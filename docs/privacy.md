# VestiAI Privacy & Image Handling

- **Explicit Consent**: Recorded before submitting any try-on job via `POST /api/v1/users/consent`.
- **EXIF Stripping**: All uploaded portraits, garments, and masks are stripped of EXIF metadata upon upload.
- **External Leffa Processing**: Images are transmitted solely over HTTPS to your connected Kaggle / Colab `franciszzj/Leffa` GPU worker during active generation.
- **Deletion**: Users can delete uploaded images (`DELETE /api/v1/uploads/{id}`) and try-on history (`DELETE /api/v1/tryons/{id}`) at any time.
