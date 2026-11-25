import { NextResponse } from "next/server";
import { createDecartClient } from "@decartai/sdk";

const BACKEND_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export async function POST(request: Request) {
  let body: { expiresIn?: number; allowedModels?: string[] } = {};
  try {
    body = await request.json();
  } catch {
    // empty body is valid
  }

  const directApiKey = process.env.DECART_API_KEY;

  // Option A: If Next.js server has DECART_API_KEY, mint token directly via @decartai/sdk
  if (directApiKey && directApiKey !== "replace_me") {
    try {
      const client = createDecartClient({ apiKey: directApiKey });
      const token = await client.tokens.create({
        expiresIn: body.expiresIn ?? 300,
        allowedModels: body.allowedModels ?? ["lucy-2.6", "lucy-vton-3.6"],
      });
      return NextResponse.json({
        apiKey: token.apiKey,
        expiresAt: token.expiresAt,
      });
    } catch (err: any) {
      return NextResponse.json(
        { error: err?.message || "Failed to create Decart client token" },
        { status: 502 }
      );
    }
  }

  // Option B: Delegate to FastAPI backend which reads root/.env DECART_API_KEY
  try {
    const res = await fetch(`${BACKEND_URL}/realtime/token`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        expires_in: body.expiresIn ?? 300,
        allowed_models: body.allowedModels ?? ["lucy-2.6", "lucy-vton-3.6"],
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      return NextResponse.json(
        { error: data.detail || "Unable to create realtime client token" },
        { status: res.status }
      );
    }
    return NextResponse.json(data);
  } catch {
    return NextResponse.json(
      { error: "Backend token service unreachable" },
      { status: 502 }
    );
  }
}
