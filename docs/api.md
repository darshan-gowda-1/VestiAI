# VestiAI API Documentation

## Base URL
- Development: `http://localhost:8000/api/v1`

## Key Endpoints

### Image Uploads
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/uploads/person` | Yes | Upload portrait image |
| POST | `/api/v1/uploads/garment` | Yes | Upload garment reference |
| POST | `/api/v1/uploads/mask` | Yes | Upload optional binary mask PNG/JPG |

### External CatVTON GPU / ComfyUI Bridge
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/v1/system/status` | No | Active CatVTON worker / bridge metadata |
| POST | `/api/v1/system/remote-gpu` | Yes | Probe & activate Direct Worker or ComfyUI URL |
| DELETE | `/api/v1/system/remote-gpu` | Yes | Disconnect remote CatVTON GPU |

### Try-On (`POST /api/v1/tryons`)
```json
{
  "person_image_id": "uuid",
  "garment_image_id": "uuid",
  "mask_image_id": "uuid (optional)",
  "product_id": "uuid (optional)",
  "category": "jacket",
  "resolution": "720p",
  "mask_grow": 25,
  "steps": 40,
  "cfg": 2.5,
  "mixed_precision": "fp16",
  "seed": 42
}
```
