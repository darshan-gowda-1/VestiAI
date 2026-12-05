/**
 * VestiAI Frontend API Client — Full E-Commerce, Leffa Try-On, Hybrid I2V & Research Telemetry
 */

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export interface UserProfile {
  id: string;
  name: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface ProductColorOption {
  name: string;
  hex: string;
}

export interface ProductReviewItem {
  id: string;
  product_id: string;
  author_name: string;
  rating: number;
  fit_feedback: string;
  comment: string;
  verified_tryon: boolean;
  created_at: string;
}

export interface ProductItem {
  id: string;
  name: string;
  slug?: string;
  gender?: "men" | "women" | "unisex";
  brand?: string;
  description?: string;
  material?: string;
  fit_type?: string;
  care_instructions?: string;
  sizes?: string[];
  colors?: ProductColorOption[];
  stock_count?: number;
  rating_avg?: number;
  review_count?: number;
  is_featured?: boolean;
  category_id?: string;
  category_slug?: string;
  category_name?: string;
  price?: number;
  status: string;
  images: { id: string; storage_key: string; is_primary: boolean; url?: string }[];
  reviews?: ProductReviewItem[];
  size_chart?: Record<string, string | number>[];
  fit_summary?: Record<string, number>;
}

export interface TryOnResultDetail {
  id: string;
  result_storage_key: string;
  result_url?: string;
  densepose_url?: string;
  mask_url?: string;
  video_url?: string;
  video_provider?: string;
  video_status?: string;
  video_error?: string;
  video_generation_time_ms?: number;
  background_ssim?: number;
  background_psnr?: number;
  leffa_model_variant?: string;
  inference_breakdown?: Record<string, number>;
  generation_time_ms?: number;
  created_at: string;
}

export interface TryOnJobItem {
  id: string;
  user_id: string;
  person_image_id: string;
  garment_image_id?: string;
  product_id?: string;
  category: string;
  status: "queued" | "processing" | "completed" | "failed" | "cancelled";
  provider: string;
  model_name: string;
  resolution: string;
  converted_to_cart?: boolean;
  queued_at: string;
  started_at?: string;
  completed_at?: string;
  error_message?: string;
  person_url?: string;
  garment_url?: string;
  result?: TryOnResultDetail;
}

export interface CartLineItem {
  id: string;
  product_id: string;
  product_name: string;
  product_slug?: string;
  category_slug?: string;
  unit_price_usd: number;
  line_total_usd: number;
  image_url?: string;
  size: string;
  color_name: string;
  quantity: number;
  tryon_job_id?: string;
  tryon_result_url?: string;
}

export interface CartSummary {
  items: CartLineItem[];
  item_count: number;
  subtotal_usd: number;
}

export interface OrderItemLine {
  id: string;
  product_id?: string;
  product_name: string;
  product_image_url?: string;
  unit_price_usd: number;
  size: string;
  color_name: string;
  quantity: number;
  tryon_job_id?: string;
}

export interface OrderRecord {
  id: string;
  order_number: string;
  status: string;
  subtotal_usd: number;
  discount_usd: number;
  tax_usd: number;
  shipping_usd: number;
  total_usd: number;
  promo_code?: string;
  shipping_name: string;
  shipping_email: string;
  shipping_address: string;
  shipping_city: string;
  shipping_country: string;
  payment_last4: string;
  items: OrderItemLine[];
  created_at: string;
}

export interface AnimateResponse {
  mode: "gpu_video" | "browser_3d_motion";
  video_status?: string;
  video_url?: string;
  video_provider?: string;
  generation_time_ms?: number;
  motion_style?: string;
  detail?: string;
}

export interface ResearchAnalyticsOverview {
  pipeline_architecture: string;
  catalogue_count: number;
  total_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  success_rate_pct?: number;
  video_clips_generated: number;
  tryon_to_cart_rate: number;
  total_orders: number;
  total_revenue_usd: number;
  avg_ssim: number;
  avg_psnr: number;
  avg_queue_ms?: number;
  avg_generation_ms: number;
  variant_distribution: Record<string, number>;
  resolution_distribution?: Record<string, number>;
  provider_breakdown?: Record<string, number>;
  category_distribution: Record<string, number>;
  avg_stage_latency_ms: Record<string, number>;
  recent_runs: {
    id: string;
    variant: string;
    ssim?: number;
    psnr?: number;
    generation_time_ms?: number;
    has_video: boolean;
    video_status?: string;
    created_at: string;
  }[];
  evaluation_scope_note?: string;
}

export interface SystemStatus {
  provider: string;
  provider_ready: boolean;
  is_free_tier: boolean;
  allow_mock_provider: boolean;
  storage_mode: string;
  database_mode: string;
  model: string;
  remote_gpu_configured?: boolean;
  remote_gpu_host?: string | null;
  remote_gpu_name?: string | null;
  remote_gpu_vram_gb?: number | null;
  remote_gpu_video_enabled?: boolean;
}

export interface UploadedImageItem {
  id: string;
  storage_key: string;
  image_type: string;
  original_filename?: string;
  content_type: string;
  size_bytes: number;
  width?: number;
  height?: number;
  url?: string;
  created_at: string;
}

class ApiClient {
  private token: string | null = null;

  constructor() {
    if (typeof window !== "undefined") {
      this.token = localStorage.getItem("vestiai_token");
    }
  }

  setToken(token: string | null) {
    this.token = token;
    if (typeof window !== "undefined") {
      if (token) {
        localStorage.setItem("vestiai_token", token);
      } else {
        localStorage.removeItem("vestiai_token");
      }
    }
  }

  getToken(): string | null {
    if (!this.token && typeof window !== "undefined") {
      this.token = localStorage.getItem("vestiai_token");
    }
    return this.token;
  }

  async ensureSession(): Promise<string> {
    const existing = this.getToken();
    if (existing) return existing;
    const guest = await this.auth.guest();
    return guest.access_token;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
    };

    const token = this.getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    if (!(options.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }

    const res = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      headers,
    });

    if (!res.ok) {
      let errorMessage = `Request failed (${res.status})`;
      try {
        const errorData = await res.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // fallback
      }
      if (res.status === 401 && typeof window !== "undefined") {
        this.setToken(null);
      }
      throw new Error(errorMessage);
    }

    if (res.status === 204) {
      return {} as T;
    }

    return res.json();
  }

  system = {
    status: () => this.request<SystemStatus>("/system/status"),
    pingRemoteGpu: () =>
      this.request<{ reachable: boolean; gpu_name?: string; vram_gb?: number; video_i2v_enabled?: boolean; detail?: string }>(
        "/system/remote-gpu/health"
      ),
    connectRemoteGpu: (url: string, token = "") =>
      this.request<SystemStatus>("/system/remote-gpu", {
        method: "POST",
        body: JSON.stringify({ url, token }),
      }),
    disconnectRemoteGpu: () =>
      this.request<SystemStatus>("/system/remote-gpu", {
        method: "DELETE",
      }),
  };

  auth = {
    register: (data: { name: string; email: string; password: string }) =>
      this.request<UserProfile>("/auth/register", {
        method: "POST",
        body: JSON.stringify(data),
      }),

    login: async (data: { email: string; password: string }) => {
      const prevGuestToken = this.getToken();
      const res = await this.request<{ access_token: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify(data),
      });
      this.setToken(res.access_token);
      if (prevGuestToken && prevGuestToken !== res.access_token) {
        try {
          await this.commerce.mergeGuest(prevGuestToken);
        } catch {
          // non-blocking
        }
      }
      return res;
    },

    guest: async () => {
      const res = await this.request<{ access_token: string }>("/auth/guest", {
        method: "POST",
      });
      this.setToken(res.access_token);
      return res;
    },

    logout: () => {
      this.setToken(null);
    },
  };

  users = {
    me: () => this.request<UserProfile>("/users/me"),
    recordConsent: (policyVersion = "1.0.0") =>
      this.request("/users/consent", {
        method: "POST",
        body: JSON.stringify({
          consent_type: "ai_photo_processing",
          policy_version: policyVersion,
        }),
      }),
  };

  products = {
    list: (
      category?: string,
      search?: string,
      opts?: { gender?: string; fitType?: string; maxPrice?: number; sort?: string }
    ) => {
      const params = new URLSearchParams();
      if (category && category !== "all") params.append("category_slug", category);
      if (opts?.gender && opts.gender !== "all") params.append("gender", opts.gender);
      if (search) params.append("search", search);
      if (opts?.fitType && opts.fitType !== "all") params.append("fit_type", opts.fitType);
      if (opts?.maxPrice !== undefined) params.append("max_price", String(opts.maxPrice));
      if (opts?.sort) params.append("sort", opts.sort);
      const query = params.toString() ? `?${params.toString()}` : "";
      return this.request<ProductItem[]>(`/products${query}`);
    },

    get: (id: string) => this.request<ProductItem>(`/products/${id}`),

    categories: () =>
      this.request<{ id: string; name: string; slug: string; description?: string }[]>(
        "/products/categories"
      ),

    addReview: (
      productId: string,
      data: { author_name?: string; rating: number; fit_feedback: string; comment: string }
    ) =>
      this.request<ProductReviewItem>(`/products/${productId}/reviews`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
  };

  cart = {
    get: () => this.request<CartSummary>("/cart"),
    add: (data: {
      product_id: string;
      size: string;
      color_name: string;
      quantity?: number;
      tryon_job_id?: string;
    }) =>
      this.request<CartSummary>("/cart", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    updateQuantity: (itemId: string, quantity: number) =>
      this.request<CartSummary>(`/cart/${itemId}`, {
        method: "PATCH",
        body: JSON.stringify({ quantity }),
      }),
    remove: (itemId: string) =>
      this.request<CartSummary>(`/cart/${itemId}`, { method: "DELETE" }),
    clear: () => this.request<CartSummary>("/cart", { method: "DELETE" }),
  };

  wishlist = {
    list: () => this.request<ProductItem[]>("/wishlist"),
    toggle: (productId: string) =>
      this.request<{ product_id: string; in_wishlist: boolean }>("/wishlist/toggle", {
        method: "POST",
        body: JSON.stringify({ product_id: productId }),
      }),
  };

  orders = {
    create: (data: {
      shipping_name: string;
      shipping_email: string;
      shipping_address: string;
      shipping_city: string;
      shipping_country: string;
      promo_code?: string;
      payment_last4?: string;
    }) =>
      this.request<OrderRecord>("/orders", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    list: () => this.request<OrderRecord[]>("/orders"),
    cancel: (orderId: string) =>
      this.request<OrderRecord>(`/orders/${orderId}/cancel`, { method: "POST" }),
  };

  commerce = {
    mergeGuest: (guestToken: string) =>
      this.request<{ merged_cart_items: number; merged_wishlist_items: number }>("/commerce/merge-guest", {
        method: "POST",
        body: JSON.stringify({ guest_token: guestToken }),
      }),
  };

  analytics = {
    overview: () => this.request<ResearchAnalyticsOverview>("/analytics/overview"),
  };

  uploads = {
    uploadPerson: (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      return this.request<{ id: string; storage_key: string; url: string; width: number; height: number }>(
        "/uploads/person",
        { method: "POST", body: formData }
      );
    },

    uploadGarment: (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      return this.request<{ id: string; storage_key: string; url: string; width: number; height: number }>(
        "/uploads/garment",
        { method: "POST", body: formData }
      );
    },

    uploadMask: (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      return this.request<{ id: string; storage_key: string; url: string; width: number; height: number }>(
        "/uploads/mask",
        { method: "POST", body: formData }
      );
    },

    list: () => this.request<UploadedImageItem[]>("/uploads"),

    delete: (id: string) =>
      this.request(`/uploads/${id}`, { method: "DELETE" }),
  };

  tryons = {
    create: (data: {
      person_image_id: string;
      garment_image_id?: string;
      mask_image_id?: string;
      product_id?: string;
      category: string;
      resolution?: "480p" | "720p";
      garment_note?: string;
      leffa_model_type?: "auto" | "viton_hd" | "dress_code";
      ref_acceleration?: boolean;
      repaint?: boolean;
      preprocess_garment?: boolean;
      steps?: number;
      scale?: number;
      seed?: number;
    }) =>
      this.request<TryOnJobItem>("/tryons", {
        method: "POST",
        body: JSON.stringify(data),
      }),

    animate: (
      jobId: string,
      data?: { motion_style?: "runway" | "orbit" | "breeze" | "morph"; num_frames?: number; fps?: number }
    ) =>
      this.request<AnimateResponse>(`/tryons/${jobId}/animate`, {
        method: "POST",
        body: JSON.stringify(data || {}),
      }),

    get: (id: string) => this.request<TryOnJobItem>(`/tryons/${id}`),

    list: (limit = 20, offset = 0) =>
      this.request<TryOnJobItem[]>(`/tryons?limit=${limit}&offset=${offset}`),

    delete: (id: string) =>
      this.request(`/tryons/${id}`, { method: "DELETE" }),

    cancel: (id: string) =>
      this.request<TryOnJobItem>(`/tryons/${id}/cancel`, { method: "POST" }),

    poll: async (
      jobId: string,
      onUpdate?: (job: TryOnJobItem) => void,
      intervalMs = 2000,
      timeoutMs = 720000
    ): Promise<TryOnJobItem> => {
      const startTime = Date.now();
      while (Date.now() - startTime < timeoutMs) {
        const job = await this.tryons.get(jobId);
        if (onUpdate) onUpdate(job);
        if (job.status === "completed" || job.status === "failed" || job.status === "cancelled") {
          return job;
        }
        await new Promise((r) => setTimeout(r, intervalMs));
      }
      throw new Error("Try-on request timed out waiting for AI processing");
    },
  };
}

export const api = new ApiClient();

/** Download an image or video (even cross-origin from :8000) via blob URL without navigating away. */
export async function downloadImageFile(url: string, filename: string): Promise<void> {
  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error("Download failed");
    const blob = await res.blob();
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
  } catch {
    window.open(url, "_blank", "noopener,noreferrer");
  }
}
