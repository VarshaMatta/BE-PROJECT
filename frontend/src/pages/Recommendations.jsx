import React, { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Sparkles,
  Trophy,
  ShieldCheck,
  RefreshCw,
  Sliders,
  AlertTriangle,
  Info,
  ArrowRight,
  GitCompare,
  CheckCircle2,
  XCircle,
  Clock,
  CheckCheck,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from 'recharts';
import { useShop } from '../context/ShopContext';
import { StatusBadge } from '../components/common/Badge';
import API from '../services/api';

const formatDelta = (val, prefix = '₹', suffix = '') => {
  if (val === null || val === undefined || Number.isNaN(val)) return '—';
  const sign = val > 0 ? '+' : val < 0 ? '-' : '';
  return `${sign}${prefix}${Math.abs(val).toFixed(prefix ? 2 : 1)}${suffix}`;
};

const ApprovalBadge = ({ status }) => {
  const s = (status || 'PENDING').toUpperCase();
  if (s === 'APPLIED') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap px-2.5 py-1 rounded-full text-[11px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
        <CheckCheck className="w-3 h-3" />
        Applied
      </span>
    );
  }
  if (s === 'APPROVED') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap px-2.5 py-1 rounded-full text-[11px] font-semibold bg-sky-500/15 text-sky-300 border border-sky-500/30">
        <CheckCircle2 className="w-3 h-3" />
        Approved
      </span>
    );
  }
  if (s === 'REJECTED') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap px-2.5 py-1 rounded-full text-[11px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30">
        <XCircle className="w-3 h-3" />
        Rejected
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap px-2.5 py-1 rounded-full text-[11px] font-semibold bg-amber-500/10 text-amber-300 border border-amber-500/30">
      <Clock className="w-3 h-3" />
      Pending Review
    </span>
  );
};

export const Recommendations = () => {
  const { activeShop } = useShop();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const productIdParam = searchParams.get('product_id');
  const [products, setProducts] = useState([]);
  const [selectedProductId, setSelectedProductId] = useState(productIdParam || '');
  const [recommendations, setRecommendations] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [actionBusyId, setActionBusyId] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [modelType, setModelType] = useState('auto');
  const [showRejected, setShowRejected] = useState(false);
  const [chartMetric, setChartMetric] = useState('financials');
  const [selectedRank, setSelectedRank] = useState(1);
  const [confirmApplyScenario, setConfirmApplyScenario] = useState(null);

  useEffect(() => {
    if (activeShop) {
      loadProductsList();
    }
  }, [activeShop]);

  useEffect(() => {
    if (activeShop && selectedProductId) {
      generateRecommendations(selectedProductId, modelType);
      loadHistory(selectedProductId);
    }
  }, [activeShop, selectedProductId, modelType]);

  const loadProductsList = async () => {
    try {
      const res = await API.get(`/shops/${activeShop.shop_id}/products`);
      setProducts(res.data);
      if (!selectedProductId && res.data.length > 0) {
        const mlReady = res.data.find((p) => p.data_sufficiency_status === 'ML READY');
        setSelectedProductId(String((mlReady || res.data[0]).product_id));
      }
    } catch (err) {
      console.error('Failed to load products list:', err);
    }
  };

  const loadHistory = async (pid) => {
    try {
      const res = await API.get(`/shops/${activeShop.shop_id}/products/${pid}/recommendations/history`);
      setHistory(res.data || []);
    } catch (err) {
      console.error('Failed to load decision history:', err);
    }
  };

  const generateRecommendations = async (pid, mType) => {
    setError('');
    setNotice('');
    try {
      setLoading(true);
      const res = await API.post(
        `/shops/${activeShop.shop_id}/products/${pid}/recommendations/generate?model_type=${encodeURIComponent(mType)}`
      );
      setRecommendations(res.data);
      setSelectedRank(1);
      await loadHistory(pid);
    } catch (err) {
      setRecommendations(null);
      setError(err.response?.data?.detail || 'Could not evaluate pricing scenarios for this product.');
    } finally {
      setLoading(false);
    }
  };

  const handleDecision = async (scenario, decision) => {
    if (!activeShop || !selectedProductId || !scenario?.scenario_id) return;
    setError('');
    setNotice('');
    setActionBusyId(scenario.scenario_id);
    try {
      const res = await API.post(
        `/shops/${activeShop.shop_id}/products/${selectedProductId}/recommendations/${scenario.scenario_id}/decision`,
        { decision }
      );
      const updated = res.data;
      setRecommendations((prev) => {
        if (!prev) return prev;
        const updateItem = (item) => (item && item.scenario_id === updated.scenario_id ? { ...item, ...updated } : item);
        return {
          ...prev,
          recommended_scenario: updateItem(prev.recommended_scenario),
          baseline_scenario: updateItem(prev.baseline_scenario),
          scenarios: prev.scenarios.map(updateItem),
        };
      });
      setNotice(
        decision === 'APPROVED'
          ? `Rank #${scenario.rank} (₹${scenario.candidate_price.toFixed(2)}) marked as Approved. Current selling price remains ₹${recommendations.current_price.toFixed(2)} until you confirm apply.`
          : `Rank #${scenario.rank} (₹${scenario.candidate_price.toFixed(2)}) marked as Rejected.`
      );
      await loadHistory(selectedProductId);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save recommendation decision.');
    } finally {
      setActionBusyId(null);
    }
  };

  const handleConfirmApply = async () => {
    const scenario = confirmApplyScenario;
    if (!activeShop || !selectedProductId || !scenario?.scenario_id) return;
    setError('');
    setNotice('');
    setActionBusyId(scenario.scenario_id);
    try {
      const res = await API.post(
        `/shops/${activeShop.shop_id}/products/${selectedProductId}/recommendations/${scenario.scenario_id}/apply`,
        { confirm: true }
      );
      const updated = res.data.scenario;
      setRecommendations((prev) => {
        if (!prev) return prev;
        const updateItem = (item) => (item && item.scenario_id === updated.scenario_id ? { ...item, ...updated } : item);
        return {
          ...prev,
          current_price: res.data.new_current_price,
          recommended_scenario: updateItem(prev.recommended_scenario),
          baseline_scenario: updateItem(prev.baseline_scenario),
          scenarios: prev.scenarios.map(updateItem),
        };
      });
      setConfirmApplyScenario(null);
      setNotice(res.data.message);
      await Promise.all([loadProductsList(), loadHistory(selectedProductId)]);
    } catch (err) {
      setConfirmApplyScenario(null);
      setError(err.response?.data?.detail || 'Failed to apply approved price.');
    } finally {
      setActionBusyId(null);
    }
  };

  const recommended = recommendations?.recommended_scenario;
  const baseline = recommendations?.baseline_scenario;
  const focusedScenario =
    recommendations?.scenarios?.find((s) => s.rank === selectedRank) ||
    recommended ||
    null;

  const chartData = (recommendations?.scenarios || [])
    .slice()
    .sort((a, b) => a.rank - b.rank)
    .map((sc) => ({
      label: sc.promotion_type === 'No Promotion'
        ? `#${sc.rank} ₹${sc.candidate_price.toFixed(0)}`
        : `#${sc.rank} ₹${sc.candidate_price.toFixed(0)} (-${sc.discount_pct}%)`,
      profit: sc.estimated_profit,
      revenue: sc.estimated_revenue,
      units: sc.fulfilled_demand ?? sc.predicted_demand,
    }));

  const profitGainVsBaseline =
    recommended && baseline
      ? round2(recommended.estimated_profit - baseline.estimated_profit)
      : recommended?.profit_vs_current ?? null;

  const reviewedHistory = history.filter((h) => h.approval_status !== 'PENDING');

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
            <Sparkles className="w-6 h-6 text-purple-400" />
            <span>Price Recommendations & Comparison</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Top 5 feasible scenarios ranked by 7-day expected gross profit. Approve and explicitly confirm before changing any price.
          </p>
        </div>

        {/* Controls: Product, Method, Edit Rules */}
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={selectedProductId}
            onChange={(e) => setSelectedProductId(e.target.value)}
            className="bg-[#121726] border border-slate-700 text-xs font-semibold text-slate-200 rounded-xl px-4 py-2.5 focus:outline-none cursor-pointer"
          >
            {products.map((p) => (
              <option key={p.product_id} value={p.product_id} className="bg-slate-900 text-slate-200">
                {p.product_name} (₹{p.current_price.toFixed(2)})
              </option>
            ))}
          </select>

          <select
            value={modelType}
            onChange={(e) => setModelType(e.target.value)}
            className="bg-[#121726] border border-slate-700 text-xs font-semibold text-slate-200 rounded-xl px-4 py-2.5 focus:outline-none cursor-pointer"
          >
            <option value="auto">Auto-Pick Best Method</option>
            <option value="Random Forest">Smart Pattern AI (Random Forest)</option>
            <option value="XGBoost">Advanced Trend AI (XGBoost)</option>
            <option value="Statistical Fallback">Statistical Baseline (Fallback)</option>
          </select>

          {selectedProductId && (
            <button
              onClick={() => navigate(`/products/${selectedProductId}/constraints`)}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#121726] border border-slate-700 text-slate-200 hover:border-purple-500 hover:text-white text-xs font-semibold transition"
            >
              <Sliders className="w-4 h-4 text-purple-400" />
              <span>Edit Pricing Rules</span>
            </button>
          )}
        </div>
      </div>

      {notice && (
        <div className="p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-200 text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {error && (
        <div className="p-4 rounded-2xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="text-center py-20 text-slate-400">
          <RefreshCw className="w-8 h-8 text-purple-400 animate-spin mx-auto mb-3" />
          <p>Evaluating & ranking top 5 feasible scenarios...</p>
        </div>
      ) : recommendations ? (
        <div className="space-y-6">
          {/* Status Strip + Fallback Notice */}
          <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-sm font-bold text-white">{recommendations.product_name}</span>
              {recommendations.data_sufficiency_status && (
                <StatusBadge status={recommendations.data_sufficiency_status} />
              )}
              <span className="text-xs text-slate-400">
                Current Price: <strong className="text-white">₹{recommendations.current_price.toFixed(2)}</strong> • Cost: ₹{recommendations.cost_price.toFixed(2)} • MRP: ₹{recommendations.mrp.toFixed(2)} • Stock: {recommendations.available_stock ?? '-'} units
              </span>
            </div>
            <span className="text-xs text-purple-300 font-semibold">
              Method: {recommendations.model_used}{recommendations.is_fallback ? ' (Fallback)' : ''}
            </span>
          </div>

          {recommendations.is_fallback && (
            <div className="p-4 rounded-2xl bg-sky-500/10 border border-sky-500/30 text-sky-200 text-xs flex items-start gap-3">
              <Info className="w-4 h-4 text-sky-400 flex-shrink-0 mt-0.5" />
              <div>
                <p className="font-bold text-sky-300">Using Statistical Baseline Fallback</p>
                <p className="mt-0.5 text-sky-200/90">
                  {recommendations.warnings?.[0] || 'Limited price/sales history detected; scenarios use a conservative elasticity approximation.'}
                </p>
              </div>
            </div>
          )}

          {/* Top Comparison Cards: Current Strategy vs #1 Highest-Profit Recommendation */}
          {recommended ? (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Current Baseline Card */}
              <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
                      Current Selling Price
                    </span>
                    {baseline && (
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        baseline.is_feasible
                          ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30'
                          : 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                      }`}>
                        {baseline.is_feasible ? 'Feasible' : 'Outside Rules'}
                      </span>
                    )}
                  </div>
                  <h2 className="text-3xl font-extrabold text-white">
                    ₹{(baseline?.candidate_price ?? recommendations.current_price).toFixed(2)}
                  </h2>
                  <p className="text-xs text-slate-400 mt-1">Active Product Price</p>
                </div>

                {baseline ? (
                  <div className="mt-5 pt-4 border-t border-slate-800 grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <p className="text-slate-400">Fulfilled / Pred. Demand</p>
                      <p className="font-bold text-white mt-0.5">
                        {baseline.fulfilled_demand ?? baseline.predicted_demand} / {baseline.raw_predicted_demand ?? baseline.predicted_demand} units
                      </p>
                    </div>
                    <div>
                      <p className="text-slate-400">Profit Margin</p>
                      <p className="font-bold text-purple-300 mt-0.5">{baseline.profit_margin_pct}%</p>
                    </div>
                    <div>
                      <p className="text-slate-400">Expected Revenue</p>
                      <p className="font-bold text-slate-200 mt-0.5">₹{baseline.estimated_revenue.toFixed(2)}</p>
                    </div>
                    <div>
                      <p className="text-slate-400">Expected Profit</p>
                      <p className="font-bold text-emerald-400 mt-0.5">₹{baseline.estimated_profit.toFixed(2)}</p>
                    </div>
                  </div>
                ) : (
                  <p className="mt-5 text-xs text-slate-500">Current price baseline outside evaluated range.</p>
                )}
              </div>

              {/* #1 Ranked Highest-Profit Recommendation */}
              <div className="lg:col-span-2 bg-gradient-to-r from-purple-950/60 via-[#121726] to-indigo-950/60 border border-purple-500/40 rounded-2xl p-6 shadow-2xl flex flex-col justify-between">
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                    <div className="flex items-center gap-2.5">
                      <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-bold bg-purple-500/20 text-purple-300 border border-purple-500/40">
                        <Trophy className="w-3.5 h-3.5 text-amber-400" />
                        <span>RANK #1 — HIGHEST EXPECTED PROFIT</span>
                      </div>
                      <ApprovalBadge status={recommended.approval_status} />
                    </div>
                    {profitGainVsBaseline !== null && (
                      <span className={`px-3 py-1 rounded-full text-xs font-bold border ${
                        profitGainVsBaseline >= 0
                          ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                          : 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                      }`}>
                        {formatDelta(profitGainVsBaseline)} vs Current Price
                      </span>
                    )}
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 items-center">
                    <div>
                      <p className="text-xs font-semibold text-slate-400">Recommended Price</p>
                      <h2 className="text-3xl font-extrabold text-white mt-1">₹{recommended.candidate_price.toFixed(2)}</h2>
                      <p className="text-xs text-purple-300 font-semibold mt-1">
                        {recommended.promotion_type === 'No Promotion'
                          ? 'Regular Price'
                          : `${recommended.discount_pct}% Discount Offer`}
                      </p>
                    </div>

                    <div className="bg-[#181E30]/80 rounded-xl p-3.5 border border-slate-800 text-center">
                      <p className="text-[11px] text-slate-400">Fulfilled / Pred. Demand</p>
                      <p className="text-lg font-bold text-white mt-1">
                        {recommended.fulfilled_demand ?? recommended.predicted_demand} units
                      </p>
                      <p className="text-[10px] text-slate-400">
                        Pred: {recommended.raw_predicted_demand ?? recommended.predicted_demand}
                        {recommended.inventory_capped ? ' (Stock capped)' : ''}
                      </p>
                    </div>

                    <div className="bg-[#181E30]/80 rounded-xl p-3.5 border border-slate-800 text-center">
                      <p className="text-[11px] text-slate-400">Expected Revenue</p>
                      <p className="text-lg font-bold text-slate-100 mt-1">₹{recommended.estimated_revenue.toFixed(2)}</p>
                    </div>

                    <div className="bg-[#181E30]/80 rounded-xl p-3.5 border border-slate-800 text-center">
                      <p className="text-[11px] text-slate-400">Expected Profit</p>
                      <p className="text-xl font-bold text-emerald-400 mt-1">₹{recommended.estimated_profit.toFixed(2)}</p>
                      <p className="text-[10px] text-purple-300 mt-0.5">{recommended.profit_margin_pct}% margin</p>
                    </div>
                  </div>
                </div>

                <div className="mt-5 pt-4 border-t border-purple-900/30 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
                  <span className="flex items-center gap-1.5 text-emerald-400">
                    <ShieldCheck className="w-4 h-4" />
                    Safe Price Band: ₹{recommendations.min_allowed_price.toFixed(2)} – ₹{recommendations.max_allowed_price.toFixed(2)}
                  </span>
                  <div className="flex flex-wrap items-center gap-2">
                    {recommended.approval_status !== 'APPLIED' && (
                      <>
                        <button
                          onClick={() => handleDecision(recommended, 'APPROVED')}
                          disabled={actionBusyId === recommended.scenario_id || recommended.approval_status === 'APPROVED'}
                          className="px-3 py-1.5 rounded-lg font-semibold bg-sky-500/20 text-sky-300 border border-sky-500/30 hover:bg-sky-500/30 disabled:opacity-50 transition"
                        >
                          {recommended.approval_status === 'APPROVED' ? 'Approved' : 'Approve #1'}
                        </button>
                        <button
                          onClick={() => handleDecision(recommended, 'REJECTED')}
                          disabled={actionBusyId === recommended.scenario_id || recommended.approval_status === 'REJECTED'}
                          className="px-3 py-1.5 rounded-lg font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30 hover:bg-rose-500/25 disabled:opacity-50 transition"
                        >
                          Reject
                        </button>
                      </>
                    )}
                    {recommended.approval_status === 'APPROVED' && (
                      <button
                        onClick={() => setConfirmApplyScenario(recommended)}
                        disabled={actionBusyId === recommended.scenario_id}
                        className="px-3.5 py-1.5 rounded-lg font-semibold bg-gradient-to-r from-emerald-600 to-teal-600 text-white shadow-lg shadow-emerald-600/20 hover:from-emerald-500 hover:to-teal-500 transition"
                      >
                        Confirm & Apply Price
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="p-8 text-center bg-[#121726] rounded-2xl border border-rose-500/30 text-rose-400 space-y-2">
              <p className="font-semibold">No feasible scenario found for your current pricing rules.</p>
              {recommendations.conflict_reasons?.map((r, i) => (
                <p key={i} className="text-xs text-rose-300">• {r}</p>
              ))}
            </div>
          )}

          {/* Visual Comparison Chart + Selected Scenario Review Panel */}
          {chartData.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 bg-[#121726] border border-slate-800 rounded-2xl p-6">
                <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                  <div>
                    <h3 className="text-sm font-bold text-white">Top {recommendations.scenarios.length} Scenarios Comparison</h3>
                    <p className="text-xs text-slate-400">Ordered by maximum expected 7-day gross profit</p>
                  </div>
                  <div className="flex items-center gap-1.5 bg-[#181E30] p-1 rounded-xl border border-slate-800 text-xs">
                    <button
                      onClick={() => setChartMetric('financials')}
                      className={`px-3 py-1 rounded-lg font-semibold transition ${
                        chartMetric === 'financials' ? 'bg-purple-600 text-white' : 'text-slate-400 hover:text-white'
                      }`}
                    >
                      Profit & Revenue
                    </button>
                    <button
                      onClick={() => setChartMetric('units')}
                      className={`px-3 py-1 rounded-lg font-semibold transition ${
                        chartMetric === 'units' ? 'bg-purple-600 text-white' : 'text-slate-400 hover:text-white'
                      }`}
                    >
                      Fulfilled Units
                    </button>
                  </div>
                </div>

                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    {chartMetric === 'financials' ? (
                      <BarChart data={chartData}>
                        <XAxis dataKey="label" stroke="#64748B" fontSize={10} tickLine={false} />
                        <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                        <Tooltip contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }} />
                        <Legend wrapperStyle={{ fontSize: '11px' }} />
                        <Bar dataKey="profit" name="Expected Profit (₹)" fill="#10B981" radius={[5, 5, 0, 0]} />
                        <Bar dataKey="revenue" name="Expected Revenue (₹)" fill="#8B5CF6" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    ) : (
                      <BarChart data={chartData}>
                        <XAxis dataKey="label" stroke="#64748B" fontSize={10} tickLine={false} />
                        <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                        <Tooltip contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }} />
                        <Legend wrapperStyle={{ fontSize: '11px' }} />
                        <Bar dataKey="units" name="Fulfilled Demand (Units)" fill="#6366F1" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    )}
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Selected Scenario Review & Decision Panel */}
              <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      <GitCompare className="w-4 h-4 text-purple-400" />
                      <span>Review Selected Scenario</span>
                    </h3>
                    {focusedScenario && <ApprovalBadge status={focusedScenario.approval_status} />}
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Select any row in the Top 5 table to review, approve, reject, or confirm applying its price.
                  </p>

                  {focusedScenario ? (
                    <div className="mt-4 space-y-2.5 text-xs">
                      <div className="p-3 rounded-xl bg-[#181E30] border border-slate-800 flex items-center justify-between">
                        <div>
                          <p className="text-[10px] text-slate-400 font-bold">CURRENT PRICE</p>
                          <p className="font-bold text-white text-sm">₹{recommendations.current_price.toFixed(2)}</p>
                        </div>
                        <ArrowRight className="w-4 h-4 text-slate-500" />
                        <div className="text-right">
                          <p className="text-[10px] text-purple-300 font-bold">RANK #{focusedScenario.rank} PRICE</p>
                          <p className="font-bold text-white text-sm">₹{focusedScenario.candidate_price.toFixed(2)}</p>
                          <p className="text-[10px] text-slate-400">
                            {focusedScenario.promotion_type === 'No Promotion' ? 'Regular Price' : `${focusedScenario.discount_pct}% Off`}
                          </p>
                        </div>
                      </div>

                      <div className="flex justify-between py-1.5 border-b border-slate-800/70">
                        <span className="text-slate-400">Predicted / Fulfilled Demand</span>
                        <span className="font-semibold text-white">
                          {focusedScenario.raw_predicted_demand ?? focusedScenario.predicted_demand} / {focusedScenario.fulfilled_demand ?? focusedScenario.predicted_demand} units
                        </span>
                      </div>
                      <div className="flex justify-between py-1.5 border-b border-slate-800/70">
                        <span className="text-slate-400">Expected Revenue</span>
                        <span className="font-semibold text-slate-200">₹{focusedScenario.estimated_revenue.toFixed(2)}</span>
                      </div>
                      <div className="flex justify-between py-1.5 border-b border-slate-800/70">
                        <span className="text-slate-400">Expected Profit</span>
                        <span className="font-bold text-emerald-400">₹{focusedScenario.estimated_profit.toFixed(2)}</span>
                      </div>
                      <div className="flex justify-between py-1.5">
                        <span className="text-slate-400">Profit Margin</span>
                        <span className="font-semibold text-purple-300">{focusedScenario.profit_margin_pct}%</span>
                      </div>
                    </div>
                  ) : null}
                </div>

                {focusedScenario && focusedScenario.approval_status !== 'APPLIED' && (
                  <div className="mt-4 pt-3 border-t border-slate-800 flex flex-wrap gap-2">
                    <button
                      onClick={() => handleDecision(focusedScenario, 'APPROVED')}
                      disabled={actionBusyId === focusedScenario.scenario_id || focusedScenario.approval_status === 'APPROVED'}
                      className="flex-1 py-2 px-3 rounded-xl text-xs font-semibold bg-sky-500/20 text-sky-300 border border-sky-500/30 hover:bg-sky-500/30 disabled:opacity-50 transition"
                    >
                      Approve
                    </button>
                    <button
                      onClick={() => handleDecision(focusedScenario, 'REJECTED')}
                      disabled={actionBusyId === focusedScenario.scenario_id || focusedScenario.approval_status === 'REJECTED'}
                      className="flex-1 py-2 px-3 rounded-xl text-xs font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30 hover:bg-rose-500/25 disabled:opacity-50 transition"
                    >
                      Reject
                    </button>
                    {focusedScenario.approval_status === 'APPROVED' && (
                      <button
                        onClick={() => setConfirmApplyScenario(focusedScenario)}
                        disabled={actionBusyId === focusedScenario.scenario_id}
                        className="w-full py-2 px-3 rounded-xl text-xs font-semibold bg-gradient-to-r from-emerald-600 to-teal-600 text-white hover:from-emerald-500 hover:to-teal-500 transition"
                      >
                        Confirm & Apply ₹{focusedScenario.candidate_price.toFixed(2)}
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Top 5 Ranked Scenarios Table */}
          <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-2xl">
            <div className="p-6 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-base font-bold text-white">
                  Top {recommendations.scenarios.length} Ranked Feasible Scenarios
                </h3>
                <span className="text-xs text-slate-400">
                  Max 5 recommendations • {recommendations.filter_summary?.feasible_count ?? recommendations.scenarios.length} feasible evaluated • {recommendations.filter_summary?.rejected_count ?? recommendations.infeasible_scenarios_count ?? 0} filtered out by rules
                </span>
              </div>
              {recommendations.rejected_scenarios?.length > 0 && (
                <button
                  onClick={() => setShowRejected((v) => !v)}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-[#181E30] border border-slate-700 text-slate-300 hover:text-white transition"
                >
                  {showRejected ? 'Hide Filtered-Out Scenarios' : `Show Filtered-Out (${recommendations.rejected_scenarios.length})`}
                </button>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-slate-300">
                <thead className="bg-[#181E30] text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-4 py-3.5">Rank</th>
                    <th className="px-4 py-3.5">Current Price</th>
                    <th className="px-4 py-3.5">Recommended Price</th>
                    <th className="px-4 py-3.5">Offer Type</th>
                    <th className="px-4 py-3.5">Pred. Demand</th>
                    <th className="px-4 py-3.5">Fulfilled Demand</th>
                    <th className="px-4 py-3.5">Expected Revenue</th>
                    <th className="px-4 py-3.5">Expected Profit</th>
                    <th className="px-4 py-3.5">Approval Status</th>
                    <th className="px-4 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {recommendations.scenarios.map((sc) => (
                    <tr
                      key={sc.scenario_id || sc.rank}
                      onClick={() => setSelectedRank(sc.rank)}
                      className={`cursor-pointer transition ${
                        sc.rank === 1
                          ? 'bg-purple-950/25 hover:bg-purple-950/35 text-white font-semibold'
                          : sc.rank === selectedRank
                            ? 'bg-indigo-950/20 hover:bg-indigo-950/30'
                            : 'hover:bg-slate-900/40'
                      }`}
                    >
                      <td className="px-4 py-4">
                        {sc.rank === 1 ? (
                          <span className="w-6 h-6 rounded-full bg-amber-400 text-slate-950 font-bold flex items-center justify-center text-xs">
                            1
                          </span>
                        ) : (
                          <span className="text-slate-400 font-semibold">#{sc.rank}</span>
                        )}
                      </td>
                      <td className="px-4 py-4 text-slate-400 whitespace-nowrap">
                        ₹{(sc.current_price ?? recommendations.current_price).toFixed(2)}
                      </td>
                      <td className="px-4 py-4 font-bold text-white whitespace-nowrap">
                        ₹{sc.candidate_price.toFixed(2)}
                      </td>
                      <td className="px-4 py-4 whitespace-nowrap">
                        {sc.promotion_type === 'No Promotion' ? 'Regular Price' : `${sc.discount_pct}% Discount`}
                      </td>
                      <td className="px-4 py-4 text-slate-300 whitespace-nowrap">
                        {sc.raw_predicted_demand ?? sc.predicted_demand} units
                      </td>
                      <td className="px-4 py-4 text-white whitespace-nowrap">
                        {sc.fulfilled_demand ?? sc.predicted_demand} units
                        {sc.inventory_capped && (
                          <span className="ml-1.5 text-[10px] text-amber-300">(capped)</span>
                        )}
                      </td>
                      <td className="px-4 py-4 text-slate-200 whitespace-nowrap">₹{sc.estimated_revenue.toFixed(2)}</td>
                      <td className="px-4 py-4 whitespace-nowrap">
                        <span className="text-emerald-400 font-bold">₹{sc.estimated_profit.toFixed(2)}</span>
                        <span className="text-slate-400 ml-1">({sc.profit_margin_pct}%)</span>
                      </td>
                      <td className="px-4 py-4 whitespace-nowrap">
                        <ApprovalBadge status={sc.approval_status} />
                      </td>
                      <td className="px-4 py-4 text-right whitespace-nowrap" onClick={(e) => e.stopPropagation()}>
                        <div className="inline-flex items-center gap-1.5">
                          {sc.approval_status !== 'APPLIED' && (
                            <>
                              <button
                                onClick={() => handleDecision(sc, 'APPROVED')}
                                disabled={actionBusyId === sc.scenario_id || sc.approval_status === 'APPROVED'}
                                className="px-2.5 py-1 rounded-lg font-semibold bg-sky-500/15 text-sky-300 border border-sky-500/30 hover:bg-sky-500/25 disabled:opacity-40 transition"
                              >
                                Approve
                              </button>
                              <button
                                onClick={() => handleDecision(sc, 'REJECTED')}
                                disabled={actionBusyId === sc.scenario_id || sc.approval_status === 'REJECTED'}
                                className="px-2.5 py-1 rounded-lg font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30 hover:bg-rose-500/25 disabled:opacity-40 transition"
                              >
                                Reject
                              </button>
                            </>
                          )}
                          {sc.approval_status === 'APPROVED' && (
                            <button
                              onClick={() => setConfirmApplyScenario(sc)}
                              disabled={actionBusyId === sc.scenario_id}
                              className="px-2.5 py-1 rounded-lg font-semibold bg-emerald-600 text-white hover:bg-emerald-500 disabled:opacity-40 transition"
                            >
                              Apply
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {showRejected && recommendations.rejected_scenarios?.length > 0 && (
              <div className="border-t border-slate-800 bg-rose-950/10 p-5 space-y-3">
                <h4 className="text-xs font-bold text-rose-300 uppercase tracking-wider">
                  Filtered-Out Scenarios (Blocked by Business Rules)
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs">
                  {recommendations.rejected_scenarios.map((rj, idx) => (
                    <div key={idx} className="p-3 rounded-xl bg-[#121726] border border-rose-500/20 flex items-center justify-between gap-3">
                      <div>
                        <span className="font-bold text-white">₹{rj.candidate_price.toFixed(2)}</span>
                        <span className="text-slate-400 ml-2">
                          ({rj.promotion_type === 'No Promotion' ? 'Regular Price' : `${rj.discount_pct}% Discount`})
                        </span>
                        <p className="text-[11px] text-rose-300 mt-0.5">{rj.constraint_notes?.join(' ') || 'Constraint violation'}</p>
                      </div>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30 flex-shrink-0">
                        Rejected
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Persisted Approval & Price Decision History */}
          {reviewedHistory.length > 0 && (
            <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
              <div className="p-5 border-b border-slate-800 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-white">Retailer Decision & Price History</h3>
                  <p className="text-xs text-slate-400">Saved approved, rejected, and confirmed price applications for this product</p>
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs text-slate-300">
                  <thead className="bg-[#181E30] text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="px-4 py-3">Rank</th>
                      <th className="px-4 py-3">Price Change</th>
                      <th className="px-4 py-3">Offer</th>
                      <th className="px-4 py-3">Fulfilled Demand</th>
                      <th className="px-4 py-3">Expected Profit</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Updated At</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {reviewedHistory.map((h) => (
                      <tr key={h.scenario_id} className="hover:bg-slate-900/40">
                        <td className="px-4 py-3 font-semibold text-slate-300">#{h.rank}</td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className="text-slate-400">₹{(h.current_price ?? recommendations.current_price).toFixed(2)}</span>
                          <span className="mx-1.5 text-slate-500">→</span>
                          <span className="font-bold text-white">₹{h.candidate_price.toFixed(2)}</span>
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          {h.promotion_type === 'No Promotion' ? 'Regular Price' : `${h.discount_pct}% Off`}
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">{h.fulfilled_demand ?? h.predicted_demand} units</td>
                        <td className="px-4 py-3 font-semibold text-emerald-400 whitespace-nowrap">₹{h.estimated_profit.toFixed(2)}</td>
                        <td className="px-4 py-3 whitespace-nowrap"><ApprovalBadge status={h.approval_status} /></td>
                        <td className="px-4 py-3 text-right text-slate-400 whitespace-nowrap">
                          {new Date(h.applied_at || h.decided_at || h.generated_at).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      ) : null}

      {/* Explicit Confirmation Modal before Applying Price */}
      {confirmApplyScenario && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
          <div className="bg-[#121726] border border-purple-500/40 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <h3 className="text-lg font-bold text-white">Confirm Price Application</h3>
            <p className="text-xs text-slate-300 leading-relaxed">
              You are about to update the selling price of{' '}
              <strong className="text-white">{recommendations?.product_name}</strong>{' '}
              from{' '}
              <strong className="text-slate-200">₹{recommendations?.current_price.toFixed(2)}</strong>{' '}
              to{' '}
              <strong className="text-emerald-400">₹{confirmApplyScenario.candidate_price.toFixed(2)}</strong>{' '}
              (Expected 7-day gross profit: <strong className="text-emerald-400">₹{confirmApplyScenario.estimated_profit.toFixed(2)}</strong>).
            </p>
            <div className="p-3 rounded-xl bg-[#181E30] border border-slate-800 text-[11px] text-slate-400">
              PriceWise never changes prices automatically. Confirming records this change and updates the active product price.
            </div>
            <div className="flex items-center justify-end gap-2.5 pt-2">
              <button
                onClick={() => setConfirmApplyScenario(null)}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#181E30] border border-slate-700 text-slate-300 hover:text-white transition"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmApply}
                disabled={actionBusyId === confirmApplyScenario.scenario_id}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-gradient-to-r from-emerald-600 to-teal-600 text-white hover:from-emerald-500 hover:to-teal-500 disabled:opacity-50 transition"
              >
                {actionBusyId === confirmApplyScenario.scenario_id ? 'Applying...' : 'Confirm & Apply Price'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

const round2 = (n) => Math.round(n * 100) / 100;
