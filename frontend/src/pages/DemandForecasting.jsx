import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  LineChart as LineIcon,
  Play,
  Trophy,
  CheckCircle2,
  AlertCircle,
  HardDrive,
  Calendar,
  RefreshCw,
} from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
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

const FEATURE_LABELS = {
  selling_price: 'Selling Price (₹)',
  day_of_week: 'Day of the Week (Mon–Sun)',
  is_weekend: 'Weekend vs Weekday',
  lag_1: "Yesterday's Sales",
  lag_7: 'Sales Same Day Last Week',
  lag_14: 'Sales 2 Weeks Ago',
  rolling_mean_7: '7-Day Average Sales',
  rolling_std_7: 'Weekly Sales Variation',
  rolling_mean_14: '14-Day Average Sales',
  discount_pct: 'Discount % Offered',
  is_promo: 'On Promotion / Offer',
  price_change_pct: 'Recent Price Change %',
  day_of_month: 'Day of the Month',
  month: 'Month of the Year',
  week_of_year: 'Week of the Year',
};

const MODEL_LABELS = {
  'Seasonal Naive': 'Last Week Pattern (Baseline)',
  'Random Forest': 'Smart Pattern AI (Random Forest)',
  'XGBoost': 'Advanced Trend AI (XGBoost)',
  'Statistical Fallback': 'Statistical Baseline (Fallback)',
  'Simple Moving Average': 'Simple Daily Average (Baseline)',
};

export const DemandForecasting = () => {
  const { activeShop } = useShop();
  const [searchParams] = useSearchParams();
  const initialPid = searchParams.get('product_id') || '';

  const [products, setProducts] = useState([]);
  const [selectedPid, setSelectedPid] = useState(initialPid);
  const [preferredModel, setPreferredModel] = useState('');
  const [trainingResult, setTrainingResult] = useState(null);
  const [forecastResult, setForecastResult] = useState(null);
  const [loadingTrain, setLoadingTrain] = useState(false);
  const [loadingPred, setLoadingPred] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (activeShop) {
      loadProducts();
    }
  }, [activeShop]);

  useEffect(() => {
    if (activeShop && selectedPid) {
      loadSavedForecast(selectedPid);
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

  const loadSavedForecast = async (pid) => {
    setError('');
    setTrainingResult(null);
    setForecastResult(null);
    try {
      setLoadingPred(true);
      const res = await API.get(`/shops/${activeShop.shop_id}/products/${pid}/forecasting/predict`);
      setForecastResult(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Forecast not ready yet — this product needs more past sales records.');
    } finally {
      setLoadingPred(false);
    }
  };

  const handleTrainModels = async () => {
    if (!activeShop || !selectedPid) return;
    setError('');
    setLoadingTrain(true);
    try {
      const q = preferredModel ? `?preferred_model=${encodeURIComponent(preferredModel)}` : '';
      const res = await API.post(`/shops/${activeShop.shop_id}/products/${selectedPid}/forecasting/train${q}`);
      setTrainingResult(res.data);
      const predRes = await API.get(`/shops/${activeShop.shop_id}/products/${selectedPid}/forecasting/predict`);
      setForecastResult(predRes.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not update the forecast for this product.');
    } finally {
      setLoadingTrain(false);
    }
  };

  const selectedProduct = products.find((p) => String(p.product_id) === String(selectedPid));
  const comparisons = trainingResult?.comparisons || forecastResult?.comparisons || [];
  const featureImportances = trainingResult?.feature_importances || forecastResult?.feature_importances || [];

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
            <LineIcon className="w-6 h-6 text-purple-400" />
            <span>7-Day Sales Forecast</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            See how many units you are likely to sell over the next 7 days based on your past sales.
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
            <option value="Seasonal Naive" className="bg-slate-900">Last Week Pattern (Baseline)</option>
            <option value="Random Forest" className="bg-slate-900">Smart Pattern AI (Random Forest)</option>
            <option value="XGBoost" className="bg-slate-900">Advanced Trend AI (XGBoost)</option>
            <option value="Statistical Fallback" className="bg-slate-900">Statistical Baseline (Fallback)</option>
          </select>

          <button
            onClick={handleTrainModels}
            disabled={loadingTrain || !selectedPid}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 text-white font-semibold text-xs shadow-lg shadow-purple-600/30 hover:from-purple-500 hover:to-indigo-500 transition disabled:opacity-50"
          >
            {loadingTrain ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            <span>{loadingTrain ? 'Updating Forecast...' : 'Update & Test Forecast'}</span>
          </button>
        </div>
      </div>

      {selectedProduct && (
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="text-sm font-bold text-white">{selectedProduct.product_name}</span>
            <StatusBadge status={selectedProduct.data_sufficiency_status} />
            <span className="text-xs text-slate-400">
              {selectedProduct.record_count} days of sales • Current Price: ₹{selectedProduct.current_price.toFixed(2)}
            </span>
          </div>
          {forecastResult?.artifact_path && (
            <div className="flex items-center gap-2 text-[11px] text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-3 py-1.5 rounded-xl">
              <HardDrive className="w-3.5 h-3.5" />
              <span>Saved AI Method: {MODEL_LABELS[forecastResult.selected_model] || forecastResult.selected_model}</span>
            </div>
          )}
        </div>
      )}

      {forecastResult?.is_fallback && !error && (
        <div className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs flex items-start gap-3">
          <AlertCircle className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <p className="font-bold text-amber-300">
              Statistical Fallback Mode Active ({forecastResult.fallback_method || 'Statistical Baseline'})
            </p>
            <p className="text-amber-200/90">
              {forecastResult.fallback_reason || 'Limited sales history available, so PriceWise used a reliable statistical average instead of full AI.'}
            </p>
          </div>
        </div>
      )}

      {error && (
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-medium flex items-center gap-2">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {(loadingTrain || loadingPred) && (
        <div className="text-center py-12 text-slate-400 text-sm">
          <RefreshCw className="w-7 h-7 text-purple-400 animate-spin mx-auto mb-2" />
          <p>Checking past sales accuracy and building your 7-day forecast...</p>
        </div>
      )}

      {/* Next 7-Day Forecast Section */}
      {forecastResult && !loadingPred && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="bg-gradient-to-br from-purple-950/60 via-[#121726] to-indigo-950/50 border border-purple-500/30 rounded-2xl p-6 flex flex-col justify-between">
            <div>
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/30 mb-4">
                <Calendar className="w-3.5 h-3.5" />
                <span>NEXT 7 DAYS EXPECTED SALES</span>
              </div>
              <p className="text-xs text-slate-400">Total Units Expected to Sell</p>
              <h2 className="text-4xl font-extrabold text-white mt-1">{forecastResult.total_7_day_demand} units</h2>
              <p className="text-xs text-emerald-400 font-semibold mt-2">
                Average: {forecastResult.avg_daily_forecast} units/day
              </p>
            </div>
            <div className="mt-6 pt-4 border-t border-slate-800 space-y-1 text-xs text-slate-400">
              <p>Forecast Method: <strong className="text-white">{MODEL_LABELS[forecastResult.selected_model] || forecastResult.selected_model}</strong></p>
              <p>Tested on recent past sales days (most accurate method picked automatically).</p>
            </div>
          </div>

          <div className="lg:col-span-2 bg-[#121726] border border-slate-800 rounded-2xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-bold text-white">Day-by-Day Expected Sales (Next 7 Days)</h3>
              <span className="text-xs text-slate-400">At Current Price ₹{forecastResult.current_price?.toFixed(2)}</span>
            </div>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={forecastResult.forecasts}>
                  <XAxis dataKey="date_label" stroke="#64748B" fontSize={11} tickLine={false} />
                  <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: 'rgba(139, 92, 246, 0.12)' }}
                    contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }}
                  />
                  <Bar dataKey="predicted_demand" name="Expected Units" fill="#8B5CF6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Forecast Accuracy Comparison Table */}
      {comparisons.length > 0 && (
        <div className="bg-[#121726] border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
          <div className="p-5 border-b border-slate-800 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-bold text-white">Forecast Accuracy Check (Tested on Past Sales)</h3>
              <p className="text-xs text-slate-400 mt-0.5">We tested 3 forecasting methods on your older sales history to see which one is most accurate (Lower error = better).</p>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-300">
              <thead className="bg-[#181E30] text-xs font-semibold text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-5 py-3.5 whitespace-nowrap">Forecasting Method</th>
                  <th className="px-4 py-3.5 whitespace-nowrap">Practice Error %</th>
                  <th className="px-4 py-3.5 whitespace-nowrap">Avg Daily Miss (Units)</th>
                  <th className="px-4 py-3.5 whitespace-nowrap">Peak Miss (Units)</th>
                  <th className="px-4 py-3.5 whitespace-nowrap">Overall Test Error %</th>
                  <th className="px-5 py-3.5 text-right whitespace-nowrap">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {comparisons.map((c) => (
                  <tr key={c.model_name} className={c.is_selected ? 'bg-purple-950/20 text-white font-semibold' : ''}>
                    <td className="px-5 py-4 flex items-center gap-2 whitespace-nowrap">
                      {c.is_selected && <Trophy className="w-4 h-4 text-amber-400" />}
                      <span>{MODEL_LABELS[c.model_name] || c.model_name}</span>
                    </td>
                    <td className="px-4 py-4 text-slate-400 whitespace-nowrap">{c.val_wape !== undefined ? `${c.val_wape}%` : '-'}</td>
                    <td className="px-4 py-4 whitespace-nowrap">{c.mae} units</td>
                    <td className="px-4 py-4 whitespace-nowrap">{c.rmse} units</td>
                    <td className="px-4 py-4 text-purple-300 font-bold whitespace-nowrap">{c.wape}%</td>
                    <td className="px-5 py-4 text-right whitespace-nowrap">
                      {c.is_selected ? (
                        <span className="inline-flex items-center gap-1 whitespace-nowrap px-2.5 py-1 rounded-full text-xs bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Best Pick
                        </span>
                      ) : (
                        <span className="text-xs text-slate-500 whitespace-nowrap">Checked</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Past Match Chart + What Drives Your Sales Most */}
      {(trainingResult?.test_series?.length > 0 || featureImportances.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {trainingResult?.test_series?.length > 0 && (
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6">
              <h3 className="text-sm font-bold text-white mb-1">How Well the Forecast Matched Past Sales</h3>
              <p className="text-xs text-slate-400 mb-4">Comparing real past sales vs AI prediction on recent test days</p>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trainingResult.test_series}>
                    <XAxis dataKey="date" stroke="#64748B" fontSize={10} tickLine={false} />
                    <YAxis stroke="#64748B" fontSize={10} tickLine={false} />
                    <Tooltip contentStyle={{ backgroundColor: '#181E30', borderColor: '#334155', borderRadius: '10px', color: '#FFF' }} />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Line type="monotone" dataKey="actual" name="Actual Sales" stroke="#10B981" strokeWidth={2.5} dot={false} />
                    <Line type="monotone" dataKey="predicted" name="Best AI Forecast" stroke="#8B5CF6" strokeWidth={2.5} dot={false} />
                    <Line type="monotone" dataKey="baseline_naive" name="Last Week Pattern" stroke="#64748B" strokeDasharray="4 4" dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {featureImportances.length > 0 && (
            <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6">
              <h3 className="text-sm font-bold text-white mb-1">What Drives Your Sales Most?</h3>
              <p className="text-xs text-slate-400 mb-4">
                Key factors from your past sales data that most influence daily units sold
              </p>
              <div className="space-y-3">
                {featureImportances.map((fi) => (
                  <div key={fi.feature} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="font-medium text-slate-200">
                        {FEATURE_LABELS[fi.feature] || fi.feature}
                      </span>
                      <span className="text-purple-400 font-semibold">{fi.importance}% impact</span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-slate-800 overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-purple-600 to-indigo-500 rounded-full"
                        style={{ width: `${Math.min(100, fi.importance * 2)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
