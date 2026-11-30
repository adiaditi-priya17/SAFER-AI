import { ChevronLeft, ShieldCheck, X } from "lucide-react";
import { NavLink } from "react-router-dom";
import { navigationItems } from "../../data/navigation";

function Sidebar({
  mobileOpen,
  onMobileClose,
  collapsed,
  onToggleCollapse,
}) {
  return (
    <>
      {mobileOpen && (
        <button
          type="button"
          aria-label="Close navigation overlay"
          className="fixed inset-0 z-40 bg-slate-950/40 backdrop-blur-[1px] lg:hidden"
          onClick={onMobileClose}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex flex-col border-r border-slate-200 bg-white transition-all duration-300 lg:z-30 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        } ${collapsed ? "lg:w-20" : "lg:w-64"} w-72 lg:translate-x-0`}
      >
        <div className="flex h-18 items-center justify-between border-b border-slate-100 px-5">
          <NavLink
            to="/dashboard"
            className="flex min-w-0 items-center gap-3"
            onClick={onMobileClose}
          >
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm shadow-blue-200">
              <ShieldCheck className="h-6 w-6" />
            </div>

            <div
              className={`min-w-0 transition-opacity ${
                collapsed ? "lg:hidden" : ""
              }`}
            >
              <p className="truncate text-base font-bold tracking-tight text-slate-950">
                SAFER-AI
              </p>
              <p className="truncate text-[11px] font-medium text-slate-400">
                Intelligent Payments
              </p>
            </div>
          </NavLink>

          <button
            type="button"
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:hidden"
            onClick={onMobileClose}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="custom-scrollbar flex-1 overflow-y-auto px-3 py-5">
          <p
            className={`mb-2 px-3 text-[11px] font-bold uppercase tracking-[0.18em] text-slate-400 ${
              collapsed ? "lg:hidden" : ""
            }`}
          >
            Workspace
          </p>

          <div className="space-y-1">
            {navigationItems.map(({ label, path, icon: Icon }) => (
              <NavLink
                key={path}
                to={path}
                onClick={onMobileClose}
                title={collapsed ? label : undefined}
                className={({ isActive }) =>
                  `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                    isActive
                      ? "bg-blue-50 text-blue-700"
                      : "text-slate-600 hover:bg-slate-50 hover:text-slate-950"
                  } ${collapsed ? "lg:justify-center" : ""}`
                }
              >
                <Icon className="h-5 w-5 shrink-0" />

                <span className={collapsed ? "lg:hidden" : ""}>{label}</span>
              </NavLink>
            ))}
          </div>
        </nav>

        <div className="border-t border-slate-100 p-3">
          <div
            className={`rounded-2xl bg-slate-950 p-4 text-white ${
              collapsed ? "lg:hidden" : ""
            }`}
          >
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              <p className="text-xs font-semibold">Platform operational</p>
            </div>

            <p className="mt-2 text-xs leading-5 text-slate-400">
              Frontend demonstration mode. Risk analysis and routing are
              currently simulated.
            </p>
          </div>

          <button
            type="button"
            onClick={onToggleCollapse}
            className="mt-3 hidden w-full items-center justify-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-slate-500 transition hover:bg-slate-100 hover:text-slate-900 lg:flex"
          >
            <ChevronLeft
              className={`h-4 w-4 transition-transform ${
                collapsed ? "rotate-180" : ""
              }`}
            />

            {!collapsed && <span>Collapse sidebar</span>}
          </button>
        </div>
      </aside>
    </>
  );
}

export default Sidebar;