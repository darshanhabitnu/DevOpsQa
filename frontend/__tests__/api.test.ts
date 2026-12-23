import { describe, it, expect, vi, beforeEach } from "vitest";
import { api, setToken } from "../lib/api";

describe("api client", () => {
  beforeEach(() => {
    const store: Record<string, string> = {};
    vi.stubGlobal("localStorage", {
      getItem: (k: string) => store[k] ?? null,
      setItem: (k: string, v: string) => { store[k] = v; },
      removeItem: (k: string) => { delete store[k]; },
    });
    vi.stubGlobal("window", { location: { href: "/" } });
  });

  it("adds bearer token", async () => {
    setToken("abc");
    const f = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ x: 1 }) });
    vi.stubGlobal("fetch", f);
    await api.get("/stats/overview");
    expect(f.mock.calls[0][1].headers.Authorization).toBe("Bearer abc");
  });

  it("redirects to /login on 401", async () => {
    setToken("abc");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401, json: async () => ({}) }));
    await expect(api.get("/x")).rejects.toThrow();
    expect((window as any).location.href).toBe("/login");
  });
});
