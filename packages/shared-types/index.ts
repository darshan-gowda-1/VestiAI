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

export type MotionStyle = "runway" | "orbit" | "breeze" | "morph";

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

export interface ProductColor {
  name: string;
  hex: string;
}

export interface Product {
  id: string;
  name: string;
  slug?: string;
  gender?: "men" | "women" | "unisex";
  brand?: string;
  description?: string;
  material?: string;
  fitType?: string;
  careInstructions?: string;
  sizes?: string[];
  colors?: ProductColor[];
  stockCount?: number;
  ratingAvg?: number;
  reviewCount?: number;
  isFeatured?: boolean;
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
  convertedToCart?: boolean;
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
  denseposeUrl?: string;
  maskUrl?: string;
  videoUrl?: string;
  videoProvider?: string;
  backgroundSsim?: number;
  backgroundPsnr?: number;
  leffaModelVariant?: string;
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
