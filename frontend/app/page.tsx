"use client";
import { useEffect, useState } from "react";
import Shell from "./Shell";
import { api } from "@/lib/api";

const LABELS: [string, string][] = [
  ["repositories", "Repositories"], ["successful_builds", "Successful builds"], ["failed_builds", "Failed builds"],
  ["tests_passed", "Tests passed"], ["tests_failed", "Tests failed"],
];

export default function Overview() {
  const [s, setS] = useState<Record<string, number> | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.get("/stats/overview").then(setS).catch((e) => setErr(e.message)); }, []);
  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Overview</h1>
      {err && <p className="text-red-600">{err}</p>}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        {s && LABELS.map(([k, l]) => (
          <div key={k} className="rounded border bg-white p-4">
            <div className="text-3xl font-bold">{s[k]}</div><div className="text-sm text-gray-500">{l}</div>
          </div>
        ))}
      </div>
      {s && s.repositories === 0 && <p className="mt-6 text-gray-500">No repositories connected yet. Add one under Repositories.</p>}
    </Shell>
  );
}
