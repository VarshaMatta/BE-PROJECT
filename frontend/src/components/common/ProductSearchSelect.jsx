import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Search, ChevronDown, Check, Package, RefreshCw, X } from 'lucide-react';
import { StatusBadge } from './Badge';
import API from '../../services/api';

const SEARCH_CACHE = new Map();
const PAGE_BATCH_SIZE = 25;

export const clearProductSearchCache = () => {
  SEARCH_CACHE.clear();
};

const setCache = (key, data) => {
  if (SEARCH_CACHE.size >= 60) {
    const firstKey = SEARCH_CACHE.keys().next().value;
    SEARCH_CACHE.delete(firstKey);
  }
  SEARCH_CACHE.set(key, data);
};

export const ProductSearchSelect = React.memo(({
  shopId,
  value,
  onChange,
  preferMlReady = false,
  placeholder = 'Select a product...',
  className = '',
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [options, setOptions] = useState([]);
  const [totalMatches, setTotalMatches] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [selectedItem, setSelectedItem] = useState(null);

  const containerRef = useRef(null);
  const searchInputRef = useRef(null);
  const autoPickedShopRef = useRef(null);

  // Reset cached dropdown state when switching active shop
  useEffect(() => {
    setOptions([]);
    setSelectedItem(null);
    setPage(1);
    setSearchTerm('');
    setDebouncedQuery('');
  }, [shopId]);

  // Debounce search input to prevent excessive API calls while typing
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(searchTerm.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  // Close on click outside or Escape
  useEffect(() => {
    const handleOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    const handleEsc = (e) => {
      if (e.key === 'Escape') setIsOpen(false);
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleEsc);
    };
  }, []);

  // Focus search input when opening
  useEffect(() => {
    if (isOpen && searchInputRef.current) {
      setTimeout(() => searchInputRef.current?.focus(), 30);
    }
  }, [isOpen]);

  // Ensure initial default product is picked without loading all shop products
  useEffect(() => {
    if (!shopId) return;
    if (value) return;
    if (autoPickedShopRef.current === shopId) return;
    autoPickedShopRef.current = shopId;

    let cancelled = false;
    const pickInitial = async () => {
      try {
        if (preferMlReady) {
          const mlRes = await API.get(`/shops/${shopId}/products/paginated`, {
            params: { status_filter: 'ML READY', page: 1, page_size: 1 },
          });
          if (!cancelled && mlRes.data?.items?.length > 0) {
            const first = mlRes.data.items[0];
            setSelectedItem(first);
            onChange(String(first.product_id), first);
            return;
          }
        }
        const anyRes = await API.get(`/shops/${shopId}/products/paginated`, {
          params: { page: 1, page_size: 1 },
        });
        if (!cancelled && anyRes.data?.items?.length > 0) {
          const first = anyRes.data.items[0];
          setSelectedItem(first);
          onChange(String(first.product_id), first);
        }
      } catch (err) {
        console.error('Failed to pick initial product:', err);
      }
    };
    pickInitial();
    return () => {
      cancelled = true;
    };
  }, [shopId, value, preferMlReady, onChange]);

  // Keep selected product label visible even when filtered/paginated
  useEffect(() => {
    if (!shopId || !value) {
      if (!value) setSelectedItem(null);
      return;
    }
    const matchInOptions = options.find((p) => String(p.product_id) === String(value));
    if (matchInOptions) {
      setSelectedItem(matchInOptions);
      return;
    }
    if (selectedItem && String(selectedItem.product_id) === String(value)) {
      return;
    }

    let cancelled = false;
    API.get(`/shops/${shopId}/products/${value}`)
      .then((res) => {
        if (!cancelled && res.data) {
          setSelectedItem({
            product_id: res.data.product_id,
            product_name: res.data.product_name,
            external_code: res.data.external_code,
            category: res.data.category,
            current_price: res.data.current_price,
            data_sufficiency_status: res.data.data_sufficiency_status,
          });
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [shopId, value, options, selectedItem]);

  const fetchBatch = useCallback(
    async (targetPage, queryText, append) => {
      if (!shopId) return;
      const cacheKey = `${shopId}|${queryText}|${targetPage}|${PAGE_BATCH_SIZE}`;
      if (SEARCH_CACHE.has(cacheKey)) {
        const cached = SEARCH_CACHE.get(cacheKey);
        setTotalMatches(cached.total);
        setOptions((prev) => (append ? [...prev, ...cached.items] : cached.items));
        return;
      }

      const controller = new AbortController();
      setLoading(true);
      try {
        const res = await API.get(`/shops/${shopId}/products/paginated`, {
          params: {
            search: queryText || undefined,
            page: targetPage,
            page_size: PAGE_BATCH_SIZE,
            sort_by: 'product_name',
            sort_dir: 'asc',
          },
          signal: controller.signal,
        });
        const payload = res.data || { items: [], total: 0 };
        setCache(cacheKey, payload);
        setTotalMatches(payload.total || 0);
        setOptions((prev) => {
          if (!append) return payload.items || [];
          const seen = new Set(prev.map((x) => x.product_id));
          return [...prev, ...(payload.items || []).filter((x) => !seen.has(x.product_id))];
        });
      } catch (err) {
        if (err.name !== 'CanceledError') {
          console.error('Product dropdown search error:', err);
        }
      } finally {
        setLoading(false);
      }
      return () => controller.abort();
    },
    [shopId]
  );

  // Load initial/debounced page when open (or on shop change)
  useEffect(() => {
    if (!isOpen || !shopId) return;
    fetchBatch(page, debouncedQuery, page > 1);
  }, [isOpen, shopId, page, debouncedQuery, fetchBatch]);

  const handleSelect = (product) => {
    setSelectedItem(product);
    onChange(String(product.product_id), product);
    setIsOpen(false);
  };

  return (
    <div ref={containerRef} className={`relative w-full sm:w-72 ${className}`}>
      <button
        type="button"
        onClick={() => setIsOpen((o) => !o)}
        className="w-full flex items-center justify-between gap-2 bg-[#121726] border border-slate-700 hover:border-purple-500/60 text-xs font-semibold text-slate-200 rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-purple-500 transition text-left"
      >
        <div className="min-w-0 flex-1 flex items-center gap-2">
          <Package className="w-3.5 h-3.5 text-purple-400 flex-shrink-0" />
          {selectedItem ? (
            <span className="truncate" title={`${selectedItem.product_name} (${selectedItem.external_code})`}>
              {selectedItem.product_name}{' '}
              <span className="text-slate-400 font-normal">
                (₹{Number(selectedItem.current_price || 0).toFixed(2)})
              </span>
            </span>
          ) : (
            <span className="text-slate-400 truncate">{placeholder}</span>
          )}
        </div>
        <ChevronDown className={`w-4 h-4 text-slate-400 flex-shrink-0 transition ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {isOpen && (
        <div className="absolute right-0 sm:left-0 mt-1.5 w-full sm:w-96 max-w-[calc(100vw-2rem)] bg-[#121726] border border-slate-700 rounded-2xl shadow-2xl z-50 overflow-hidden">
          {/* Search input inside dropdown */}
          <div className="p-2.5 border-b border-slate-800 bg-[#151B2E]">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
              <input
                ref={searchInputRef}
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Type product name, ID, or category..."
                className="w-full bg-[#0F1424] border border-slate-700 rounded-lg pl-8 pr-7 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-purple-500"
              />
              {searchTerm && (
                <button
                  type="button"
                  onClick={() => setSearchTerm('')}
                  className="absolute right-2 top-2 text-slate-400 hover:text-white"
                  title="Clear search"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
            <div className="flex items-center justify-between text-[10px] text-slate-400 mt-1.5 px-1">
              <span>
                Showing {options.length} of {totalMatches.toLocaleString()} matching products
              </span>
              {loading && <RefreshCw className="w-3 h-3 animate-spin text-purple-400" />}
            </div>
          </div>

          {/* Bounded virtual-friendly list */}
          <div className="max-h-64 overflow-y-auto divide-y divide-slate-800/50">
            {options.length === 0 && !loading ? (
              <div className="p-5 text-center text-xs text-slate-400">
                No matching products found{debouncedQuery ? ` for "${debouncedQuery}"` : ''}.
              </div>
            ) : (
              options.map((p) => {
                const isSelected = String(p.product_id) === String(value);
                return (
                  <button
                    key={p.product_id}
                    type="button"
                    onClick={() => handleSelect(p)}
                    className={`w-full px-3.5 py-2.5 text-left flex items-center justify-between gap-2 text-xs hover:bg-purple-600/15 transition ${
                      isSelected ? 'bg-purple-950/40 text-white' : 'text-slate-200'
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="font-semibold truncate">{p.product_name}</p>
                      <p className="text-[10px] text-slate-400 truncate">
                        ID: {p.external_code} • {p.category} • ₹{Number(p.current_price || 0).toFixed(2)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <StatusBadge status={p.data_sufficiency_status} />
                      {isSelected && <Check className="w-3.5 h-3.5 text-emerald-400" />}
                    </div>
                  </button>
                );
              })
            )}
          </div>

          {options.length < totalMatches && (
            <button
              type="button"
              onClick={() => setPage((prev) => prev + 1)}
              disabled={loading}
              className="w-full py-2 text-center text-[11px] font-semibold text-purple-300 hover:text-white bg-[#181E30] border-t border-slate-800 transition"
            >
              {loading
                ? 'Loading more...'
                : `Show next ${Math.min(PAGE_BATCH_SIZE, totalMatches - options.length)} matching products`}
            </button>
          )}
        </div>
      )}
    </div>
  );
});
