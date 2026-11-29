/**
 * VestiAI Shared TypeScript Types
 */

export type GarmentCategory =
  | "tshirt"
  | "shirt"
  | "jacket"
  | "dress"
  | "trousers"
  | "skirt";

export type Resolution = "480p" | "720p";

export type JobStatus =
  | "queued"
  | "processing"
  | "completed"
  | "failed"
  | "cancelled";

export type UserRole = "user" | "admin";

export type ImageType = "person" | "garment" | "mask";

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  createdAt: string;
}

export interface UserImage {
  id: string;
  userId: string;
  storageKey: string;
  imageType: ImageType;
  originalFilename?: string;
  contentType: string;
  sizeBytes: number;
  width?: number;
  height?: number;
  url?: string;
  createdAt: string;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
  description?: string;
}

export interface Product {
  id: string;
  name: string;
  description?: string;
  categoryId: string;
  price?: number;
  status: "active" | "draft" | "archived";
  images: ProductImage[];
  createdAt: string;
}

export interface ProductImage {
  id: string;
  productId: string;
  storageKey: string;
  isPrimary: boolean;
  sortOrder: number;
  url?: string;
}

export interface TryOnJob {
  id: string;
  userId: string;
  personImageId: string;
  garmentImageId?: string;
  productId?: string;
  category: GarmentCategory;
  status: JobStatus;
  provider: string;
  resolution: Resolution;
  queuedAt: string;
  startedAt?: string;
  completedAt?: string;
  errorMessage?: string;
  result?: TryOnResult;
}

export interface TryOnResult {
  id: string;
  jobId: string;
  resultStorageKey: string;
  resultUrl?: string;
  generationTimeMs?: number;
  createdAt: string;
}

export interface CreateTryOnRequest {
  personImageId: string;
  garmentImageId?: string;
  maskImageId?: string;
  productId?: string;
  category: GarmentCategory;
  resolution?: Resolution;
  leffaModelType?: "auto" | "viton_hd" | "dress_code";
  refAcceleration?: boolean;
  repaint?: boolean;
  preprocessGarment?: boolean;
  steps?: number;
  scale?: number;
  seed?: number;
}

export interface AuthTokens {
  accessToken: string;
  tokenType: string;
  expiresIn: number;
}
