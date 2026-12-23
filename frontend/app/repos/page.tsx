"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Shell from "../Shell";
import { api } from "@/lib/api";

export default function Repos() {
  const [repos, setRepos] = useState<any[]>([]);
  const [fullName, setFullName] = useState("");
  const [token, setTokenV] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => api.get("/repos").then(setRepos).catch((e) => setMsg(e.message));
  useEffect(() => { load(); }, []);
  async function connect(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try {
      const r = await api.post("/repos", { full_name: fullName, token });
      setMsg(r.warning ? `Connected, with warning: ${r.warning}` : "Connected");
      setFullName(""); setTokenV(""); load();
    } catch (e: any) { setMsg(e.message); }
  }
  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Repositories</h1>
      <form onSubmit={connect} className="mb-6 flex flex-wrap gap-2 rounded border bg-white p-4">
        <input className="rounded border p-2" placeholder="owner/repo" value={fullName} onChange={(e) => setFullName(e.target.value)} />
        <input className="rounded border p-2" type="password" placeholder="GitHub token" value={token} onChange={(e) => setTokenV(e.target.value)} />
        <button className="rounded bg-black px-4 text-white">Connect</button>
        {msg && <p className="w-full text-sm">{msg}</p>}
      </form>
      {repos.length === 0 && <p className="text-gray-500">No repositories connected.</p>}
      <ul className="divide-y rounded border bg-white">
        {repos.map((r) => (
          <li key={r.id} className="p-3"><Link className="font-medium hover:underline" href={`/repos/${r.id}`}>{r.full_name}</Link>
            <span className="ml-3 text-sm text-gray-500">{r.branches.length} branches</span></li>
        ))}
      </ul>
    </Shell>
  );
}
