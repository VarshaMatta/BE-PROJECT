import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Info,
  Play,
  RefreshCw,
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
import API from '../services/api';

const MODEL_LABELS = {
  'Random Forest': 'Smart Pattern AI (Random Forest)',
  'XGBoost': 'Advanced Trend AI (XGBoost)',
  'Statistical Fallback': 'Statistical Baseline (Fallback)',
};

export const PriceResponse = () => {
  const { activeShop } = useShop();
  const [searchParams] = useSearchParams();
  const initialPid = searchParams.get('product_id') || '';

  const [products, setProducts] = useState([]);
  const [selectedPid, setSelectedPid] = useState(initialPid);
  const [preferredModel, setPreferredModel] = useState('');
  const [scenarioFilter, setScenarioFilter] = useState('feasible');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (activeShop) {
      loadProducts();
    }
  }, [activeShop]);

  useEffect(() => {
    if (activeShop && selectedPid) {
      runEstimation(selectedPid, preferredModel);
    }
  }, [activeShop, selectedPid]);

  const loadProducts = async () => {
    try {
      const res = await API.get(`/shops/${activeShop.shop_id}/products`);
      setProducts(res.data);
      if (!selectedPid && res.data.length > 0) {
        const mlReady = res.data.find((p) => p.data_sufficiency_status === 'ML READY');
        setSelectedPid(String((mlReady || res.data[0]).product_id));
      }
    } catch (err) {
      console.error(err);
    }
  };

  const runEstimation = async (pid, modelPref) => {
    setError('');
    setLoading(true);
    try {
      const res = await API.post(`/shops/${activeShop.shop_id}/products/${pid}/price-response/estimate`, {
        num_steps: 7,
        preferred_model: modelPref || null,
      });
      setResult(res.data);
    } catch (err) {
      setResult(null);
      setError(err.response?.data?.detail || 'Not enough past sales data yet to check price & offer impact.');
    } finally {
      setLoading(false);
    }
  };

  // Build chart data sorted strictly numerically by candidate_price
  const chartData = [];
  if (result?.scenarios) {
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
    Object.values(byPrice)
      .sort((a, b) => a.numericPrice - b.numericPrice)
      .forEach((v) => chartData.push(v));
  }

  const displayedScenarios = !result
    ? []
    : scenarioFilter === 'rejected'
      ? (result.rejected_scenarios || [])
      : scenarioFilter === 'all'
        ? [...(result.scenarios || []), ...(result.rejected_scenarios || [])].sort((a, b) => a.candidate_price - b.candidate_price)
        : (result.scenarios || []);

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
            <Activity className="w-6 h-6 text-purple-400" />
            <span>Price & Offer Impact Estimator</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Explore how different prices and percentage discounts may affect daily customer demand.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={selectedPid}
            onChange={(e) => setSelectedPid(e.target.value)}
            className="bg-[#121726] border border-slate-700 text-xs font-semibold text-slate-200 rounded-xl px-4 py-2.5 focus:outline-none"
          >
            {products.map((p) => (
              <option key={p.product_id} value={p.product_id} className="bg-slate-900">
                {p.product_name}
              </option>
            ))}
          </select>

          <select
            value={preferredModel}
            onChange={(e) => setPreferredModel(e.target.value)}
            className="bg-[#121726] border border-slate-700 text-xs font-semibold text-slate-200 rounded-xl px-4 py-2.5 focus:outline-none"
          >
            <option value="" className="bg-slate-900">Auto-Pick Most Accurate Method</option>
            <option value="Random Forest" className="bg-slate-900">Smart Pattern AI (Random Forest)</option>
            <option value="XGBoost" className="bg-slate-900">Advanced Trend AI (XGBoost)</option>
            <option value="Statistical Fallback" className="bg-slate-900">Statistical Baseline (Fallback)</option>
          </select>

          <button
            onClick={() => runEstimation(selectedPid, preferredModel)}
            disabled={loading || !selectedPid}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 text-white font-semibold text-xs shadow-lg shadow-purple-600/30 hover:from-purple-500 hover:to-indigo-500 transition disabled:opacity-50"
          >
            {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            <span>Check Price Impact</span>
          </button>
        </div>
      </div>

      {/* Plain-language Non-Causal Notice */}
      <div className="p-4 rounded-2xl bg-indigo-500/10 border border-indigo-500/30 text-indigo-200 text-xs flex items-start gap-3">
        <Info className="w-4 h-4 text-indigo-400 flex-shrink-0 mt-0.5" />
        <div>
          <strong className="text-indigo-300">Note on Estimates: </strong>
          These numbers show patterns observed in your past sales records — they do not guarantee exact future customer response when prices change. Use them as a helpful guide alongside your own shop experience.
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
          <p>Checking how past prices & offers affected your daily sales...</p>
        </div>
      )}

      {result && !loading && (
        <div className="space-y-6">
          {result.is_fallback && (
            <div className="p-4 rounded-2xl bg-sky-500/10 border border-sky-500/30 text-sky-200 text-xs flex items-start gap-3">
              <Info className="w-4 h-4 text-sky-400 flex-shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <p className="font-bold text-sky-300">
                  Statistical Fallback Mode Active ({result.fallback_method || 'Price-Elasticity Estimate'})
                </p>
                <p className="text-sky-200/90">{result.fallback_reason}</p>
              </div>
            </div>
          )}

          {/* Price Variation & Uncertainty Warnings */}
          {result.warnings?.length > 0 && (
            <div className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs space-y-1.5">
              <div className="flex items-center gap-2 font-bold text-amber-200">
                <AlertTriangle className="w-4 h-4" />
                <span>Heads Up: Limited Price History</span>
              </div>
              {result.warnings.map((w, idx) => (
                <p key={idx}>• {w}</p>
              ))}
            </div>
          )}

          {/* Top Summary Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4">
              <p className="text-[11px] text-slate-400">AI Method Used</p>
              <p className="text-base font-bold text-white mt-1">
                {MODEL_LABELS[result.selected_model] || result.selected_model}
              </p>
            </div>
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4">
              <p className="text-[11px] text-slate-400">Past Prices Tried</p>
              <div className="flex items-center gap-2 mt-1">
                <span className="text-lg font-bold text-white">{result.distinct_prices} prices</span>
                <StatusBadge status={result.sufficient_price_variation ? 'VALID' : 'WARNING'} />
              </div>
            </div>
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4">
              <p className="text-[11px] text-slate-400">Past Offer Days</p>
              <p className="text-lg font-bold text-purple-400 mt-1">{result.promo_observations} days</p>
            </div>
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4">
              <p className="text-[11px] text-slate-400">Safe Price Range Checked</p>
              <p className="text-lg font-bold text-emerald-400 mt-1">
                ₹{result.range_min_price.toFixed(2)} – ₹{result.range_max_price.toFixed(2)}
              </p>
            </div>
          </div>

          {/* Chart + Validation Metrics */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-[#121726] border border-slate-800 rounded-2xl p-6">
              <h3 className="text-sm font-bold text-white mb-1">Expected Daily Sales at Different Prices</h3>
              <p className="text-xs text-slate-400 mb-4">Comparing Regular Price (No Offer) vs Running a % Discount Offer</p>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <XAxis dataKey="price" stroke="#64748B" fontSize={11} tickLine={false} />
                    <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                    <Tooltip contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }} />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Line type="monotone" dataKey="no_promo" name="Regular Price (No Offer)" stroke="#8B5CF6" strokeWidth={2.5} connectNulls />
                    <Line type="monotone" dataKey="with_discount" name="With % Discount Offer" stroke="#10B981" strokeWidth={2.5} connectNulls />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 space-y-4">
              <h3 className="text-sm font-bold text-white">Accuracy Check on Past Sales</h3>
              <div className="space-y-3">
                {result.comparisons?.map((c) => (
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
                      <span>Peak Miss: <strong className="text-slate-200">{c.rmse}</strong></span>
                      <span>Error: <strong className="text-purple-300">{c.wape}%</strong></span>
                    </div>
                  </div>
                ))}
              </div>

              {result.promo_breakdown && (
                <div className="pt-3 border-t border-slate-800 text-xs space-y-1.5 text-slate-400">
                  <p className="font-semibold text-slate-300">Error Breakdown:</p>
                  {result.promo_breakdown.no_promotion && (
                    <p>• Regular Days Error: {result.promo_breakdown.no_promotion.wape}%</p>
                  )}
                  {result.promo_breakdown.with_promotion && (
                    <p>• Offer Days Error: {result.promo_breakdown.with_promotion.wape}%</p>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* What-If Price & Offer Scenario Table */}
          <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
            <div className="p-5 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-base font-bold text-white">Price & Offer Scenario Evaluation (7-Day Demand, Revenue & Profit)</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Evaluates candidate prices and offers with stock limits ({result.available_stock ?? 100} units in stock) and cost price (₹{result.cost_price?.toFixed(2)}), filtering out options that break your pricing rules.
                </p>
              </div>
              <div className="flex items-center gap-1.5 bg-[#181E30] p-1 rounded-xl border border-slate-800 text-xs">
                <button
                  onClick={() => setScenarioFilter('feasible')}
                  className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                    scenarioFilter === 'feasible' ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Safe & Valid ({result.filter_summary?.feasible_count ?? result.scenarios?.length ?? 0})
                </button>
                <button
                  onClick={() => setScenarioFilter('rejected')}
                  className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                    scenarioFilter === 'rejected' ? 'bg-rose-500/20 text-rose-300 border border-rose-500/30' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Blocked by Rules ({result.filter_summary?.rejected_count ?? result.rejected_scenarios?.length ?? 0})
                </button>
                <button
                  onClick={() => setScenarioFilter('all')}
                  className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                    scenarioFilter === 'all' ? 'bg-purple-500/20 text-purple-300 border border-purple-500/30' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  All ({result.filter_summary?.total_evaluated ?? ((result.scenarios?.length || 0) + (result.rejected_scenarios?.length || 0))})
                </button>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-slate-300">
                <thead className="bg-[#181E30] text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-4 py-3 whitespace-nowrap">Try Price</th>
                    <th className="px-4 py-3 whitespace-nowrap">Offer Type</th>
                    <th className="px-4 py-3 whitespace-nowrap">Discount</th>
                    <th className="px-4 py-3 whitespace-nowrap">Est. Daily Sales</th>
                    <th className="px-4 py-3 whitespace-nowrap">7-Day Units Sold</th>
                    <th className="px-4 py-3 whitespace-nowrap">7-Day Revenue</th>
                    <th className="px-4 py-3 whitespace-nowrap">7-Day Gross Profit</th>
                    <th className="px-4 py-3 text-right whitespace-nowrap">Rule Check</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {displayedScenarios.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                        {scenarioFilter === 'rejected'
                          ? 'No candidate scenarios were blocked by your pricing rules.'
                          : 'No feasible scenarios match your current pricing & inventory rules.'}
                      </td>
                    </tr>
                  ) : (
                    displayedScenarios.map((s, idx) => (
                      <tr key={idx} className={s.is_feasible === false ? 'bg-rose-950/10 hover:bg-rose-950/20 opacity-85' : 'hover:bg-slate-900/40'}>
                        <td className="px-4 py-3 font-bold text-white whitespace-nowrap">₹{s.candidate_price.toFixed(2)}</td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className={`inline-block whitespace-nowrap px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                            s.promotion_type === 'No Promotion'
                              ? 'bg-slate-800 text-slate-300'
                              : 'bg-purple-500/15 text-purple-300 border border-purple-500/30'
                          }`}>
                            {s.promotion_type === 'No Promotion' ? 'Regular Price' : '% Discount Offer'}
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
                              Stock Capped (Est. {s.estimated_7d_demand})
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
                                Blocked
                              </span>
                              {s.constraint_notes?.[0] && (
                                <span className="text-[10px] text-rose-300/90 max-w-[220px] truncate" title={s.constraint_notes.join(' ')}>
                                  {s.constraint_notes[0]}
                                </span>
                              )}
                            </div>
                          ) : (
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                              Valid
                            </span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
