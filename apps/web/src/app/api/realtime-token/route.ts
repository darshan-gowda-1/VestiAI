import { NextResponse } from "next/server";
import { createDecartClient, type CreateTokenOptions } from "@decartai/sdk";

const BACKEND_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export async function POST(request: Request) {
  let body: CreateTokenOptions = {};
  try {
    body = await request.json();
  } catch {
    // empty body is valid
  }

  const originHeader = request.headers.get("origin");
  const allowedOrigins =
    body.allowedOrigins ??
    (originHeader && originHeader.startsWith("http") ? [originHeader] : undefined);

  const tokenPayload: CreateTokenOptions = {
    expiresIn: body.expiresIn ?? 300,
    allowedModels: body.allowedModels ?? ["lucy-2.6", "lucy-vton-3.6"],
    ...(allowedOrigins ? { allowedOrigins } : {}),
    constraints: body.constraints ?? {
      realtime: { maxSessionDuration: 300 },
    },
    metadata: body.metadata ?? { app: "vestiai" },
  };

  const directApiKey = process.env.DECART_API_KEY;

  // Option A: Mint directly via @decartai/sdk if DECART_API_KEY is available to Next.js server
  if (directApiKey && directApiKey !== "replace_me") {
    try {
      const client = createDecartClient({ apiKey: directApiKey });
      const token = await client.tokens.create(tokenPayload);
      return NextResponse.json({
        apiKey: token.apiKey,
        expiresAt: token.expiresAt,
        permissions: token.permissions ?? null,
        constraints: token.constraints ?? null,
      });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to create Decart client token";
      return NextResponse.json(
        { error: msg },
        { status: 502 }
      );
    }
  }

  // Option B: Delegate to FastAPI backend (/api/v1/realtime/token)
  try {
    const res = await fetch(`${BACKEND_URL}/realtime/token`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(originHeader ? { Origin: originHeader } : {}),
      },
      body: JSON.stringify(tokenPayload),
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
