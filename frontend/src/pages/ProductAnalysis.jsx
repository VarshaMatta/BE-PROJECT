import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Sliders,
  CheckCircle2,
  LineChart as LineIcon,
  Activity,
  AlertCircle,
  Sparkles,
  Search,
  RefreshCw,
  X,
} from 'lucide-react';
import { ResponsiveContainer, AreaChart, Area, LineChart, Line, XAxis, YAxis, Tooltip } from 'recharts';
import { useShop } from '../context/ShopContext';
import { StatusBadge } from '../components/common/Badge';
import { Pagination, SortableHeader } from '../components/common/Pagination';
import API from '../services/api';

const getSimpleReadinessText = (product) => {
  if (!product) return '';
  if (product.data_sufficiency_status === 'ML READY') {
    return `Ready for predictions: you have ${product.record_count} days of past sales across ${product.price_point_count} different selling prices.`;
  }
  if (product.data_sufficiency_status === 'LIMITED DATA') {
    return `Limited past sales (${product.record_count} entries across ${product.price_point_count} prices). We use a simple average backup until more sales history is added.`;
  }
  return 'Not enough sales history yet for this item. Once you record daily sales, estimates will become more tailored.';
};

export const ProductAnalysis = () => {
  const { productId } = useParams();
  const { activeShop } = useShop();
  const navigate = useNavigate();

  const [product, setProduct] = useState(null);
  const [charts, setCharts] = useState({ sales_history: [], price_history: [] });
  const [loading, setLoading] = useState(true);

  // Server-side paginated past sales records table state
  const [salesRows, setSalesRows] = useState([]);
  const [salesTotal, setSalesTotal] = useState(0);
  const [salesPage, setSalesPage] = useState(1);
  const [salesPageSize, setSalesPageSize] = useState(10);
  const [salesTotalPages, setSalesTotalPages] = useState(1);
  const [salesSearchInput, setSalesSearchInput] = useState('');
  const [salesSearch, setSalesSearch] = useState('');
  const [salesSortBy, setSalesSortBy] = useState('sale_date');
  const [salesSortDir, setSalesSortDir] = useState('desc');
  const [salesLoading, setSalesLoading] = useState(false);

  useEffect(() => {
    if (activeShop && productId) {
      fetchProductDetails();
      setSalesPage(1);
    }
  }, [activeShop, productId]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setSalesSearch(salesSearchInput.trim());
      setSalesPage(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [salesSearchInput]);

  useEffect(() => {
    if (!activeShop || !productId) return;
    const controller = new AbortController();

    const fetchSalesTable = async () => {
      try {
        setSalesLoading(true);
        const res = await API.get(`/shops/${activeShop.shop_id}/products/${productId}/sales`, {
          params: {
            page: salesPage,
            page_size: salesPageSize,
            search: salesSearch || undefined,
            sort_by: salesSortBy,
            sort_dir: salesSortDir,
          },
          signal: controller.signal,
        });
        setSalesRows(res.data.items || []);
        setSalesTotal(res.data.total || 0);
        setSalesTotalPages(res.data.total_pages || 1);
      } catch (err) {
        if (err.name !== 'CanceledError') {
          console.error('Failed to load past sales rows:', err);
        }
      } finally {
        setSalesLoading(false);
      }
    };

    fetchSalesTable();
    return () => controller.abort();
  }, [activeShop, productId, salesPage, salesPageSize, salesSearch, salesSortBy, salesSortDir]);

  const fetchProductDetails = async () => {
    try {
      setLoading(true);
      const [prodRes, chartRes] = await Promise.all([
        API.get(`/shops/${activeShop.shop_id}/products/${productId}`),
        API.get(`/shops/${activeShop.shop_id}/products/${productId}/charts`),
      ]);
      setProduct(prodRes.data);
      setCharts(chartRes.data);
    } catch (err) {
      console.error('Failed to load product details:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleSalesSort = useCallback(
    (colKey) => {
      const nextDir = salesSortBy === colKey && salesSortDir === 'asc' ? 'desc' : 'asc';
      setSalesSortBy(colKey);
      setSalesSortDir(nextDir);
      setSalesPage(1);
    },
    [salesSortBy, salesSortDir]
  );

  if (loading || !product) {
    return (
      <div className="text-center py-20 text-slate-400">
        <RefreshCw className="w-7 h-7 text-purple-400 animate-spin mx-auto mb-2" />
        <p className="text-sm">Loading product details...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <button
        onClick={() => navigate(-1)}
        className="inline-flex items-center gap-2 text-xs font-semibold text-slate-400 hover:text-white transition"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back to Products</span>
      </button>

      {/* Product Header Card */}
      <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex items-center gap-4 min-w-0">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-tr from-purple-600 to-indigo-600 flex items-center justify-center text-white font-extrabold text-xl shadow-lg shadow-purple-600/30 flex-shrink-0">
            {product.product_name.charAt(0)}
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-2xl font-bold text-white tracking-tight truncate" title={product.product_name}>
                {product.product_name}
              </h1>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-500/10 text-purple-400 border border-purple-500/30">
                {product.category}
              </span>
              <StatusBadge status={product.data_sufficiency_status} />
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Product ID: {product.external_code} • Sales Dates: {product.date_range_start || 'N/A'} → {product.date_range_end || 'N/A'}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => navigate(`/forecasting?product_id=${product.product_id}`)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-[#181E30] border border-slate-700 text-purple-300 hover:text-white hover:border-purple-500 font-semibold text-xs transition"
          >
            <LineIcon className="w-4 h-4" />
            <span>Expected Sales</span>
          </button>
          <button
            onClick={() => navigate(`/price-response?product_id=${product.product_id}`)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-[#181E30] border border-slate-700 text-indigo-300 hover:text-white hover:border-indigo-500 font-semibold text-xs transition"
          >
            <Activity className="w-4 h-4" />
            <span>Price & Sales</span>
          </button>
          <button
            onClick={() => navigate(`/recommendations?product_id=${product.product_id}`)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-[#181E30] border border-slate-700 text-amber-300 hover:text-white hover:border-amber-500 font-semibold text-xs transition"
          >
            <Sparkles className="w-4 h-4" />
            <span>Suggested Prices</span>
          </button>
          <button
            onClick={() => navigate(`/products/${product.product_id}/constraints`)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 text-white font-semibold text-xs shadow-lg shadow-purple-600/30 hover:from-purple-500 hover:to-indigo-500 transition"
          >
            <Sliders className="w-4 h-4" />
            <span>Check Price Rules</span>
          </button>
        </div>
      </div>

      {/* Key Metric Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 text-center">
          <p className="text-[11px] text-slate-400 font-medium">Current Selling Price</p>
          <p className="text-xl font-extrabold text-white mt-1">₹{product.current_price.toFixed(2)}</p>
        </div>
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 text-center">
          <p className="text-[11px] text-slate-400 font-medium">Purchase Cost / MRP</p>
          <p className="text-xl font-extrabold text-purple-400 mt-1">
            ₹{(product.cost_price ?? product.current_price * 0.75).toFixed(0)} / ₹{(product.mrp ?? product.current_price * 1.15).toFixed(0)}
          </p>
        </div>
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 text-center">
          <p className="text-[11px] text-slate-400 font-medium">Average Daily Sales</p>
          <p className="text-xl font-extrabold text-emerald-400 mt-1">{product.avg_daily_sales} units</p>
        </div>
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 text-center">
          <p className="text-[11px] text-slate-400 font-medium">Total Sales Amount</p>
          <p className="text-xl font-extrabold text-white mt-1">₹{product.total_revenue.toLocaleString()}</p>
        </div>
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 text-center">
          <p className="text-[11px] text-slate-400 font-medium">Available Stock</p>
          <p className="text-xl font-extrabold text-slate-200 mt-1">{product.available_stock ?? '—'} units</p>
        </div>
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 text-center">
          <p className="text-[11px] text-slate-400 font-medium">Prices Tried</p>
          <p className="text-xl font-extrabold text-indigo-400 mt-1">{product.price_point_count}</p>
        </div>
      </div>

      {/* Charts: Past Sales + Past Prices */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-bold text-white">Past Sales (Units Sold)</h3>
            <span className="text-[11px] text-slate-400 font-semibold">{product.record_count} days recorded</span>
          </div>

          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.sales_history}>
                <defs>
                  <linearGradient id="purpleArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#8B5CF6" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#8B5CF6" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <XAxis dataKey="date" stroke="#64748B" fontSize={10} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={10} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }} />
                <Area type="monotone" dataKey="quantity_sold" name="Units Sold" stroke="#8B5CF6" strokeWidth={2.5} fillOpacity={1} fill="url(#purpleArea)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <h3 className="text-sm font-bold text-white">Past Selling Prices</h3>
            <span className="text-[11px] text-slate-400 font-semibold">
              Price range: ₹{product.min_price_seen ?? 0} – ₹{product.max_price_seen ?? 0}
            </span>
          </div>

          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.price_history}>
                <XAxis dataKey="date" stroke="#64748B" fontSize={10} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={10} tickLine={false} domain={['auto', 'auto']} />
                <Tooltip contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }} />
                <Line type="stepAfter" dataKey="selling_price" name="Selling Price (₹)" stroke="#A78BFA" strokeWidth={2.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Prediction Status & Readiness */}
      <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            <span>Prediction Status: Ready for Sales Estimates?</span>
          </h3>
          <StatusBadge status={product.data_sufficiency_status} />
        </div>

        <p className="text-xs text-slate-300 bg-[#181E30] p-3.5 rounded-xl border border-slate-800">
          {getSimpleReadinessText(product)}
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4 text-xs">
          <div className="p-3 rounded-xl bg-[#181E30] border border-slate-800 flex items-center gap-3">
            {product.history_days >= 60 ? <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" /> : <AlertCircle className="w-4 h-4 text-amber-400 flex-shrink-0" />}
            <span className="text-slate-300 font-medium">{product.history_days} days of history (goal: 60+)</span>
          </div>

          <div className="p-3 rounded-xl bg-[#181E30] border border-slate-800 flex items-center gap-3">
            {product.price_point_count >= 3 ? <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" /> : <AlertCircle className="w-4 h-4 text-amber-400 flex-shrink-0" />}
            <span className="text-slate-300 font-medium">{product.price_point_count} different prices tried (goal: 3+)</span>
          </div>

          <div className="p-3 rounded-xl bg-[#181E30] border border-slate-800 flex items-center gap-3">
            {product.non_zero_sales_count >= 15 ? <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" /> : <AlertCircle className="w-4 h-4 text-amber-400 flex-shrink-0" />}
            <span className="text-slate-300 font-medium">{product.non_zero_sales_count} days with actual sales</span>
          </div>

          <div className="p-3 rounded-xl bg-[#181E30] border border-slate-800 flex items-center gap-3">
            <CheckCircle2 className="w-4 h-4 text-purple-400 flex-shrink-0" />
            <span className="text-slate-300 font-medium">{product.promo_observations} days with discount offers</span>
          </div>
        </div>
      </div>

      {/* Paginated Past Sales Records Table */}
      <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
        <div className="p-5 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-white">Past Sales Records</h3>
            <p className="text-xs text-slate-400 mt-0.5">Daily prices, units sold, and total sales amounts uploaded for this item.</p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-2.5" />
            <input
              type="text"
              value={salesSearchInput}
              onChange={(e) => setSalesSearchInput(e.target.value)}
              placeholder="Search date (YYYY-MM) or offer..."
              className="w-full bg-[#181E30] border border-slate-700 rounded-xl pl-8 pr-7 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-purple-500"
            />
            {salesSearchInput && (
              <button
                type="button"
                onClick={() => setSalesSearchInput('')}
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
                <SortableHeader label="Date" sortKey="sale_date" currentSortBy={salesSortBy} currentSortDir={salesSortDir} onSort={handleSalesSort} className="px-4 py-3" />
                <SortableHeader label="Selling Price" sortKey="selling_price" currentSortBy={salesSortBy} currentSortDir={salesSortDir} onSort={handleSalesSort} className="px-4 py-3" />
                <SortableHeader label="Units Sold" sortKey="quantity_sold" currentSortBy={salesSortBy} currentSortDir={salesSortDir} onSort={handleSalesSort} className="px-4 py-3" />
                <th className="px-4 py-3 whitespace-nowrap">Offer</th>
                <SortableHeader label="Discount %" sortKey="discount_pct" currentSortBy={salesSortBy} currentSortDir={salesSortDir} onSort={handleSalesSort} className="px-4 py-3" />
                <SortableHeader label="Available Stock" sortKey="inventory" currentSortBy={salesSortBy} currentSortDir={salesSortDir} onSort={handleSalesSort} className="px-4 py-3" />
                <SortableHeader label="Total Sales Amount" sortKey="total_amount" currentSortBy={salesSortBy} currentSortDir={salesSortDir} onSort={handleSalesSort} align="right" className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {salesLoading ? (
                <tr>
                  <td colSpan={7} className="px-6 py-10 text-center text-slate-400">
                    <RefreshCw className="w-5 h-5 animate-spin text-purple-400 mx-auto mb-1" />
                    <span>Loading past sales...</span>
                  </td>
                </tr>
              ) : salesRows.length > 0 ? (
                salesRows.map((row) => (
                  <tr key={row.record_id} className="hover:bg-slate-900/40">
                    <td className="px-4 py-3 font-semibold text-white whitespace-nowrap">{row.sale_date}</td>
                    <td className="px-4 py-3 whitespace-nowrap">₹{row.selling_price.toFixed(2)}</td>
                    <td className="px-4 py-3 font-semibold text-emerald-400 whitespace-nowrap">{row.quantity_sold} units</td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      {row.promotion && row.promotion !== 'None' ? (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-purple-500/15 text-purple-300 border border-purple-500/30">
                          Discount Offer
                        </span>
                      ) : (
                        <span className="text-slate-500">Regular Price</span>
                      )}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">{row.discount_pct}%</td>
                    <td className="px-4 py-3 whitespace-nowrap">{row.inventory !== null && row.inventory !== undefined ? `${row.inventory} units` : '—'}</td>
                    <td className="px-4 py-3 text-right font-semibold text-white whitespace-nowrap">₹{row.total_amount.toFixed(2)}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={7} className="px-6 py-10 text-center text-slate-400">
                    No past sales records match your search.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <Pagination
          page={salesPage}
          pageSize={salesPageSize}
          total={salesTotal}
          totalPages={salesTotalPages}
          onPageChange={setSalesPage}
          onPageSizeChange={(nextSize) => {
            setSalesPageSize(nextSize);
            setSalesPage(1);
          }}
          itemLabel="sales records"
        />
      </div>
    </div>
  );
};
