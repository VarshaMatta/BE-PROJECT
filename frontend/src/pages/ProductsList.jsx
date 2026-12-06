import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Search, Download, Eye, Package, RefreshCw, X } from 'lucide-react';
import { useShop } from '../context/ShopContext';
import { StatusBadge } from '../components/common/Badge';
import { Pagination, SortableHeader } from '../components/common/Pagination';
import API from '../services/api';

export const ProductsList = () => {
  const { activeShop } = useShop();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [products, setProducts] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [statusCounts, setStatusCounts] = useState({
    All: 0,
    'ML READY': 0,
    'LIMITED DATA': 0,
    'COLD START': 0,
  });
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);

  const page = Math.max(1, parseInt(searchParams.get('page') || '1', 10) || 1);
  const pageSize = [10, 25, 50, 100].includes(parseInt(searchParams.get('page_size') || '25', 10))
    ? parseInt(searchParams.get('page_size') || '25', 10)
    : 25;
  const statusFilter = searchParams.get('status') || 'All';
  const categoryFilter = searchParams.get('category') || 'All';
  const sortBy = searchParams.get('sort_by') || 'created_at';
  const sortDir = searchParams.get('sort_dir') || 'desc';
  const urlSearch = searchParams.get('search') || '';

  const [searchInput, setSearchInput] = useState(urlSearch);

  // Sync local search input if URL changes externally
  useEffect(() => {
    setSearchInput(urlSearch);
  }, [urlSearch]);

  const updateParams = useCallback(
    (updates, resetPage = false) => {
      const next = new URLSearchParams(searchParams);
      Object.entries(updates).forEach(([k, v]) => {
        if (v === undefined || v === null || v === '' || v === 'All') {
          next.delete(k);
        } else {
          next.set(k, String(v));
        }
      });
      if (resetPage) {
        next.set('page', '1');
      }
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams]
  );

  // Debounce search input and reset to page 1 on change
  useEffect(() => {
    if (searchInput === urlSearch) return undefined;
    const timer = setTimeout(() => {
      updateParams({ search: searchInput.trim() }, true);
    }, 250);
    return () => clearTimeout(timer);
  }, [searchInput, urlSearch, updateParams]);

  // Fetch paginated products from server
  useEffect(() => {
    if (!activeShop) return;
    const controller = new AbortController();

    const fetchProducts = async () => {
      try {
        setLoading(true);
        const params = {
          page,
          page_size: pageSize,
          sort_by: sortBy,
          sort_dir: sortDir,
        };
        if (statusFilter !== 'All') params.status_filter = statusFilter;
        if (categoryFilter !== 'All') params.category = categoryFilter;
        if (urlSearch) params.search = urlSearch;

        const res = await API.get(`/shops/${activeShop.shop_id}/products/paginated`, {
          params,
          signal: controller.signal,
        });
        setProducts(res.data.items || []);
        setTotal(res.data.total || 0);
        setTotalPages(res.data.total_pages || 1);
        if (res.data.status_counts) setStatusCounts(res.data.status_counts);
        if (res.data.categories) setCategories(res.data.categories);
      } catch (err) {
        if (err.name !== 'CanceledError') {
          console.error('Failed to load products:', err);
        }
      } finally {
        setLoading(false);
      }
    };

    fetchProducts();
    return () => controller.abort();
  }, [activeShop, page, pageSize, statusFilter, categoryFilter, urlSearch, sortBy, sortDir]);

  const handleSort = useCallback(
    (colKey) => {
      const nextDir = sortBy === colKey && sortDir === 'asc' ? 'desc' : 'asc';
      updateParams({ sort_by: colKey, sort_dir: nextDir }, true);
    },
    [sortBy, sortDir, updateParams]
  );

  const exportCSV = async () => {
    if (!activeShop) return;
    try {
      setExporting(true);
      const params = {};
      if (statusFilter !== 'All') params.status_filter = statusFilter;
      if (categoryFilter !== 'All') params.category = categoryFilter;
      if (urlSearch) params.search = urlSearch;
      const res = await API.get(`/shops/${activeShop.shop_id}/products`, { params });
      const headers = 'Product ID,Product Name,Category,Selling Price,Available Stock,Past Sales Records,Different Prices Tried,Prediction Status\n';
      const rows = (res.data || [])
        .map(
          (p) =>
            `"${p.external_code}","${(p.product_name || '').replace(/"/g, '""')}","${p.category}",${p.current_price},${p.available_stock ?? 0},${p.record_count},${p.price_point_count},"${p.data_sufficiency_status}"`
        )
        .join('\n');
      const blob = new Blob([headers + rows], { type: 'text/csv' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `products_${activeShop?.shop_name || 'shop'}.csv`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Export failed:', err);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Top Title & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Products & Past Sales</h1>
          <p className="text-sm text-slate-400 mt-1">
            Browse all products from your uploaded sales files, check available stock, and see which items are ready for price suggestions.
          </p>
        </div>

        <button
          onClick={exportCSV}
          disabled={exporting || total === 0}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-purple-600/20 text-purple-300 border border-purple-500/30 hover:bg-purple-600/30 disabled:opacity-50 font-semibold text-xs transition self-start sm:self-auto"
        >
          <Download className="w-4 h-4" />
          <span>{exporting ? 'Exporting...' : 'Download Product List (CSV)'}</span>
        </button>
      </div>

      {/* Filter Row: Search, Category Filter & Status Pills */}
      <div className="space-y-3 bg-[#121726] border border-slate-800 p-4 rounded-2xl">
        <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-3">
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 flex-1">
            <div className="relative flex-1 min-w-[220px] max-w-md">
              <Search className="w-4 h-4 text-slate-500 absolute left-3.5 top-2.5" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search by product name, ID, or category..."
                className="w-full bg-[#181E30] border border-slate-700 rounded-xl pl-10 pr-8 py-2 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-purple-500"
              />
              {searchInput && (
                <button
                  type="button"
                  onClick={() => setSearchInput('')}
                  className="absolute right-2.5 top-2.5 text-slate-400 hover:text-white"
                  title="Clear search"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            {categories.length > 0 && (
              <select
                value={categoryFilter}
                onChange={(e) => updateParams({ category: e.target.value }, true)}
                aria-label="Filter by category"
                className="bg-[#181E30] border border-slate-700 rounded-xl px-3.5 py-2 text-xs font-semibold text-slate-200 focus:outline-none focus:border-purple-500 cursor-pointer"
              >
                <option value="All" className="bg-slate-900">All Categories ({categories.length})</option>
                {categories.map((cat) => (
                  <option key={cat} value={cat} className="bg-slate-900">
                    {cat}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {[
              { key: 'All', label: 'All', countKey: 'All' },
              { key: 'ML READY', label: 'Ready for Predictions', countKey: 'ML READY' },
              { key: 'LIMITED DATA', label: 'Limited Past Sales', countKey: 'LIMITED DATA' },
              { key: 'COLD START', label: 'Not Enough Sales History', countKey: 'COLD START' },
            ].map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => updateParams({ status: tab.key }, true)}
                className={`px-3 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap transition ${
                  statusFilter === tab.key
                    ? 'bg-gradient-to-r from-purple-600 to-indigo-600 text-white shadow-md shadow-purple-600/30'
                    : 'bg-[#181E30] text-slate-400 hover:text-slate-200 border border-slate-700/60'
                }`}
              >
                {tab.label} ({(statusCounts[tab.countKey] || 0).toLocaleString()})
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Products Table Card */}
      <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-300">
            <thead className="bg-[#181E30] text-xs font-semibold text-slate-400 border-b border-slate-800">
              <tr>
                <SortableHeader label="Product" sortKey="product_name" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-5 py-3.5 min-w-[210px]" />
                <SortableHeader label="Category" sortKey="category" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3.5" />
                <SortableHeader label="Selling Price" sortKey="current_price" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3.5" />
                <SortableHeader label="Profit / Unit" sortKey="estimated_unit_profit" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3.5" />
                <SortableHeader label="Available Stock" sortKey="available_stock" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3.5" />
                <SortableHeader label="Past Sales" sortKey="record_count" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3.5" />
                <SortableHeader label="Prediction Status" sortKey="data_sufficiency_status" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3.5" />
                <th className="px-5 py-3.5 text-right whitespace-nowrap">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-6 py-14 text-center text-slate-400">
                    <RefreshCw className="w-6 h-6 text-purple-400 animate-spin mx-auto mb-2" />
                    <p className="text-xs font-medium">Loading products...</p>
                  </td>
                </tr>
              ) : products.length > 0 ? (
                products.map((p) => (
                  <tr key={p.product_id} className="hover:bg-slate-900/40 transition">
                    <td className="px-5 py-3.5 font-semibold text-white max-w-[260px]">
                      <div className="min-w-0">
                        <p className="text-sm font-bold truncate" title={p.product_name}>
                          {p.product_name}
                        </p>
                        <p className="text-[11px] text-slate-500 truncate" title={`ID: ${p.external_code}`}>
                          ID: {p.external_code}
                        </p>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-300 whitespace-nowrap max-w-[150px] truncate" title={p.category}>
                      {p.category}
                    </td>
                    <td className="px-4 py-3.5 text-xs font-semibold text-white whitespace-nowrap">
                      ₹{Number(p.current_price || 0).toFixed(2)}
                    </td>
                    <td className="px-4 py-3.5 text-xs font-semibold whitespace-nowrap">
                      {p.cost_price !== null && p.cost_price !== undefined ? (
                        <span className={(p.estimated_unit_profit || 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                          ₹{Number(p.estimated_unit_profit || 0).toFixed(2)}
                        </span>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-300 whitespace-nowrap">
                      {(p.available_stock ?? 0).toLocaleString()} units
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-300 whitespace-nowrap">
                      {p.record_count} days
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <StatusBadge status={p.data_sufficiency_status} />
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      <button
                        onClick={() => navigate(`/products/${p.product_id}`)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#181E30] border border-slate-700 text-purple-400 hover:text-white hover:bg-purple-600 text-xs font-semibold transition"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>View</span>
                      </button>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={8} className="px-6 py-12 text-center text-slate-500">
                    <Package className="w-10 h-10 mx-auto mb-2 text-slate-600" />
                    <p className="text-xs font-semibold text-slate-300">
                      {urlSearch || statusFilter !== 'All' || categoryFilter !== 'All'
                        ? 'No products match your search or filter'
                        : 'No products uploaded yet'}
                    </p>
                    <p className="text-[11px] text-slate-500 mt-1">
                      {urlSearch || statusFilter !== 'All' || categoryFilter !== 'All'
                        ? 'Try clearing your search box or switching the filter tabs above.'
                        : 'Upload your sales CSV file to add products.'}
                    </p>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <Pagination
          page={page}
          pageSize={pageSize}
          total={total}
          totalPages={totalPages}
          onPageChange={(nextPage) => updateParams({ page: nextPage })}
          onPageSizeChange={(nextSize) => updateParams({ page_size: nextSize }, true)}
          itemLabel="products"
        />
      </div>
    </div>
  );
};
