"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, clearToken, getToken } from "@/lib/api";

export default function Shell({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<{ email: string; role: string } | null>(null);
  useEffect(() => {
    if (!getToken()) { window.location.href = "/login"; return; }
    api.get("/auth/me").then((m) => { setMe(m); setReady(true); }).catch(() => {});
  }, []);
  if (!ready) return <p className="p-8 text-gray-500">Loading…</p>;
  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="flex items-center gap-6 border-b bg-white px-8 py-3">
        <span className="font-semibold">DevQA</span>
        <Link href="/" className="text-sm hover:underline">Overview</Link>
        <Link href="/repos" className="text-sm hover:underline">Repositories</Link>
        <span className="ml-auto text-sm text-gray-500">{me?.email} ({me?.role})</span>
        <button className="text-sm underline" onClick={() => { clearToken(); window.location.href = "/login"; }}>Log out</button>
      </nav>
      <main className="mx-auto max-w-5xl p-8">{children}</main>
    </div>
  );
}
