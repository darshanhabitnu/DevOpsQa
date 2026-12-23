"use client";
import { useState } from "react";
import { api, setToken } from "@/lib/api";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [register, setRegister] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try {
      if (register) await api.post("/auth/register", { email, password });
      const r = await api.post("/auth/login", { email, password });
      setToken(r.access_token);
      window.location.href = "/";
    } catch (e: any) { setErr(e.message); }
  }
  return (
    <form onSubmit={submit} className="mx-auto mt-24 flex max-w-sm flex-col gap-3 rounded border bg-white p-6">
      <h1 className="text-xl font-semibold">{register ? "Create first admin" : "Sign in"}</h1>
      <input className="rounded border p-2" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} />
      <input className="rounded border p-2" type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} />
      {err && <p className="text-sm text-red-600">{err}</p>}
      <button className="rounded bg-black p-2 text-white">{register ? "Register & sign in" : "Sign in"}</button>
      <button type="button" className="text-sm underline" onClick={() => setRegister(!register)}>
        {register ? "Have an account? Sign in" : "First time? Create admin account"}
      </button>
    </form>
  );
}
