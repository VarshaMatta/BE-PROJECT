import React, { useState, useEffect, useMemo, useCallback } from 'react';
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
import { ProductSearchSelect, clearProductSearchCache } from '../components/common/ProductSearchSelect';
import { Pagination, SortableHeader } from '../components/common/Pagination';
import API from '../services/api';

const formatDelta = (val, prefix = '₹', suffix = '') => {
  if (val === null || val === undefined || Number.isNaN(val)) return '—';
  const sign = val > 0 ? '+' : val < 0 ? '-' : '';
  return `${sign}${prefix}${Math.abs(val).toFixed(prefix ? 2 : 1)}${suffix}`;
};

const MODEL_LABELS = {
  'Random Forest': 'Smart Sales Pattern',
  'XGBoost': 'Detailed Trend Pattern',
  'Statistical Fallback': 'Simple Average Backup',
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
      Waiting Review
    </span>
  );
};

export const Recommendations = () => {
  const { activeShop } = useShop();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const productIdParam = searchParams.get('product_id');
  const [selectedProductId, setSelectedProductId] = useState(productIdParam || '');
  const [recommendations, setRecommendations] = useState(null);
  const [loading, setLoading] = useState(false);
  const [actionBusyId, setActionBusyId] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [modelType, setModelType] = useState('auto');
  const [chartMetric, setChartMetric] = useState('financials');
  const [selectedRank, setSelectedRank] = useState(1);
  const [confirmApplyScenario, setConfirmApplyScenario] = useState(null);

  // Blocked scenarios pagination state
  const [showRejected, setShowRejected] = useState(false);
  const [rejectedPage, setRejectedPage] = useState(1);
  const [rejectedPageSize, setRejectedPageSize] = useState(10);

  // Server-side paginated retailer decision history state
  const [historyItems, setHistoryItems] = useState([]);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyPage, setHistoryPage] = useState(1);
  const [historyPageSize, setHistoryPageSize] = useState(10);
  const [historyTotalPages, setHistoryTotalPages] = useState(1);
  const [historyStatusFilter, setHistoryStatusFilter] = useState('REVIEWED');
  const [historySortBy, setHistorySortBy] = useState('updated_at');
  const [historySortDir, setHistorySortDir] = useState('desc');

  const handleProductChange = useCallback((pid) => {
    setSelectedProductId(pid);
    setHistoryPage(1);
    setRejectedPage(1);
  }, []);

  useEffect(() => {
    if (activeShop && selectedProductId) {
      generateRecommendations(selectedProductId, modelType);
    }
  }, [activeShop, selectedProductId, modelType]);

  useEffect(() => {
    if (activeShop && selectedProductId) {
      loadPaginatedHistory(selectedProductId, historyPage, historyPageSize, historyStatusFilter, historySortBy, historySortDir);
    }
  }, [activeShop, selectedProductId, historyPage, historyPageSize, historyStatusFilter, historySortBy, historySortDir]);

  const loadPaginatedHistory = async (pid, p, pSize, sf, sb, sd) => {
    if (!activeShop || !pid) return;
    try {
      const res = await API.get(
        `/shops/${activeShop.shop_id}/products/${pid}/recommendations/history/paginated`,
        {
          params: {
            page: p,
            page_size: pSize,
            status_filter: sf,
            sort_by: sb,
            sort_dir: sd,
          },
        }
      );
      setHistoryItems(res.data.items || []);
      setHistoryTotal(res.data.total || 0);
      setHistoryTotalPages(res.data.total_pages || 1);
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
      setRejectedPage(1);
      await loadPaginatedHistory(pid, historyPage, historyPageSize, historyStatusFilter, historySortBy, historySortDir);
    } catch (err) {
      setRecommendations(null);
      setError(err.response?.data?.detail || 'Could not calculate suggested prices for this product.');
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
          ? `Option #${scenario.rank} (₹${scenario.candidate_price.toFixed(2)}) is marked Approved. Your current selling price stays ₹${recommendations.current_price.toFixed(2)} until you confirm applying it.`
          : `Option #${scenario.rank} (₹${scenario.candidate_price.toFixed(2)}) was marked Rejected.`
      );
      setHistoryPage(1);
      await loadPaginatedHistory(selectedProductId, 1, historyPageSize, historyStatusFilter, historySortBy, historySortDir);
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not save your choice.');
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
      clearProductSearchCache();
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
      setNotice(`Selling price updated to ₹${res.data.new_current_price.toFixed(2)}.`);
      setHistoryPage(1);
      await loadPaginatedHistory(selectedProductId, 1, historyPageSize, historyStatusFilter, historySortBy, historySortDir);
    } catch (err) {
      setConfirmApplyScenario(null);
      setError(err.response?.data?.detail || 'Could not apply the approved price.');
    } finally {
      setActionBusyId(null);
    }
  };

  const handleHistorySort = useCallback(
    (colKey) => {
      const nextDir = historySortBy === colKey && historySortDir === 'asc' ? 'desc' : 'asc';
      setHistorySortBy(colKey);
      setHistorySortDir(nextDir);
      setHistoryPage(1);
    },
    [historySortBy, historySortDir]
  );

  const recommended = recommendations?.recommended_scenario;
  const baseline = recommendations?.baseline_scenario;
  const focusedScenario =
    recommendations?.scenarios?.find((s) => s.rank === selectedRank) ||
    recommended ||
    null;

  const chartData = useMemo(
    () =>
      (recommendations?.scenarios || [])
        .slice()
        .sort((a, b) => a.rank - b.rank)
        .map((sc) => ({
          label: sc.promotion_type === 'No Promotion'
            ? `#${sc.rank} ₹${sc.candidate_price.toFixed(0)}`
            : `#${sc.rank} ₹${sc.candidate_price.toFixed(0)} (-${sc.discount_pct}%)`,
          profit: sc.estimated_profit,
          revenue: sc.estimated_revenue,
          units: sc.fulfilled_demand ?? sc.predicted_demand,
        })),
    [recommendations]
  );

  const rejectedList = recommendations?.rejected_scenarios || [];
  const rejectedTotalPages = Math.max(1, Math.ceil(rejectedList.length / rejectedPageSize));
  const paginatedRejected = useMemo(() => {
    const safeP = Math.min(rejectedPage, rejectedTotalPages);
    const start = (safeP - 1) * rejectedPageSize;
    return rejectedList.slice(start, start + rejectedPageSize);
  }, [rejectedList, rejectedPage, rejectedPageSize, rejectedTotalPages]);

  const profitGainVsBaseline =
    recommended && baseline
      ? round2(recommended.estimated_profit - baseline.estimated_profit)
      : recommended?.profit_vs_current ?? null;

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
            <Sparkles className="w-6 h-6 text-purple-400" />
            <span>Suggested Prices & Best Offers</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Find the best price and best offer for the highest profit earned while following your shop's price rules. We never change a price without your approval.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <ProductSearchSelect
            shopId={activeShop?.shop_id}
            value={selectedProductId}
            onChange={handleProductChange}
            preferMlReady
            placeholder="Search or select product..."
          />

          <select
            value={modelType}
            onChange={(e) => setModelType(e.target.value)}
            aria-label="Prediction method"
            className="bg-[#121726] border border-slate-700 text-xs font-semibold text-slate-200 rounded-xl px-4 py-2.5 focus:outline-none cursor-pointer"
          >
            <option value="auto">Auto-Pick Best Method</option>
            <option value="Random Forest">Smart Sales Pattern</option>
            <option value="XGBoost">Detailed Trend Pattern</option>
            <option value="Statistical Fallback">Simple Average Backup</option>
          </select>

          {selectedProductId && (
            <button
              onClick={() => navigate(`/products/${selectedProductId}/constraints`)}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#121726] border border-slate-700 text-slate-200 hover:border-purple-500 hover:text-white text-xs font-semibold transition"
            >
              <Sliders className="w-4 h-4 text-purple-400" />
              <span>Check Price Rules</span>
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
          <p>Comparing prices and finding the top 5 most profitable options...</p>
        </div>
      ) : recommendations ? (
        <div className="space-y-6">
          {/* Status Strip */}
          <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-sm font-bold text-white">{recommendations.product_name}</span>
              {recommendations.data_sufficiency_status && (
                <StatusBadge status={recommendations.data_sufficiency_status} />
              )}
              <span className="text-xs text-slate-400">
                Current Price: <strong className="text-white">₹{recommendations.current_price.toFixed(2)}</strong> • Purchase Cost: ₹{recommendations.cost_price.toFixed(2)} • MRP: ₹{recommendations.mrp.toFixed(2)} • Available Stock: {recommendations.available_stock ?? '-'} units
              </span>
            </div>
            <span className="text-xs text-purple-300 font-semibold">
              Method: {MODEL_LABELS[recommendations.model_used] || recommendations.model_used}
            </span>
          </div>

          {recommendations.is_fallback && (
            <div className="p-4 rounded-2xl bg-sky-500/10 border border-sky-500/30 text-sky-200 text-xs flex items-start gap-3">
              <Info className="w-4 h-4 text-sky-400 flex-shrink-0 mt-0.5" />
              <div>
                <p className="font-bold text-sky-300">Using Simple Average Backup</p>
                <p className="mt-0.5 text-sky-200/90">
                  This item has limited past sales or only one past price, so profit estimates use standard sales averages.
                </p>
              </div>
            </div>
          )}

          {/* Top Cards: Current Selling Price vs #1 Best Price */}
          {recommended ? (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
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
                        {baseline.is_feasible ? 'Follows Rules' : 'Outside Rules'}
                      </span>
                    )}
                  </div>
                  <h2 className="text-3xl font-extrabold text-white">
                    ₹{(baseline?.candidate_price ?? recommendations.current_price).toFixed(2)}
                  </h2>
                  <p className="text-xs text-slate-400 mt-1">Active Shop Price</p>
                </div>

                {baseline ? (
                  <div className="mt-5 pt-4 border-t border-slate-800 grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <p className="text-slate-400">Expected / Stock-Capped Sales</p>
                      <p className="font-bold text-white mt-0.5">
                        {baseline.fulfilled_demand ?? baseline.predicted_demand} / {baseline.raw_predicted_demand ?? baseline.predicted_demand} units
                      </p>
                    </div>
                    <div>
                      <p className="text-slate-400">Profit %</p>
                      <p className="font-bold text-purple-300 mt-0.5">{baseline.profit_margin_pct}%</p>
                    </div>
                    <div>
                      <p className="text-slate-400">Total Sales Amount</p>
                      <p className="font-bold text-slate-200 mt-0.5">₹{baseline.estimated_revenue.toFixed(2)}</p>
                    </div>
                    <div>
                      <p className="text-slate-400">Profit Earned</p>
                      <p className="font-bold text-emerald-400 mt-0.5">₹{baseline.estimated_profit.toFixed(2)}</p>
                    </div>
                  </div>
                ) : (
                  <p className="mt-5 text-xs text-slate-500">Current price is outside the checked range.</p>
                )}
              </div>

              <div className="lg:col-span-2 bg-gradient-to-r from-purple-950/60 via-[#121726] to-indigo-950/60 border border-purple-500/40 rounded-2xl p-6 shadow-2xl flex flex-col justify-between">
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <div className="flex items-center gap-2.5">
                      <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-bold bg-purple-500/20 text-purple-300 border border-purple-500/40">
                        <Trophy className="w-3.5 h-3.5 text-amber-400" />
                        <span>#1 BEST SUGGESTED PRICE</span>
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

                  <p className="text-xs text-slate-300 mb-4">
                    This price is expected to give you the best profit while following your shop's price rules.
                  </p>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 items-center">
                    <div>
                      <p className="text-xs font-semibold text-slate-400">Suggested Selling Price</p>
                      <h2 className="text-3xl font-extrabold text-white mt-1">₹{recommended.candidate_price.toFixed(2)}</h2>
                      <p className="text-xs text-purple-300 font-semibold mt-1">
                        {recommended.promotion_type === 'No Promotion'
                          ? 'Regular Price'
                          : `${recommended.discount_pct}% Discount Offer`}
                      </p>
                    </div>

                    <div className="bg-[#181E30]/80 rounded-xl p-3.5 border border-slate-800 text-center">
                      <p className="text-[11px] text-slate-400">Units Sold (Stock Applied)</p>
                      <p className="text-lg font-bold text-white mt-1">
                        {recommended.fulfilled_demand ?? recommended.predicted_demand} units
                      </p>
                      <p className="text-[10px] text-slate-400">
                        Expected: {recommended.raw_predicted_demand ?? recommended.predicted_demand}
                        {recommended.inventory_capped ? ' (Stock limit)' : ''}
                      </p>
                    </div>

                    <div className="bg-[#181E30]/80 rounded-xl p-3.5 border border-slate-800 text-center">
                      <p className="text-[11px] text-slate-400">Total Sales Amount</p>
                      <p className="text-lg font-bold text-slate-100 mt-1">₹{recommended.estimated_revenue.toFixed(2)}</p>
                    </div>

                    <div className="bg-[#181E30]/80 rounded-xl p-3.5 border border-slate-800 text-center">
                      <p className="text-[11px] text-slate-400">Profit Earned (7 Days)</p>
                      <p className="text-xl font-bold text-emerald-400 mt-1">₹{recommended.estimated_profit.toFixed(2)}</p>
                      <p className="text-[10px] text-purple-300 mt-0.5">{recommended.profit_margin_pct}% profit</p>
                    </div>
                  </div>
                </div>

                <div className="mt-5 pt-4 border-t border-purple-900/30 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
                  <span className="flex items-center gap-1.5 text-emerald-400">
                    <ShieldCheck className="w-4 h-4" />
                    Safe Price Range: ₹{recommendations.min_allowed_price.toFixed(2)} – ₹{recommendations.max_allowed_price.toFixed(2)}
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
              <p className="font-semibold">No selling price fits all of your current shop rules.</p>
              {recommendations.conflict_reasons?.map((r, i) => (
                <p key={i} className="text-xs text-rose-300">• {r}</p>
              ))}
            </div>
          )}

          {/* Chart + Selected Option Review Card */}
          {chartData.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 bg-[#121726] border border-slate-800 rounded-2xl p-6">
                <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                  <div>
                    <h3 className="text-sm font-bold text-white">Compare Top {recommendations.scenarios.length} Price Options</h3>
                    <p className="text-xs text-slate-400">Ranked from highest profit earned to lowest</p>
                  </div>
                  <div className="flex items-center gap-1.5 bg-[#181E30] p-1 rounded-xl border border-slate-800 text-xs">
                    <button
                      onClick={() => setChartMetric('financials')}
                      className={`px-3 py-1 rounded-lg font-semibold transition ${
                        chartMetric === 'financials' ? 'bg-purple-600 text-white' : 'text-slate-400 hover:text-white'
                      }`}
                    >
                      Profit & Total Sales
                    </button>
                    <button
                      onClick={() => setChartMetric('units')}
                      className={`px-3 py-1 rounded-lg font-semibold transition ${
                        chartMetric === 'units' ? 'bg-purple-600 text-white' : 'text-slate-400 hover:text-white'
                      }`}
                    >
                      Expected Units Sold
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
                        <Bar dataKey="profit" name="Profit Earned (₹)" fill="#10B981" radius={[5, 5, 0, 0]} />
                        <Bar dataKey="revenue" name="Total Sales Amount (₹)" fill="#8B5CF6" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    ) : (
                      <BarChart data={chartData}>
                        <XAxis dataKey="label" stroke="#64748B" fontSize={10} tickLine={false} />
                        <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                        <Tooltip contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }} />
                        <Legend wrapperStyle={{ fontSize: '11px' }} />
                        <Bar dataKey="units" name="Units Sold (with Stock Limit)" fill="#6366F1" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    )}
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      <GitCompare className="w-4 h-4 text-purple-400" />
                      <span>Review Selected Option</span>
                    </h3>
                    {focusedScenario && <ApprovalBadge status={focusedScenario.approval_status} />}
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Click any row in the Top 5 table to check its price and approve or reject it.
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
                          <p className="text-[10px] text-purple-300 font-bold">OPTION #{focusedScenario.rank}</p>
                          <p className="font-bold text-white text-sm">₹{focusedScenario.candidate_price.toFixed(2)}</p>
                          <p className="text-[10px] text-slate-400">
                            {focusedScenario.promotion_type === 'No Promotion' ? 'Regular Price' : `${focusedScenario.discount_pct}% Off`}
                          </p>
                        </div>
                      </div>

                      <div className="flex justify-between py-1.5 border-b border-slate-800/70">
                        <span className="text-slate-400">Expected / Stock-Capped Sales</span>
                        <span className="font-semibold text-white">
                          {focusedScenario.raw_predicted_demand ?? focusedScenario.predicted_demand} / {focusedScenario.fulfilled_demand ?? focusedScenario.predicted_demand} units
                        </span>
                      </div>
                      <div className="flex justify-between py-1.5 border-b border-slate-800/70">
                        <span className="text-slate-400">Total Sales Amount</span>
                        <span className="font-semibold text-slate-200">₹{focusedScenario.estimated_revenue.toFixed(2)}</span>
                      </div>
                      <div className="flex justify-between py-1.5 border-b border-slate-800/70">
                        <span className="text-slate-400">Profit Earned</span>
                        <span className="font-bold text-emerald-400">₹{focusedScenario.estimated_profit.toFixed(2)}</span>
                      </div>
                      <div className="flex justify-between py-1.5">
                        <span className="text-slate-400">Profit %</span>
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

          {/* Top 5 Ranked Suggested Prices Table */}
          <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-2xl">
            <div className="p-6 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-base font-bold text-white">
                  Top {recommendations.scenarios.length} Suggested Price Options
                </h3>
                <span className="text-xs text-slate-400">
                  Up to 5 best options • {recommendations.filter_summary?.feasible_count ?? recommendations.scenarios.length} follow your rules • {recommendations.filter_summary?.rejected_count ?? recommendations.infeasible_scenarios_count ?? 0} blocked by price rules
                </span>
              </div>
              {rejectedList.length > 0 && (
                <button
                  onClick={() => setShowRejected((v) => !v)}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-[#181E30] border border-slate-700 text-slate-300 hover:text-white transition"
                >
                  {showRejected ? 'Hide Blocked Prices' : `Show Blocked Prices (${rejectedList.length})`}
                </button>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-slate-300">
                <thead className="bg-[#181E30] text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-4 py-3.5 whitespace-nowrap">Rank</th>
                    <th className="px-4 py-3.5 whitespace-nowrap">Current Price</th>
                    <th className="px-4 py-3.5 whitespace-nowrap">Suggested Price</th>
                    <th className="px-4 py-3.5 whitespace-nowrap">Offer Type</th>
                    <th className="px-4 py-3.5 whitespace-nowrap">Expected Units to Sell</th>
                    <th className="px-4 py-3.5 whitespace-nowrap">Units Sold (With Stock)</th>
                    <th className="px-4 py-3.5 whitespace-nowrap">Total Sales Amount</th>
                    <th className="px-4 py-3.5 whitespace-nowrap">Profit Earned</th>
                    <th className="px-4 py-3.5 whitespace-nowrap">Approval Status</th>
                    <th className="px-4 py-3.5 text-right whitespace-nowrap">Actions</th>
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
                          <span className="ml-1.5 text-[10px] text-amber-300">(stock cap)</span>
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

            {showRejected && rejectedList.length > 0 && (
              <div className="border-t border-slate-800 bg-rose-950/10">
                <div className="p-5 space-y-3">
                  <h4 className="text-xs font-bold text-rose-300 uppercase tracking-wider">
                    Prices Blocked by Your Shop Rules
                  </h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs">
                    {paginatedRejected.map((rj, idx) => (
                      <div key={idx} className="p-3 rounded-xl bg-[#121726] border border-rose-500/20 flex items-center justify-between gap-3">
                        <div className="min-w-0">
                          <span className="font-bold text-white">₹{rj.candidate_price.toFixed(2)}</span>
                          <span className="text-slate-400 ml-2">
                            ({rj.promotion_type === 'No Promotion' ? 'Regular Price' : `${rj.discount_pct}% Discount`})
                          </span>
                          <p className="text-[11px] text-rose-300 mt-0.5 truncate" title={rj.constraint_notes?.join(' ')}>
                            {rj.constraint_notes?.join(' ') || 'Breaks shop price rule'}
                          </p>
                        </div>
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30 flex-shrink-0">
                          Blocked
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
                <Pagination
                  page={rejectedPage}
                  pageSize={rejectedPageSize}
                  total={rejectedList.length}
                  totalPages={rejectedTotalPages}
                  onPageChange={setRejectedPage}
                  onPageSizeChange={(nextSize) => {
                    setRejectedPageSize(nextSize);
                    setRejectedPage(1);
                  }}
                  itemLabel="blocked prices"
                />
              </div>
            )}
          </div>

          {/* Server-Side Paginated Shop Owner Decision History */}
          <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
            <div className="p-5 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-white">Your Approved, Rejected & Applied Prices</h3>
                <p className="text-xs text-slate-400">Saved history of price choices for this product</p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 bg-[#181E30] p-1 rounded-xl border border-slate-800 text-xs">
                {[
                  { key: 'REVIEWED', label: 'Reviewed' },
                  { key: 'APPLIED', label: 'Applied' },
                  { key: 'APPROVED', label: 'Approved' },
                  { key: 'REJECTED', label: 'Rejected' },
                  { key: 'ALL', label: 'All' },
                ].map((f) => (
                  <button
                    key={f.key}
                    onClick={() => {
                      setHistoryStatusFilter(f.key);
                      setHistoryPage(1);
                    }}
                    className={`px-3 py-1 rounded-lg font-semibold transition ${
                      historyStatusFilter === f.key
                        ? 'bg-purple-600 text-white'
                        : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-slate-300">
                <thead className="bg-[#181E30] text-slate-400 border-b border-slate-800">
                  <tr>
                    <SortableHeader label="Rank" sortKey="rank" currentSortBy={historySortBy} currentSortDir={historySortDir} onSort={handleHistorySort} className="px-4 py-3" />
                    <SortableHeader label="Price Change" sortKey="candidate_price" currentSortBy={historySortBy} currentSortDir={historySortDir} onSort={handleHistorySort} className="px-4 py-3" />
                    <th className="px-4 py-3 whitespace-nowrap">Offer</th>
                    <SortableHeader label="Units Sold" sortKey="fulfilled_demand" currentSortBy={historySortBy} currentSortDir={historySortDir} onSort={handleHistorySort} className="px-4 py-3" />
                    <SortableHeader label="Profit Earned" sortKey="estimated_profit" currentSortBy={historySortBy} currentSortDir={historySortDir} onSort={handleHistorySort} className="px-4 py-3" />
                    <SortableHeader label="Status" sortKey="approval_status" currentSortBy={historySortBy} currentSortDir={historySortDir} onSort={handleHistorySort} className="px-4 py-3" />
                    <SortableHeader label="Updated At" sortKey="updated_at" currentSortBy={historySortBy} currentSortDir={historySortDir} onSort={handleHistorySort} align="right" className="px-4 py-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {historyItems.length > 0 ? (
                    historyItems.map((h) => (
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
                    ))
                  ) : (
                    <tr>
                      <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                        No {historyStatusFilter.toLowerCase()} price decisions recorded yet for this product.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <Pagination
              page={historyPage}
              pageSize={historyPageSize}
              total={historyTotal}
              totalPages={historyTotalPages}
              onPageChange={setHistoryPage}
              onPageSizeChange={(nextSize) => {
                setHistoryPageSize(nextSize);
                setHistoryPage(1);
              }}
              itemLabel="history entries"
            />
          </div>
        </div>
      ) : null}

      {/* Explicit Confirmation Modal before Applying Price */}
      {confirmApplyScenario && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
          <div className="bg-[#121726] border border-purple-500/40 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <h3 className="text-lg font-bold text-white">Confirm Price Change</h3>
            <p className="text-xs text-slate-300 leading-relaxed">
              Are you sure you want to update the selling price of{' '}
              <strong className="text-white">{recommendations?.product_name}</strong>{' '}
              from{' '}
              <strong className="text-slate-200">₹{recommendations?.current_price.toFixed(2)}</strong>{' '}
              to{' '}
              <strong className="text-emerald-400">₹{confirmApplyScenario.candidate_price.toFixed(2)}</strong>{' '}
              (Expected 7-day profit earned: <strong className="text-emerald-400">₹{confirmApplyScenario.estimated_profit.toFixed(2)}</strong>)?
            </p>
            <div className="p-3 rounded-xl bg-[#181E30] border border-slate-800 text-[11px] text-slate-400">
              PriceWise never changes prices automatically. Confirming saves this choice and updates the active product price.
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
