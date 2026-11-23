# VestiAI Database Schema

## Entity-Relationship Overview

```
users 1──* user_images
users 1──* tryon_jobs 1──1 tryon_results
users 1──* usage_records
users 1──* consent_records
users 1──* orders 1──* order_items
users 1──* wishlists

categories 1──* products 1──* product_images
products 1──* tryon_jobs
products 1──* order_items
products 1──* wishlists

tryon_jobs 1──1 usage_records
```

## Tables

### users
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK, default gen |
| name | VARCHAR(255) | NOT NULL |
| email | VARCHAR(255) | UNIQUE, NOT NULL |
| password_hash | VARCHAR(255) | NOT NULL |
| role | ENUM(user, admin) | DEFAULT 'user' |
| is_active | BOOLEAN | DEFAULT true |
| created_at | TIMESTAMPTZ | DEFAULT now() |
| updated_at | TIMESTAMPTZ | DEFAULT now() |

### user_images
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| user_id | UUID | FK → users |
| storage_key | VARCHAR(500) | NOT NULL |
| image_type | ENUM(person, garment) | NOT NULL |
| original_filename | VARCHAR(255) | |
| content_type | VARCHAR(50) | |
| size_bytes | INTEGER | |
| width | INTEGER | |
| height | INTEGER | |
| created_at | TIMESTAMPTZ | DEFAULT now() |

### categories
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| name | VARCHAR(100) | NOT NULL |
| slug | VARCHAR(100) | UNIQUE, NOT NULL |
| description | TEXT | |
| created_at | TIMESTAMPTZ | DEFAULT now() |

### products
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| name | VARCHAR(255) | NOT NULL |
| description | TEXT | |
| category_id | UUID | FK → categories |
| price | DECIMAL(10,2) | |
| status | ENUM(active, draft, archived) | DEFAULT 'draft' |
| created_at | TIMESTAMPTZ | DEFAULT now() |
| updated_at | TIMESTAMPTZ | DEFAULT now() |

### product_images
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| product_id | UUID | FK → products |
| storage_key | VARCHAR(500) | NOT NULL |
| is_primary | BOOLEAN | DEFAULT false |
| sort_order | INTEGER | DEFAULT 0 |
| created_at | TIMESTAMPTZ | DEFAULT now() |

### tryon_jobs
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| user_id | UUID | FK → users |
| person_image_id | UUID | FK → user_images |
| garment_image_id | UUID | FK → user_images, nullable |
| product_id | UUID | FK → products, nullable |
| category | VARCHAR(50) | NOT NULL |
| status | ENUM(queued, processing, completed, failed, cancelled) | DEFAULT 'queued' |
| provider | VARCHAR(50) | |
| model_name | VARCHAR(100) | |
| resolution | VARCHAR(10) | |
| prompt_version | VARCHAR(20) | |
| error_category | VARCHAR(100) | |
| error_message | TEXT | |
| queued_at | TIMESTAMPTZ | DEFAULT now() |
| started_at | TIMESTAMPTZ | |
| completed_at | TIMESTAMPTZ | |
| created_at | TIMESTAMPTZ | DEFAULT now() |

### tryon_results
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| job_id | UUID | FK → tryon_jobs, UNIQUE |
| result_storage_key | VARCHAR(500) | NOT NULL |
| generation_time_ms | INTEGER | |
| provider_request_id | VARCHAR(255) | |
| created_at | TIMESTAMPTZ | DEFAULT now() |

### usage_records
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| user_id | UUID | FK → users |
| job_id | UUID | FK → tryon_jobs, UNIQUE |
| model_cost | DECIMAL(10,4) | NOT NULL |
| currency | VARCHAR(3) | DEFAULT 'USD' |
| created_at | TIMESTAMPTZ | DEFAULT now() |

### consent_records
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| user_id | UUID | FK → users |
| consent_type | VARCHAR(50) | NOT NULL |
| policy_version | VARCHAR(20) | NOT NULL |
| accepted_at | TIMESTAMPTZ | DEFAULT now() |
| revoked_at | TIMESTAMPTZ | |

### orders
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| user_id | UUID | FK → users |
| status | ENUM(pending, confirmed, shipped, delivered, cancelled) | DEFAULT 'pending' |
| total_amount | DECIMAL(10,2) | NOT NULL |
| created_at | TIMESTAMPTZ | DEFAULT now() |
| updated_at | TIMESTAMPTZ | DEFAULT now() |

### order_items
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| order_id | UUID | FK → orders |
| product_id | UUID | FK → products |
| quantity | INTEGER | NOT NULL |
| unit_price | DECIMAL(10,2) | NOT NULL (snapshot) |
| created_at | TIMESTAMPTZ | DEFAULT now() |

### wishlists
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| user_id | UUID | FK → users |
| product_id | UUID | FK → products |
| created_at | TIMESTAMPTZ | DEFAULT now() |
| UNIQUE(user_id, product_id) | | |
