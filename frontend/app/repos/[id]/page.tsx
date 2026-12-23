"use client";
import { Suspense, use, useEffect, useState } from "react";
import Shell from "../../Shell";
import StatusBadge from "../../StatusBadge";
import { api } from "@/lib/api";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  return <Suspense fallback={<p className="p-8 text-gray-500">Loading…</p>}><RepoDetail params={params} /></Suspense>;
}

function RepoDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [repo, setRepo] = useState<any>(null);
  const [commits, setCommits] = useState<any[]>([]);
  const [pulls, setPulls] = useState<any[]>([]);
  const [builds, setBuilds] = useState<any[]>([]);
  const [log, setLog] = useState<any>(null);
  const [err, setErr] = useState("");
  const load = () => {
    api.get(`/repos/${id}`).then(setRepo).catch((e) => setErr(e.message));
    api.get(`/repos/${id}/commits`).then(setCommits);
    api.get(`/repos/${id}/pulls`).then(setPulls);
    api.get(`/repos/${id}/builds`).then(setBuilds);
  };
  useEffect(() => { load(); const t = setInterval(() => api.get(`/repos/${id}/builds`).then(setBuilds), 5000); return () => clearInterval(t); }, [id]);
  if (err) return <Shell><p className="text-red-600">{err}</p></Shell>;
  return (
    <Shell>
      <div className="mb-4 flex items-center gap-4">
        <h1 className="text-2xl font-semibold">{repo?.full_name}</h1>
        <button className="rounded border px-3 py-1 text-sm" onClick={() => api.post(`/repos/${id}/sync`).then(load).catch((e) => setErr(e.message))}>Sync</button>
      </div>
      <p className="mb-6 text-sm text-gray-500">Branches: {repo?.branches.join(", ")}</p>
      <h2 className="mb-2 font-semibold">Builds</h2>
      <table className="mb-6 w-full rounded border bg-white text-sm">
        <thead><tr className="text-left"><th className="p-2">Commit</th><th>Build</th><th>Tests</th><th>Finished</th><th></th></tr></thead>
        <tbody>{builds.map((b) => (
          <tr key={b.id} className="border-t"><td className="p-2 font-mono">{b.commit_sha.slice(0, 7)}</td>
            <td><StatusBadge status={b.status} />{b.timed_out && " (timed out)"}</td><td><StatusBadge status={b.test_status} /></td>
            <td>{b.finished_at ?? ""}</td><td><button className="underline" onClick={() => api.get(`/builds/${b.id}`).then(setLog)}>Log</button></td></tr>
        ))}</tbody>
      </table>
      {builds.length === 0 && <p className="mb-6 text-gray-500">No builds yet. Push a commit to trigger one.</p>}
      {log && <pre className="mb-6 max-h-96 overflow-auto rounded bg-black p-3 text-xs text-green-200">{log.log}{log.test_log ? `\n--- tests ---\n${log.test_log}` : ""}</pre>}
      <h2 className="mb-2 font-semibold">Pull requests</h2>
      <ul className="mb-6 rounded border bg-white text-sm">{pulls.map((p) => <li key={p.number} className="border-b p-2">#{p.number} {p.title} <StatusBadge status={p.state === "open" ? "running" : "queued"} /></li>)}</ul>
      <h2 className="mb-2 font-semibold">Commits</h2>
      <ul className="rounded border bg-white text-sm">{commits.map((c) => <li key={c.sha} className="border-b p-2"><span className="font-mono">{c.sha.slice(0, 7)}</span> {c.message.split("\n")[0]} <span className="text-gray-500">— {c.author} ({c.changed_files.length} files)</span></li>)}</ul>
    </Shell>
  );
}
