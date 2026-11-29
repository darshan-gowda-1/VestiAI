/**
 * VestiAI Frontend API Client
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

export interface ProductItem {
  id: string;
  name: string;
  description?: string;
  category_id?: string;
  category_slug?: string;
  category_name?: string;
  price?: number;
  status: string;
  images: { id: string; storage_key: string; is_primary: boolean; url?: string }[];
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
  queued_at: string;
  started_at?: string;
  completed_at?: string;
  error_message?: string;
  person_url?: string;
  garment_url?: string;
  result?: {
    id: string;
    result_storage_key: string;
    result_url?: string;
    generation_time_ms?: number;
    created_at: string;
  };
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
        // Clear stale/invalid token if unauthorized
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
      const res = await this.request<{ access_token: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify(data),
      });
      this.setToken(res.access_token);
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
    list: (category?: string, search?: string) => {
      const params = new URLSearchParams();
      if (category && category !== "all") params.append("category_slug", category);
      if (search) params.append("search", search);
      const query = params.toString() ? `?${params.toString()}` : "";
      return this.request<ProductItem[]>(`/products${query}`);
    },

    get: (id: string) => this.request<ProductItem>(`/products/${id}`),

    categories: () =>
      this.request<{ id: string; name: string; slug: string; description?: string }[]>(
        "/products/categories"
      ),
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

    get: (id: string) => this.request<TryOnJobItem>(`/tryons/${id}`),

    list: (limit = 20, offset = 0) =>
      this.request<TryOnJobItem[]>(`/tryons?limit=${limit}&offset=${offset}`),

    delete: (id: string) =>
      this.request(`/tryons/${id}`, { method: "DELETE" }),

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

/** Download an image (even cross-origin from :8000) via blob URL without navigating away. */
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
