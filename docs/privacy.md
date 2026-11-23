# VestiAI Privacy & Security Documentation

## Data Classification
- **Customer Photos**: Sensitive personal content (biometric-adjacent)
- **Generated Images**: AI-generated derivative works
- **Account Data**: Standard PII (email, name)
- **API Keys**: Secret credentials

## Third-Party AI Processing
VestiAI sends customer photographs to **Decart** (Lucy Image 2) for AI-based image editing.

### Pre-Launch Requirements
Before accepting real customer photos in production:
1. Review Decart's current API Terms of Service
2. Review Decart's Data Processing Agreement (DPA)
3. Get written clarification on:
   - Whether submitted images may be used for model training
   - Whether opt-out is available
   - Image retention period
   - Deletion request process
4. Document findings and update privacy policy accordingly

### Customer Consent
- Explicit consent required before first image upload
- Consent recorded in `consent_records` table with policy version
- Consent revocation mechanism available
- Clear explanation that photos are sent to third-party AI service

## Security Controls
- Decart API key: server-side environment variable only
- R2 credentials: server-side only
- Database credentials: server-side only
- All storage: private buckets with signed URLs (short expiry)
- Passwords: bcrypt hashing (cost factor 12)
- Authentication: JWT with expiration
- File validation: MIME type + file signature + dimension checks
- Rate limiting on uploads and generations
- Ownership verification on every resource access
- CORS restricted to frontend origin
- HTTPS enforced in production
- No logging of: raw images, API keys, passwords, signed URLs
- Audit trail for admin actions

## Image Retention
- Person photos: retained until user requests deletion
- Generated results: retained until user requests deletion
- Temporary uploads: auto-deleted after 24 hours
- Account deletion: cascades to all user images and records

## Compliance Notes
- Generated images are AI previews, not guaranteed product replicas
- No body measurement claims
- No sizing guarantees
- Clear "AI Generated" labeling on all results
