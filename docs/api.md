# VestiAI API Documentation

## Base URL
- Development: `http://localhost:8000/api/v1`
- Production: `https://api.vestiai.com/api/v1`

## Authentication
JWT Bearer tokens. Include in Authorization header:
```
Authorization: Bearer <access_token>
```

## Endpoints

### Health
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/health` | No | Root health check |
| GET | `/api/v1/health` | No | API v1 health check |

### Authentication
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/auth/register` | No | Register new user |
| POST | `/api/v1/auth/login` | No | Login and get tokens |
| GET | `/api/v1/users/me` | Yes | Get current user profile |

### Image Uploads
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/uploads/person` | Yes | Upload person photo |
| POST | `/api/v1/uploads/garment` | Yes | Upload garment image |

### Products
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/v1/products` | No | Browse product catalogue |
| GET | `/api/v1/products/{id}` | No | Get product details |

### Try-On
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/tryons` | Yes | Create try-on job |
| GET | `/api/v1/tryons/{id}` | Yes | Get job status/result |
| GET | `/api/v1/tryons` | Yes | List user's try-on history |
| DELETE | `/api/v1/tryons/{id}` | Yes | Delete a try-on record |

### Admin
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/v1/admin/analytics` | Admin | Usage and cost analytics |

## Try-On Request
```json
{
  "person_image_id": "uuid",
  "garment_image_id": "uuid",
  "product_id": "uuid (optional)",
  "category": "shirt",
  "resolution": "720p"
}
```

## Try-On Response
```json
{
  "id": "uuid",
  "status": "queued",
  "message": "Your virtual try-on is being prepared."
}
```

## Job Statuses
- `queued` — Job created, waiting for worker
- `processing` — Worker is generating the image
- `completed` — Image generated and stored
- `failed` — Generation failed (error message provided)
- `cancelled` — Job was cancelled by user
