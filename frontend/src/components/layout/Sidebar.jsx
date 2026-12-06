import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  TrendingUp,
  LayoutDashboard,
  Store,
  UploadCloud,
  Package,
  LineChart,
  Activity,
  Sliders,
  Sparkles,
  X,
} from 'lucide-react';

export const Sidebar = ({ mobileOpen = false, onClose }) => {
  const navItems = [
    { label: 'Shop Overview', path: '/dashboard', icon: LayoutDashboard },
    { label: 'My Shop', path: '/shops', icon: Store },
    { label: 'Upload Past Sales', path: '/upload', icon: UploadCloud },
    { label: 'Products & Sales', path: '/products', icon: Package },
    { label: 'Expected Sales', path: '/forecasting', icon: LineChart },
    { label: 'Price & Sales Impact', path: '/price-response', icon: Activity },
    { label: 'Check Price Rules', path: '/constraints', icon: Sliders },
    { label: 'Suggested Prices', path: '/recommendations', icon: Sparkles },
  ];

  const sidebarContent = (
    <aside className="w-64 bg-[#0F1424] border-r border-slate-800/80 flex flex-col justify-between min-h-screen select-none">
      <div>
        {/* Brand Logo Header */}
        <div className="h-16 flex items-center justify-between px-6 border-b border-slate-800/60">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-purple-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-purple-600/30">
              <TrendingUp className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="font-bold text-lg text-white tracking-tight leading-none">PriceWise</h1>
              <p className="text-[10px] text-purple-400 font-medium tracking-wide">Smart Retail Pricing</p>
            </div>
          </div>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="md:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
              aria-label="Close navigation"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Navigation Items */}
        <nav className="p-4 space-y-1.5">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                onClick={() => onClose && onClose()}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-4 py-2.5 rounded-xl text-sm font-medium transition-all duration-200 ${
                    isActive
                      ? 'bg-gradient-to-r from-purple-600 to-indigo-600 text-white shadow-lg shadow-purple-600/25'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                  }`
                }
              >
                <Icon className="w-4 h-4 flex-shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      {/* Footer info */}
      <div className="p-4 border-t border-slate-800/60 text-xs text-slate-500">
        <p className="font-semibold text-purple-400">PriceWise Helper</p>
        <p className="mt-0.5">Simple Shop Pricing Tool</p>
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden md:flex">{sidebarContent}</div>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-black/70" onClick={onClose} />
          <div className="relative z-10 flex">{sidebarContent}</div>
        </div>
      )}
    </>
  );
};
