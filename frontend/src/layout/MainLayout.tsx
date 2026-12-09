
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";

export default function MainLayout() {
  return (
    <div className="flex min-h-screen bg-[#080D18] text-slate-200">
      <Sidebar />

      <main className="min-w-0 flex-1 overflow-x-hidden p-5 md:p-8">
        <Outlet />
      </main>
    </div>
  );
}
