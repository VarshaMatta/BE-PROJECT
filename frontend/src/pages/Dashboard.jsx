import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Package, FileText, ShieldCheck, ArrowUpRight, UploadCloud, Layers, Search, X } from 'lucide-react';
import { ResponsiveContainer, AreaChart, Area, BarChart, Bar, XAxis, YAxis, Tooltip } from 'recharts';
import { useAuth } from '../context/AuthContext';
import { useShop } from '../context/ShopContext';
import { StatusBadge } from '../components/common/Badge';
import { Pagination, SortableHeader } from '../components/common/Pagination';
import API from '../services/api';

export const Dashboard = () => {
  const { user } = useAuth();
  const { activeShop } = useShop();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  // Client-side pagination, search, and sorting for Sales by Category table
  const [catSearch, setCatSearch] = useState('');
  const [catSortBy, setCatSortBy] = useState('total_revenue');
  const [catSortDir, setCatSortDir] = useState('desc');
  const [catPage, setCatPage] = useState(1);
  const [catPageSize, setCatPageSize] = useState(10);

  useEffect(() => {
    if (activeShop) {
      fetchDashboardData();
      setCatPage(1);
    }
  }, [activeShop]);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      const res = await API.get(`/shops/${activeShop.shop_id}/analytics/overview`);
      setData(res.data);
    } catch (err) {
      console.error('Failed to load dashboard data:', err);
    } finally {
      setLoading(false);
    }
  };

  const categoryData = data?.category_breakdown || [];
  const topChartCategories = useMemo(() => categoryData.slice(0, 12), [categoryData]);

  const filteredCategories = useMemo(() => {
    const q = catSearch.trim().toLowerCase();
    const list = q
      ? categoryData.filter((c) => (c.category || '').toLowerCase().includes(q))
      : [...categoryData];

    list.sort((a, b) => {
      const av = a[catSortBy];
      const bv = b[catSortBy];
      let cmp = 0;
      if (typeof av === 'string' || typeof bv === 'string') {
        cmp = String(av || '').localeCompare(String(bv || ''));
      } else {
        cmp = Number(av || 0) - Number(bv || 0);
      }
      return catSortDir === 'asc' ? cmp : -cmp;
    });
    return list;
  }, [categoryData, catSearch, catSortBy, catSortDir]);

  const catTotalPages = Math.max(1, Math.ceil(filteredCategories.length / catPageSize));
  const paginatedCategories = useMemo(() => {
    const safeP = Math.min(catPage, catTotalPages);
    const start = (safeP - 1) * catPageSize;
    return filteredCategories.slice(start, start + catPageSize);
  }, [filteredCategories, catPage, catPageSize, catTotalPages]);

  const handleCatSort = useCallback(
    (colKey) => {
      const nextDir = catSortBy === colKey && catSortDir === 'asc' ? 'desc' : 'asc';
      setCatSortBy(colKey);
      setCatSortDir(nextDir);
      setCatPage(1);
    },
    [catSortBy, catSortDir]
  );

  if (!activeShop) {
    return (
      <div className="text-center py-20 bg-[#121726] rounded-2xl border border-slate-800 p-8">
        <UploadCloud className="w-16 h-16 text-purple-400 mx-auto mb-4 animate-bounce" />
        <h2 className="text-xl font-bold text-white mb-2">No Shop Selected</h2>
        <p className="text-sm text-slate-400 mb-6">Please select or create a shop to view its summary.</p>
        <button
          onClick={() => navigate('/shops')}
          className="px-6 py-2.5 rounded-xl bg-purple-600 text-white font-semibold text-sm hover:bg-purple-500"
        >
          Go to Shops
        </button>
      </div>
    );
  }

  const chartData = data?.sales_overview_chart || [];

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Top Greeting Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
            Good Morning, {user?.name.split(' ')[0] || 'Shop Owner'} <span className="text-xl">👋</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Daily sales summary for <span className="font-semibold text-purple-400">{activeShop.shop_name}</span>. We suggest prices and offers, and you always choose what to change.
          </p>
        </div>
        <button
          onClick={() => navigate('/upload')}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 text-white font-semibold text-xs shadow-lg shadow-purple-600/30 hover:from-purple-500 hover:to-indigo-500 transition self-start sm:self-auto"
        >
          <UploadCloud className="w-4 h-4" />
          <span>Upload Sales CSV</span>
        </button>
      </div>

      {/* Top 3 KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-[#121726] border border-slate-800/80 rounded-2xl p-6 flex items-center justify-between shadow-lg">
          <div>
            <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Products</p>
            <h3 className="text-3xl font-extrabold text-white mt-2">{loading ? '—' : (data?.products_count || 0).toLocaleString()}</h3>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
            <Package className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-[#121726] border border-slate-800/80 rounded-2xl p-6 flex items-center justify-between shadow-lg">
          <div>
            <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Past Sales Records</p>
            <h3 className="text-3xl font-extrabold text-white mt-2">{loading ? '—' : (data?.sales_records_count || 0).toLocaleString()}</h3>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-indigo-400">
            <FileText className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-[#121726] border border-slate-800/80 rounded-2xl p-6 flex items-center justify-between shadow-lg">
          <div>
            <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Sales Data Readiness</p>
            <h3 className="text-3xl font-extrabold text-white mt-2">{loading ? '—' : `${data?.data_quality_pct || 0}%`}</h3>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
            <ShieldCheck className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* Main Content Grid: Chart + Products Needing Attention */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-[#121726] border border-slate-800 rounded-2xl p-6 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="text-base font-bold text-white">Past Sales Overview</h2>
              <p className="text-xs text-slate-400">Total units sold each month</p>
            </div>
          </div>

          {chartData.length > 0 ? (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient id="purpleGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#8B5CF6" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#8B5CF6" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="month" stroke="#64748B" fontSize={11} tickLine={false} />
                  <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '12px', color: '#FFF' }}
                  />
                  <Area type="monotone" dataKey="sales" name="Units Sold" stroke="#8B5CF6" strokeWidth={3} fillOpacity={1} fill="url(#purpleGradient)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex flex-col items-center justify-center text-center text-slate-500 bg-[#181E30]/50 rounded-xl border border-dashed border-slate-800">
              <UploadCloud className="w-10 h-10 mb-2 text-slate-600" />
              <p className="text-xs font-semibold text-slate-400">No Past Sales Uploaded Yet</p>
              <p className="text-[11px] text-slate-500 mt-1 max-w-xs">Upload your shop's sales CSV file to see charts and get suggested prices.</p>
              <button
                onClick={() => navigate('/upload')}
                className="mt-4 px-4 py-2 rounded-xl bg-purple-600/20 text-purple-400 border border-purple-500/30 text-xs font-semibold hover:bg-purple-600/30"
              >
                Upload CSV
              </button>
            </div>
          )}
        </div>

        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-bold text-white">Products Needing More Sales Data</h2>
              <button onClick={() => navigate('/products')} className="text-xs text-purple-400 hover:text-purple-300 font-semibold flex items-center gap-1">
                View All <ArrowUpRight className="w-3 h-3" />
              </button>
            </div>

            <div className="space-y-3">
              {data?.products_needing_attention && data.products_needing_attention.length > 0 ? (
                data.products_needing_attention.map((p) => (
                  <div
                    key={p.product_id}
                    onClick={() => navigate(`/products/${p.product_id}`)}
                    className="p-3.5 rounded-xl bg-[#181E30] border border-slate-800/80 hover:border-slate-700 transition cursor-pointer flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <h4 className="text-xs font-bold text-white truncate" title={p.product_name}>{p.product_name}</h4>
                      <p className="text-[10px] text-slate-400 truncate">{p.category} • {p.days_ago}</p>
                    </div>
                    <StatusBadge status={p.status} />
                  </div>
                ))
              ) : (
                <div className="p-6 text-center text-xs text-slate-500 bg-[#181E30]/40 rounded-xl border border-slate-800/60">
                  <p>All products have enough past sales for predictions!</p>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Category-Wise Sales Analysis */}
      {categoryData.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6">
            <div className="flex items-center justify-between gap-2 mb-4">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-purple-400" />
                <h2 className="text-base font-bold text-white">Total Sales Amount by Category</h2>
              </div>
              {categoryData.length > 12 && (
                <span className="text-[11px] text-slate-400">Top 12 categories</span>
              )}
            </div>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topChartCategories}>
                  <XAxis dataKey="category" stroke="#64748B" fontSize={11} tickLine={false} />
                  <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: 'rgba(139, 92, 246, 0.12)' }}
                    contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '12px', color: '#FFF' }}
                  />
                  <Bar dataKey="total_revenue" name="Total Sales Amount (₹)" fill="#8B5CF6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden flex flex-col justify-between">
            <div>
              <div className="p-5 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-white">Sales by Category</h2>
                  <span className="text-xs text-slate-400">Summary across {categoryData.length} categories</span>
                </div>
                <div className="relative w-full sm:w-48">
                  <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-2.5" />
                  <input
                    type="text"
                    value={catSearch}
                    onChange={(e) => {
                      setCatSearch(e.target.value);
                      setCatPage(1);
                    }}
                    placeholder="Filter categories..."
                    className="w-full bg-[#181E30] border border-slate-700 rounded-xl pl-8 pr-7 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-purple-500"
                  />
                  {catSearch && (
                    <button
                      type="button"
                      onClick={() => {
                        setCatSearch('');
                        setCatPage(1);
                      }}
                      className="absolute right-2.5 top-2 text-slate-400 hover:text-white"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs text-slate-300">
                  <thead className="bg-[#181E30] text-slate-400 border-b border-slate-800">
                    <tr>
                      <SortableHeader label="Category" sortKey="category" currentSortBy={catSortBy} currentSortDir={catSortDir} onSort={handleCatSort} className="px-4 py-3" />
                      <SortableHeader label="Products" sortKey="product_count" currentSortBy={catSortBy} currentSortDir={catSortDir} onSort={handleCatSort} className="px-4 py-3" />
                      <SortableHeader label="Units Sold" sortKey="total_units" currentSortBy={catSortBy} currentSortDir={catSortDir} onSort={handleCatSort} className="px-4 py-3" />
                      <SortableHeader label="Avg Price" sortKey="avg_price" currentSortBy={catSortBy} currentSortDir={catSortDir} onSort={handleCatSort} className="px-4 py-3" />
                      <SortableHeader label="Total Sales Amount" sortKey="total_revenue" currentSortBy={catSortBy} currentSortDir={catSortDir} onSort={handleCatSort} align="right" className="px-4 py-3" />
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {paginatedCategories.length > 0 ? (
                      paginatedCategories.map((cat) => (
                        <tr key={cat.category} className="hover:bg-slate-900/40">
                          <td className="px-4 py-3 font-semibold text-white max-w-[140px] truncate" title={cat.category}>{cat.category}</td>
                          <td className="px-4 py-3 whitespace-nowrap">{cat.product_count}</td>
                          <td className="px-4 py-3 whitespace-nowrap">{cat.total_units.toLocaleString()}</td>
                          <td className="px-4 py-3 whitespace-nowrap">₹{cat.avg_price.toFixed(2)}</td>
                          <td className="px-4 py-3 text-right font-bold text-emerald-400 whitespace-nowrap">₹{cat.total_revenue.toLocaleString()}</td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={5} className="px-4 py-8 text-center text-slate-400">
                          No categories match "{catSearch}".
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <Pagination
              page={catPage}
              pageSize={catPageSize}
              total={filteredCategories.length}
              totalPages={catTotalPages}
              onPageChange={setCatPage}
              onPageSizeChange={(nextSize) => {
                setCatPageSize(nextSize);
                setCatPage(1);
              }}
              itemLabel="categories"
            />
          </div>
        </div>
      )}
    </div>
  );
};
