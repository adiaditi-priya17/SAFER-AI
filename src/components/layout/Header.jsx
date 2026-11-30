import { Bell, ChevronDown, Menu, Search } from "lucide-react";

function Header({ onMenuClick, collapsed }) {
  return (
    <header
      className={`fixed top-0 right-0 z-20 h-18 border-b border-slate-200 bg-white/95 backdrop-blur transition-all duration-300 ${
        collapsed ? "lg:left-20" : "lg:left-64"
      } left-0`}
    >
      <div className="flex h-full items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={onMenuClick}
            className="rounded-xl border border-slate-200 bg-white p-2.5 text-slate-600 shadow-sm hover:bg-slate-50 lg:hidden"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>

          <div className="hidden w-full max-w-sm items-center rounded-xl border border-slate-200 bg-slate-50 px-3 sm:flex">
            <Search className="h-4 w-4 shrink-0 text-slate-400" />

            <input
              type="search"
              placeholder="Search payments or recipients"
              className="w-72 bg-transparent px-3 py-2.5 text-sm text-slate-800 outline-none placeholder:text-slate-400"
            />
          </div>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <div className="hidden items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 md:flex">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            System online
          </div>

          <button
            type="button"
            className="relative rounded-xl border border-slate-200 bg-white p-2.5 text-slate-600 shadow-sm hover:bg-slate-50"
            aria-label="Notifications"
          >
            <Bell className="h-5 w-5" />

            <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-red-500 ring-2 ring-white" />
          </button>

          <button
            type="button"
            className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-1.5 pr-2 shadow-sm transition hover:bg-slate-50"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-100 text-xs font-bold text-blue-700">
              AP
            </div>

            <div className="hidden text-left sm:block">
              <p className="max-w-32 truncate text-xs font-bold text-slate-800">
                Aditi Priya
              </p>
              <p className="text-[11px] text-slate-400">Administrator</p>
            </div>

            <ChevronDown className="hidden h-4 w-4 text-slate-400 sm:block" />
          </button>
        </div>
      </div>
    </header>
  );
}

export default Header;