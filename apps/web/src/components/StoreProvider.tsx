"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, CartSummary, ProductItem } from "@/lib/api";

export interface SavedModelSession {
  imageId: string;
  previewUrl: string;
}

interface StoreContextValue {
  cart: CartSummary;
  cartOpen: boolean;
  setCartOpen: (open: boolean) => void;
  wishlistIds: Set<string>;
  wishlistItems: ProductItem[];
  savedModel: SavedModelSession | null;
  setSavedModel: (m: SavedModelSession | null) => void;
  tryOnProduct: ProductItem | null;
  openTryOnAnywhere: (product: ProductItem) => void;
  closeTryOnAnywhere: () => void;
  refreshStore: () => Promise<void>;
  addToCart: (opts: {
    productId: string;
    size: string;
    colorName: string;
    quantity?: number;
    tryonJobId?: string;
  }) => Promise<void>;
  updateCartQuantity: (itemId: string, quantity: number) => Promise<void>;
  removeCartItem: (itemId: string) => Promise<void>;
  toggleWishlist: (productId: string) => Promise<boolean>;
}

const EMPTY_CART: CartSummary = { items: [], item_count: 0, subtotal_usd: 0 };

const StoreContext = createContext<StoreContextValue>({
  cart: EMPTY_CART,
  cartOpen: false,
  setCartOpen: () => {},
  wishlistIds: new Set(),
  wishlistItems: [],
  savedModel: null,
  setSavedModel: () => {},
  tryOnProduct: null,
  openTryOnAnywhere: () => {},
  closeTryOnAnywhere: () => {},
  refreshStore: async () => {},
  addToCart: async () => {},
  updateCartQuantity: async () => {},
  removeCartItem: async () => {},
  toggleWishlist: async () => false,
});

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [cart, setCart] = useState<CartSummary>(EMPTY_CART);
  const [cartOpen, setCartOpen] = useState(false);
  const [wishlistItems, setWishlistItems] = useState<ProductItem[]>([]);
  const [wishlistIds, setWishlistIds] = useState<Set<string>>(new Set());
  const [savedModel, setSavedModelState] = useState<SavedModelSession | null>(null);
  const [tryOnProduct, setTryOnProduct] = useState<ProductItem | null>(null);

  const setSavedModel = useCallback((m: SavedModelSession | null) => {
    setSavedModelState(m);
    if (typeof window !== "undefined") {
      if (m) localStorage.setItem("vestiai_saved_model", JSON.stringify(m));
      else localStorage.removeItem("vestiai_saved_model");
    }
  }, []);

  const refreshStore = useCallback(async () => {
    const token = api.getToken();
    if (!token) {
      setCart(EMPTY_CART);
      setWishlistItems([]);
      setWishlistIds(new Set());
      return;
    }
    try {
      const [c, w] = await Promise.all([api.cart.get(), api.wishlist.list()]);
      setCart(c);
      setWishlistItems(w);
      setWishlistIds(new Set(w.map((p) => p.id)));
    } catch {
      // keep silent if session expired or unreachable
    }
  }, []);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const raw = localStorage.getItem("vestiai_saved_model");
      if (raw) {
        try {
          const parsed = JSON.parse(raw) as SavedModelSession;
          if (parsed?.imageId && parsed?.previewUrl) {
            Promise.resolve().then(() => setSavedModelState(parsed));
          }
        } catch {
          // ignore
        }
      }
    }
    Promise.resolve().then(() => refreshStore());
  }, [refreshStore]);

  const addToCart = useCallback(
    async (opts: {
      productId: string;
      size: string;
      colorName: string;
      quantity?: number;
      tryonJobId?: string;
    }) => {
      await api.ensureSession();
      const updated = await api.cart.add({
        product_id: opts.productId,
        size: opts.size,
        color_name: opts.colorName,
        quantity: opts.quantity ?? 1,
        tryon_job_id: opts.tryonJobId,
      });
      setCart(updated);
      setCartOpen(true);
    },
    []
  );

  const updateCartQuantity = useCallback(async (itemId: string, quantity: number) => {
    await api.ensureSession();
    const updated = await api.cart.updateQuantity(itemId, quantity);
    setCart(updated);
  }, []);

  const removeCartItem = useCallback(async (itemId: string) => {
    await api.ensureSession();
    const updated = await api.cart.remove(itemId);
    setCart(updated);
  }, []);

  const toggleWishlist = useCallback(async (productId: string) => {
    await api.ensureSession();
    const res = await api.wishlist.toggle(productId);
    await refreshStore();
    return res.in_wishlist;
  }, [refreshStore]);

  const openTryOnAnywhere = useCallback((product: ProductItem) => {
    setTryOnProduct(product);
  }, []);

  const closeTryOnAnywhere = useCallback(() => {
    setTryOnProduct(null);
  }, []);

  return (
    <StoreContext.Provider
      value={{
        cart,
        cartOpen,
        setCartOpen,
        wishlistIds,
        wishlistItems,
        savedModel,
        setSavedModel,
        tryOnProduct,
        openTryOnAnywhere,
        closeTryOnAnywhere,
        refreshStore,
        addToCart,
        updateCartQuantity,
        removeCartItem,
        toggleWishlist,
      }}
    >
      {children}
    </StoreContext.Provider>
  );
}

export function useStore() {
  return useContext(StoreContext);
}
