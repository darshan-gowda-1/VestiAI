/**
 * VestiAI Frontend API Client
 */

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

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
      let errorMessage = `HTTP error ${res.status}`;
      try {
        const errorData = await res.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // Fallback to status text
      }
      throw new Error(errorMessage);
    }

    if (res.status === 204) {
      return {} as T;
    }

    return res.json();
  }

  // ── Auth ──────────────────────────────────────────────────
  auth = {
    register: (data: { name: string; email: string; password: string }) =>
      this.request("/auth/register", {
        method: "POST",
        body: JSON.stringify(data),
      }),

    login: async (data: { email: string; password: string }) => {
      const res = await this.request<{ access_token: string }>(
        "/auth/login",
        {
          method: "POST",
          body: JSON.stringify(data),
        }
      );
      this.setToken(res.access_token);
      return res;
    },

    logout: () => {
      this.setToken(null);
    },
  };

  // ── Products ──────────────────────────────────────────────
  products = {
    list: (category?: string, search?: string) => {
      const params = new URLSearchParams();
      if (category) params.append("category_slug", category);
      if (search) params.append("search", search);
      const query = params.toString() ? `?${params.toString()}` : "";
      return this.request(`/products${query}`);
    },

    get: (id: string) => this.request(`/products/${id}`),

    categories: () => this.request("/products/categories"),
  };

  // ── Uploads ───────────────────────────────────────────────
  uploads = {
    uploadPerson: (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      return this.request("/uploads/person", {
        method: "POST",
        body: formData,
      });
    },

    uploadGarment: (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      return this.request("/uploads/garment", {
        method: "POST",
        body: formData,
      });
    },
  };

  // ── Try-On ────────────────────────────────────────────────
  tryons = {
    create: (data: {
      person_image_id: string;
      garment_image_id?: string;
      product_id?: string;
      category: string;
      resolution?: "480p" | "720p";
    }) =>
      this.request("/tryons", {
        method: "POST",
        body: JSON.stringify(data),
      }),

    get: (id: string) => this.request(`/tryons/${id}`),

    list: (limit = 20, offset = 0) =>
      this.request(`/tryons?limit=${limit}&offset=${offset}`),

    delete: (id: string) =>
      this.request(`/tryons/${id}`, { method: "DELETE" }),

    /**
     * Poll a try-on job until completion or failure.
     * @param jobId UUID of the try-on job
     * @param onUpdate Callback with each status update
     * @param intervalMs Polling interval (default 3000ms)
     * @param timeoutMs Maximum polling duration (default 120000ms / 2 mins)
     */
    poll: async (
      jobId: string,
      onUpdate?: (job: any) => void,
      intervalMs = 3000,
      timeoutMs = 120000
    ): Promise<any> => {
      const startTime = Date.now();

      while (Date.now() - startTime < timeoutMs) {
        const job: any = await this.tryons.get(jobId);
        if (onUpdate) onUpdate(job);

        if (job.status === "completed" || job.status === "failed") {
          return job;
        }

        await new Promise((r) => setTimeout(r, intervalMs));
      }

      throw new Error("Try-on job timed out waiting for AI generation");
    },
  };
}

export const api = new ApiClient();
