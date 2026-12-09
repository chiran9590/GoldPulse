import { Newspaper } from "lucide-react";

export default function GlobalNews() {
  return (
    <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-6">
      <Newspaper className="text-emerald-400" size={28} />
      <h1 className="mt-4 text-2xl font-bold text-white">Global News</h1>
      <p className="mt-2 text-slate-400">
        Economic news, geopolitical developments and global market events.
      </p>
      <p className="mt-6 text-sm text-slate-500">
        News API integration coming soon.
      </p>
    </div>
  );
}
