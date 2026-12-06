import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Info,
  Play,
  RefreshCw,
  Search,
  X,
} from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from 'recharts';
import { useShop } from '../context/ShopContext';
import { StatusBadge } from '../components/common/Badge';
import { ProductSearchSelect } from '../components/common/ProductSearchSelect';
import { Pagination, SortableHeader } from '../components/common/Pagination';
import API from '../services/api';

const MODEL_LABELS = {
  'Random Forest': 'Smart Sales Pattern',
  'XGBoost': 'Detailed Trend Pattern',
  'Statistical Fallback': 'Simple Average Backup',
};

export const PriceResponse = () => {
  const { activeShop } = useShop();
  const [searchParams] = useSearchParams();
  const initialPid = searchParams.get('product_id') || '';

  const [selectedPid, setSelectedPid] = useState(initialPid);
  const [preferredModel, setPreferredModel] = useState('');
  const [scenarioFilter, setScenarioFilter] = useState('feasible');
  const [tableSearch, setTableSearch] = useState('');
  const [sortBy, setSortBy] = useState('candidate_price');
  const [sortDir, setSortDir] = useState('asc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleProductChange = useCallback((pid) => {
    setSelectedPid(pid);
  }, []);

  useEffect(() => {
    if (activeShop && selectedPid) {
      runEstimation(selectedPid, preferredModel);
    }
  }, [activeShop, selectedPid]);

  const runEstimation = async (pid, modelPref) => {
    setError('');
    setLoading(true);
    setPage(1);
    try {
      const res = await API.post(`/shops/${activeShop.shop_id}/products/${pid}/price-response/estimate`, {
        num_steps: 7,
        preferred_model: modelPref || null,
      });
      setResult(res.data);
    } catch (err) {
      setResult(null);
      setError(err.response?.data?.detail || 'Not enough past sales yet to check how price changes affect sales.');
    } finally {
      setLoading(false);
    }
  };

  // Chart series sorted numerically by candidate_price
  const chartData = useMemo(() => {
    if (!result?.scenarios) return [];
    const byPrice = {};
    result.scenarios.forEach((s) => {
      const pKey = Number(s.candidate_price);
      if (!byPrice[pKey]) {
        byPrice[pKey] = { numericPrice: pKey, price: `₹${pKey}` };
      }
      if (s.promotion_type === 'No Promotion') {
        byPrice[pKey].no_promo = s.estimated_daily_demand;
      } else {
        byPrice[pKey].with_discount = s.estimated_daily_demand;
      }
    });
    return Object.values(byPrice).sort((a, b) => a.numericPrice - b.numericPrice);
  }, [result]);

  // Filter, search, sort, and paginate scenario rows cleanly
  const processedScenarios = useMemo(() => {
    if (!result) return [];
    const baseList =
      scenarioFilter === 'rejected'
        ? result.rejected_scenarios || []
        : scenarioFilter === 'all'
          ? [...(result.scenarios || []), ...(result.rejected_scenarios || [])]
          : result.scenarios || [];

    const q = tableSearch.trim().toLowerCase();
    const filtered = q
      ? baseList.filter((s) => {
          const offerLabel = s.promotion_type === 'No Promotion' ? 'regular price' : 'discount offer';
          const ruleNote = (s.constraint_notes || []).join(' ').toLowerCase();
          return (
            String(s.candidate_price).includes(q) ||
            offerLabel.includes(q) ||
            `${s.discount_pct}%`.includes(q) ||
            ruleNote.includes(q)
          );
        })
      : [...baseList];

    filtered.sort((a, b) => {
      let av;
      let bv;
      if (sortBy === 'promotion_type') {
        av = a.promotion_type || '';
        bv = b.promotion_type || '';
        const cmp = av.localeCompare(bv);
        return sortDir === 'asc' ? cmp : -cmp;
      }
      if (sortBy === 'fulfilled_demand') {
        av = Number(a.fulfilled_demand ?? a.estimated_7d_demand ?? 0);
        bv = Number(b.fulfilled_demand ?? b.estimated_7d_demand ?? 0);
      } else if (sortBy === 'estimated_7d_revenue') {
        av = Number(a.estimated_7d_revenue ?? (a.estimated_daily_revenue || 0) * 7);
        bv = Number(b.estimated_7d_revenue ?? (b.estimated_daily_revenue || 0) * 7);
      } else {
        av = Number(a[sortBy] ?? 0);
        bv = Number(b[sortBy] ?? 0);
      }
      const cmp = av - bv;
      return sortDir === 'asc' ? cmp : -cmp;
    });

    return filtered;
  }, [result, scenarioFilter, tableSearch, sortBy, sortDir]);

  const totalPages = Math.max(1, Math.ceil(processedScenarios.length / pageSize));
  const paginatedScenarios = useMemo(() => {
    const safePage = Math.min(page, totalPages);
    const start = (safePage - 1) * pageSize;
    return processedScenarios.slice(start, start + pageSize);
  }, [processedScenarios, page, pageSize, totalPages]);

  const handleSort = useCallback(
    (colKey) => {
      const nextDir = sortBy === colKey && sortDir === 'asc' ? 'desc' : 'asc';
      setSortBy(colKey);
      setSortDir(nextDir);
      setPage(1);
    },
    [sortBy, sortDir]
  );

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
            <Activity className="w-6 h-6 text-purple-400" />
            <span>How Price Changes Affect Sales</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Compare different prices and offers to see how they may change your expected sales and profit earned.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <ProductSearchSelect
            shopId={activeShop?.shop_id}
            value={selectedPid}
            onChange={handleProductChange}
            preferMlReady
            placeholder="Search or select product..."
          />

          <select
            value={preferredModel}
            onChange={(e) => setPreferredModel(e.target.value)}
            aria-label="Prediction method"
            className="bg-[#121726] border border-slate-700 text-xs font-semibold text-slate-200 rounded-xl px-4 py-2.5 focus:outline-none cursor-pointer"
          >
            <option value="" className="bg-slate-900">Auto-Pick Most Accurate Method</option>
            <option value="Random Forest" className="bg-slate-900">Smart Sales Pattern</option>
            <option value="XGBoost" className="bg-slate-900">Detailed Trend Pattern</option>
            <option value="Statistical Fallback" className="bg-slate-900">Simple Average Backup</option>
          </select>

          <button
            onClick={() => runEstimation(selectedPid, preferredModel)}
            disabled={loading || !selectedPid}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 text-white font-semibold text-xs shadow-lg shadow-purple-600/30 hover:from-purple-500 hover:to-indigo-500 transition disabled:opacity-50"
          >
            {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            <span>Compare Prices</span>
          </button>
        </div>
      </div>

      {/* Simple Helpful Guide Notice */}
      <div className="p-4 rounded-2xl bg-indigo-500/10 border border-indigo-500/30 text-indigo-200 text-xs flex items-start gap-3">
        <Info className="w-4 h-4 text-indigo-400 flex-shrink-0 mt-0.5" />
        <div>
          <strong className="text-indigo-300">About These Numbers: </strong>
          These estimates show patterns from your past sales. They are a helpful guide alongside your own shop experience, not a guarantee of exact sales.
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs font-medium flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && (
        <div className="text-center py-12 text-slate-400 text-sm">
          <RefreshCw className="w-7 h-7 text-purple-400 animate-spin mx-auto mb-2" />
          <p>Checking how different prices and offers affected your past sales...</p>
        </div>
      )}

      {result && !loading && (
        <div className="space-y-6">
          {result.is_fallback && (
            <div className="p-4 rounded-2xl bg-sky-500/10 border border-sky-500/30 text-sky-200 text-xs flex items-start gap-3">
              <Info className="w-4 h-4 text-sky-400 flex-shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <p className="font-bold text-sky-300">Using Simple Average Backup</p>
                <p className="text-sky-200/90">
                  This product has limited past sales or only one past price, so we estimated how price changes affect sales using standard retail patterns.
                </p>
              </div>
            </div>
          )}

          {result.warnings?.length > 0 && !result.sufficient_price_variation && (
            <div className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs space-y-1">
              <div className="flex items-center gap-2 font-bold text-amber-200">
                <AlertTriangle className="w-4 h-4" />
                <span>Limited Past Price Changes</span>
              </div>
              <p>• You tried {result.distinct_prices} price(s) in past sales and {result.promo_observations} offer days. Trying more price levels over time makes predictions sharper.</p>
            </div>
          )}

          {/* Top Summary Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4">
              <p className="text-[11px] text-slate-400">Prediction Method Used</p>
              <p className="text-base font-bold text-white mt-1">
                {MODEL_LABELS[result.selected_model] || result.selected_model}
              </p>
            </div>
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4">
              <p className="text-[11px] text-slate-400">Prices Tried in Past Sales</p>
              <div className="flex items-center gap-2 mt-1">
                <span className="text-lg font-bold text-white">{result.distinct_prices} prices</span>
                <StatusBadge status={result.sufficient_price_variation ? 'VALID' : 'WARNING'} />
              </div>
            </div>
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4">
              <p className="text-[11px] text-slate-400">Days With Discount Offers</p>
              <p className="text-lg font-bold text-purple-400 mt-1">{result.promo_observations} days</p>
            </div>
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4">
              <p className="text-[11px] text-slate-400">Safe Selling Price Range</p>
              <p className="text-lg font-bold text-emerald-400 mt-1">
                ₹{result.range_min_price.toFixed(2)} – ₹{result.range_max_price.toFixed(2)}
              </p>
            </div>
          </div>

          {/* Chart + Prediction Accuracy */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-[#121726] border border-slate-800 rounded-2xl p-6">
              <h3 className="text-sm font-bold text-white mb-1">Expected Daily Sales at Different Prices</h3>
              <p className="text-xs text-slate-400 mb-4">Comparing Regular Price vs Offering a % Discount</p>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <XAxis dataKey="price" stroke="#64748B" fontSize={11} tickLine={false} />
                    <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                    <Tooltip contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }} />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Line type="monotone" dataKey="no_promo" name="Regular Price (No Offer)" stroke="#8B5CF6" strokeWidth={2.5} connectNulls />
                    <Line type="monotone" dataKey="with_discount" name="With Discount Offer" stroke="#10B981" strokeWidth={2.5} connectNulls />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 space-y-4">
              <h3 className="text-sm font-bold text-white">Prediction Accuracy</h3>
              <div className="space-y-3">
                {result.comparisons?.length > 0 ? (
                  result.comparisons.map((c) => (
                    <div
                      key={c.model_name}
                      className={`p-3.5 rounded-xl border ${
                        c.is_selected ? 'bg-purple-950/30 border-purple-500/40' : 'bg-[#181E30] border-slate-800'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-white">{MODEL_LABELS[c.model_name] || c.model_name}</span>
                        {c.is_selected && <CheckCircle2 className="w-4 h-4 text-emerald-400" />}
                      </div>
                      <div className="grid grid-cols-3 gap-2 mt-2 text-[11px] text-slate-400">
                        <span>Avg Miss: <strong className="text-slate-200">{c.mae}</strong></span>
                        <span>Max Miss: <strong className="text-slate-200">{c.rmse}</strong></span>
                        <span>Miss %: <strong className="text-purple-300">{c.wape}%</strong></span>
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-400">Accuracy scores appear once at least 4 days of past sales are recorded.</p>
                )}
              </div>

              {result.promo_breakdown && (
                <div className="pt-3 border-t border-slate-800 text-xs space-y-1.5 text-slate-400">
                  <p className="font-semibold text-slate-300">Miss % Breakdown:</p>
                  {result.promo_breakdown.no_promotion && (
                    <p>• Regular Price Days: {result.promo_breakdown.no_promotion.wape}%</p>
                  )}
                  {result.promo_breakdown.with_promotion && (
                    <p>• Discount Offer Days: {result.promo_breakdown.with_promotion.wape}%</p>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Compare Different Prices & Offers Table */}
          <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
            <div className="p-5 border-b border-slate-800 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold text-white">Compare Different Prices & Offers</h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Shows expected units to sell, total sales amount, and profit earned within your available stock ({result.available_stock ?? 100} units) and purchase cost (₹{result.cost_price?.toFixed(2)}).
                  </p>
                </div>

                <div className="flex items-center gap-1.5 bg-[#181E30] p-1 rounded-xl border border-slate-800 text-xs">
                  <button
                    onClick={() => {
                      setScenarioFilter('feasible');
                      setPage(1);
                    }}
                    className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                      scenarioFilter === 'feasible' ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Follows Rules ({result.filter_summary?.feasible_count ?? result.scenarios?.length ?? 0})
                  </button>
                  <button
                    onClick={() => {
                      setScenarioFilter('rejected');
                      setPage(1);
                    }}
                    className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                      scenarioFilter === 'rejected' ? 'bg-rose-500/20 text-rose-300 border border-rose-500/30' : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Breaks Rules ({result.filter_summary?.rejected_count ?? result.rejected_scenarios?.length ?? 0})
                  </button>
                  <button
                    onClick={() => {
                      setScenarioFilter('all');
                      setPage(1);
                    }}
                    className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                      scenarioFilter === 'all' ? 'bg-purple-500/20 text-purple-300 border border-purple-500/30' : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    All ({result.filter_summary?.total_evaluated ?? ((result.scenarios?.length || 0) + (result.rejected_scenarios?.length || 0))})
                  </button>
                </div>
              </div>

              <div className="relative w-full sm:w-72">
                <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={tableSearch}
                  onChange={(e) => {
                    setTableSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Filter by price, offer, or rule..."
                  className="w-full bg-[#181E30] border border-slate-700 rounded-xl pl-8 pr-7 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-purple-500"
                />
                {tableSearch && (
                  <button
                    type="button"
                    onClick={() => {
                      setTableSearch('');
                      setPage(1);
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
                    <SortableHeader label="Try Price" sortKey="candidate_price" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3" />
                    <SortableHeader label="Offer Type" sortKey="promotion_type" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3" />
                    <SortableHeader label="Discount" sortKey="discount_pct" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3" />
                    <SortableHeader label="Daily Units Expected" sortKey="estimated_daily_demand" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3" />
                    <SortableHeader label="7-Day Expected Units" sortKey="fulfilled_demand" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3" />
                    <SortableHeader label="Total Sales Amount" sortKey="estimated_7d_revenue" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3" />
                    <SortableHeader label="Profit Earned" sortKey="estimated_7d_gross_profit" currentSortBy={sortBy} currentSortDir={sortDir} onSort={handleSort} className="px-4 py-3" />
                    <th className="px-4 py-3 text-right whitespace-nowrap">Price Rule Check</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {paginatedScenarios.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                        {scenarioFilter === 'rejected'
                          ? 'No prices broke your shop rules.'
                          : 'No prices match your current search or shop rules.'}
                      </td>
                    </tr>
                  ) : (
                    paginatedScenarios.map((s, idx) => (
                      <tr key={`${s.candidate_price}-${s.promotion_type}-${idx}`} className={s.is_feasible === false ? 'bg-rose-950/10 hover:bg-rose-950/20 opacity-85' : 'hover:bg-slate-900/40'}>
                        <td className="px-4 py-3 font-bold text-white whitespace-nowrap">₹{s.candidate_price.toFixed(2)}</td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className={`inline-block whitespace-nowrap px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                            s.promotion_type === 'No Promotion'
                              ? 'bg-slate-800 text-slate-300'
                              : 'bg-purple-500/15 text-purple-300 border border-purple-500/30'
                          }`}>
                            {s.promotion_type === 'No Promotion' ? 'Regular Price' : 'Discount Offer'}
                          </span>
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">{s.discount_pct}%</td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className="font-semibold text-emerald-400">{s.estimated_daily_demand} units</span>
                          <span className="text-[11px] text-slate-500 ml-1.5">[{s.uncertainty_low_daily}–{s.uncertainty_high_daily}]</span>
                        </td>
                        <td className="px-4 py-3 text-slate-200 whitespace-nowrap">
                          <span className="font-semibold">{s.fulfilled_demand ?? s.estimated_7d_demand} units</span>
                          {s.inventory_capped && (
                            <span className="ml-1.5 px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[10px]">
                              Stock limit ({s.estimated_7d_demand} wanted)
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-slate-200 whitespace-nowrap">₹{(s.estimated_7d_revenue ?? s.estimated_daily_revenue * 7).toFixed(2)}</td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className={`font-bold ${(s.estimated_7d_gross_profit ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                            ₹{(s.estimated_7d_gross_profit ?? 0).toFixed(2)}
                          </span>
                          <span className="text-[11px] text-slate-400 ml-1.5">({s.profit_margin_pct ?? 0}%)</span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          {s.is_feasible === false ? (
                            <div className="inline-flex flex-col items-end gap-0.5">
                              <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30">
                                Breaks Rule
                              </span>
                              {s.constraint_notes?.[0] && (
                                <span className="text-[10px] text-rose-300/90 max-w-[220px] truncate" title={s.constraint_notes.join(' ')}>
                                  {s.constraint_notes[0]}
                                </span>
                              )}
                            </div>
                          ) : (
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                              OK
                            </span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <Pagination
              page={page}
              pageSize={pageSize}
              total={processedScenarios.length}
              totalPages={totalPages}
              onPageChange={setPage}
              onPageSizeChange={(nextSize) => {
                setPageSize(nextSize);
                setPage(1);
              }}
              itemLabel="price options"
            />
          </div>
        </div>
      )}
    </div>
  );
};
