import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { LayoutDashboard, Truck, FileText, Settings as SettingsIcon, LogOut, Users } from "lucide-react";

export default function Layout() {
  const { user, trial, logout } = useAuth();
  const trialLabel = trial?.subscription_status === "TRIAL" && !trial.is_blocked
    ? `Trial: ${trial.remaining_lrs} of ${trial.trial_lr_limit} LRs left · ${trial.days_left} day${trial.days_left === 1 ? "" : "s"} left`
    : null;

  const nav = [
    { name: "Dashboard", href: "/", icon: LayoutDashboard },
    { name: "Create LR", href: "/create", icon: FileText },
    { name: "Parties", href: "/parties", icon: Users },
    { name: "Company Settings", href: "/settings", icon: SettingsIcon },
  ];

  return (
    <div className="flex h-screen overflow-hidden bg-slate-100">
      <aside className="w-64 bg-slate-900 text-white flex flex-col">
        <div className="p-5 flex items-center gap-2 border-b border-slate-800">
          <div className="w-8 h-8 bg-accent rounded flex items-center justify-center">
            <Truck className="w-5 h-5" />
          </div>
          <span className="font-semibold text-lg tracking-tight">TransLR</span>
        </div>
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {nav.map((item) => (
            <NavLink
              key={item.name}
              to={item.href}
              end={item.href === "/"}
              className={({ isActive }) =>
                "flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition " +
                (isActive ? "bg-slate-800 text-white" : "hover:bg-slate-800")
              }
            >
              <item.icon className="w-4 h-4" />
              {item.name}
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t border-slate-800">
          <div className="text-xs text-slate-400 mb-3">{user?.email}</div>
          <button onClick={logout} className="w-full btn-secondary text-sm">
            <LogOut className="w-4 h-4 mr-2" /> Sign out
          </button>
        </div>
      </aside>
      <div className="flex-1 flex flex-col overflow-hidden bg-white">
        <header className="h-16 border-b border-slate-200 bg-white flex items-center justify-between px-6">
          <div className="text-lg font-semibold text-slate-800">Dashboard</div>
          <div className="flex items-center gap-3">
            {trialLabel && <span className="text-xs text-slate-500">{trialLabel}</span>}
            <span className="text-sm text-slate-500">{user?.full_name}</span>
          </div>
        </header>
        <main className="flex-1 overflow-y-auto p-6"><Outlet /></main>
      </div>
    </div>
  );
}
