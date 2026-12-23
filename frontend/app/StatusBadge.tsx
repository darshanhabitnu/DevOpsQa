const COLORS: Record<string, string> = {
  success: "bg-green-100 text-green-800", failed: "bg-red-100 text-red-800",
  error: "bg-orange-100 text-orange-800", running: "bg-blue-100 text-blue-800",
  queued: "bg-gray-100 text-gray-700",
};
export default function StatusBadge({ status }: { status: string | null }) {
  if (!status) return <span className="text-gray-400">—</span>;
  return <span className={`rounded px-2 py-0.5 text-xs font-medium ${COLORS[status] ?? "bg-gray-100"}`}>{status}</span>;
}
