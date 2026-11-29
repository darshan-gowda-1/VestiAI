# VestiAI API Reference

Base URL: `http://127.0.0.1:8000/api/v1`

## System & GPU Connection
- `GET /system/status` — Returns active provider (`leffa_remote` or `mock` in pytest), `model` (`franciszzj-leffa`), and connected GPU status.
- `POST /system/remote-gpu` — Validates URL against SSRF, probes `/health` on the Kaggle/Colab Leffa worker, and stores connection metadata.
- `DELETE /system/remote-gpu` — Disconnects the external Leffa GPU worker.

## Uploads
- `POST /uploads/person` — Upload EXIF-normalized person portrait.
- `POST /uploads/garment` — Upload EXIF-normalized garment reference.
- `POST /uploads/mask` — Upload optional lossless grayscale PNG mask.

## Try-On Jobs
- `POST /tryons` — Create a Leffa try-on job:
  - `person_image_id`, `garment_image_id` or `product_id`, optional `mask_image_id`
  - `category`: `tshirt | shirt | jacket | dress | trousers | skirt`
  - `resolution`: `480p | 720p`
  - `leffa_model_type`: `auto | viton_hd | dress_code`
  - `ref_acceleration`: `boolean` (default `false`)
  - `repaint`: `boolean` (default `false`)
  - `preprocess_garment`: `boolean` (default `false`)
  - `steps`: `10..80` (default `35`)
  - `scale`: `0.0..14.0` (default `2.5`)
  - `seed`: `-1..2147483647` (default `42`)
- `GET /tryons/{job_id}` — Poll status and retrieve generated image URL.
