import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, AlertTriangle, Check, X } from 'lucide-react';
import { useShop } from '../context/ShopContext';
import { ProductSearchSelect } from '../components/common/ProductSearchSelect';
import API from '../services/api';

export const SetConstraints = () => {
  const { productId: paramProductId } = useParams();
  const { activeShop } = useShop();
  const navigate = useNavigate();

  const [selectedPid, setSelectedPid] = useState(paramProductId || '');
  const [productName, setProductName] = useState('Product');
  const [currentPrice, setCurrentPrice] = useState(64);
  const [costPrice, setCostPrice] = useState(52);
  const [mrp, setMrp] = useState(68);
  const [maxDiscount, setMaxDiscount] = useState(15);
  const [minMargin, setMinMargin] = useState(10);
  const [maxPriceChange, setMaxPriceChange] = useState(20);
  const [availableStock, setAvailableStock] = useState(120);

  const [evaluation, setEvaluation] = useState(null);
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState('');
  const [error, setError] = useState('');

  const handleProductChange = useCallback((pid) => {
    setSelectedPid(pid);
  }, []);

  useEffect(() => {
    if (paramProductId) {
      setSelectedPid(paramProductId);
    }
  }, [paramProductId]);

  useEffect(() => {
    if (activeShop && selectedPid) {
      loadInitialConstraints(selectedPid);
    }
  }, [activeShop, selectedPid]);

  const loadInitialConstraints = async (pid) => {
    setSavedNotice('');
    try {
      const prodRes = await API.get(`/shops/${activeShop.shop_id}/products/${pid}`);
      setProductName(prodRes.data.product_name);
      const currP = prodRes.data.current_price || 50;
      setCurrentPrice(currP);

      const res = await API.get(`/shops/${activeShop.shop_id}/products/${pid}/constraints`);
      setCostPrice(res.data.cost_price);
      setMrp(res.data.mrp);
      setMaxDiscount(res.data.max_discount_pct);
      setMinMargin(res.data.min_margin_pct);
      setMaxPriceChange(res.data.max_price_change_pct ?? 20);
      setAvailableStock(res.data.available_stock);

      evaluate(pid, {
        cost_price: res.data.cost_price,
        mrp: res.data.mrp,
        max_discount_pct: res.data.max_discount_pct,
        min_margin_pct: res.data.min_margin_pct,
        max_price_change_pct: res.data.max_price_change_pct ?? 20,
        current_price: currP,
        available_stock: res.data.available_stock,
      });
    } catch (err) {
      console.error('Failed to load constraints:', err);
    }
  };

  const buildPayload = () => ({
    cost_price: parseFloat(costPrice) || 0,
    mrp: parseFloat(mrp) || 0,
    max_discount_pct: parseFloat(maxDiscount) || 0,
    min_margin_pct: parseFloat(minMargin) || 0,
    max_price_change_pct: maxPriceChange === '' ? null : parseFloat(maxPriceChange),
    current_price: parseFloat(currentPrice) || null,
    available_stock: parseInt(availableStock) || 0,
  });

  const evaluate = async (pidOverride, payloadOverride) => {
    const pid = pidOverride || selectedPid;
    if (!pid || !activeShop) return;
    setError('');
    setSavedNotice('');
    try {
      const res = await API.post(
        `/shops/${activeShop.shop_id}/products/${pid}/constraints/evaluate`,
        payloadOverride || buildPayload()
      );
      setEvaluation(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not check pricing rules.');
    }
  };

  const handleSaveConstraints = async () => {
    if (!selectedPid || !activeShop) return;
    setSaving(true);
    setError('');
    setSavedNotice('');
    try {
      const res = await API.post(
        `/shops/${activeShop.shop_id}/products/${selectedPid}/constraints/save`,
        buildPayload()
      );
      setEvaluation(res.data.evaluation);
      setSavedNotice('Pricing rules saved for this product.');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save pricing rules.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {paramProductId && (
        <button
          onClick={() => navigate(`/products/${paramProductId}`)}
          className="inline-flex items-center gap-2 text-xs font-semibold text-slate-400 hover:text-white transition"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Product Details</span>
        </button>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Check Price Rules</h1>
          <p className="text-sm text-slate-400 mt-1">
            Set your purchase cost, profit requirement, and available stock for{' '}
            <span className="text-purple-400 font-semibold">{productName}</span> (Current Price: ₹{Number(currentPrice).toFixed(2)}).
          </p>
        </div>

        {!paramProductId && (
          <ProductSearchSelect
            shopId={activeShop?.shop_id}
            value={selectedPid}
            onChange={handleProductChange}
            placeholder="Search or select product..."
          />
        )}
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-sm font-medium">
          {error}
        </div>
      )}

      {savedNotice && (
        <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs font-semibold flex items-center justify-between">
          <span>{savedNotice}</span>
          <button
            onClick={() => navigate(`/recommendations?product_id=${selectedPid}`)}
            className="underline text-emerald-200 hover:text-white"
          >
            See Suggested Prices →
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Left Inputs Column */}
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Your Purchase Cost (₹)</label>
              <input
                type="number"
                step="0.01"
                value={costPrice}
                onChange={(e) => setCostPrice(e.target.value)}
                className="w-full bg-[#181E30] border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-purple-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Printed MRP (₹)</label>
              <input
                type="number"
                step="0.01"
                value={mrp}
                onChange={(e) => setMrp(e.target.value)}
                className="w-full bg-[#181E30] border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-purple-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Max Discount Allowed (%)</label>
              <input
                type="number"
                step="0.1"
                value={maxDiscount}
                onChange={(e) => setMaxDiscount(e.target.value)}
                className="w-full bg-[#181E30] border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-purple-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Minimum Profit Requirement (%)</label>
              <input
                type="number"
                step="0.1"
                value={minMargin}
                onChange={(e) => setMinMargin(e.target.value)}
                className="w-full bg-[#181E30] border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-purple-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Max Price Change Allowed (±%)</label>
              <input
                type="number"
                step="0.5"
                value={maxPriceChange}
                onChange={(e) => setMaxPriceChange(e.target.value)}
                className="w-full bg-[#181E30] border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-purple-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Available Stock (Units)</label>
              <input
                type="number"
                value={availableStock}
                onChange={(e) => setAvailableStock(e.target.value)}
                className="w-full bg-[#181E30] border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-purple-500"
              />
            </div>
          </div>

          <div className="pt-4 flex gap-3">
            <button
              type="button"
              onClick={() => evaluate()}
              className="flex-1 py-3 px-4 rounded-xl bg-[#181E30] border border-slate-700 text-slate-200 font-semibold text-xs hover:bg-slate-800 transition"
            >
              Check Price Rules
            </button>
            <button
              type="button"
              onClick={handleSaveConstraints}
              disabled={saving || (evaluation && !evaluation.is_valid)}
              className="flex-1 py-3 px-4 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 text-white font-semibold text-xs shadow-lg shadow-purple-600/30 hover:from-purple-500 hover:to-indigo-500 transition disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Save Price Rules'}
            </button>
          </div>
        </div>

        {/* Right Output Evaluation Card */}
        <div className="bg-[#121726] border border-slate-800 rounded-2xl p-6 flex flex-col justify-between">
          <div>
            {!evaluation ? (
              <div className="h-full min-h-[260px] flex flex-col items-center justify-center text-center bg-[#181E30]/50 rounded-2xl border border-slate-800 p-6 space-y-2">
                <CheckCircle2 className="w-8 h-8 text-purple-400" />
                <h4 className="text-sm font-bold text-white">Ready to Check Price Rules</h4>
                <p className="text-xs text-slate-400 max-w-xs">
                  Select a product and click <strong>Check Price Rules</strong> to calculate your safe selling price range.
                </p>
              </div>
            ) : evaluation.is_valid ? (
              <div className="space-y-6">
                <div className="flex items-center gap-3 p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
                  <CheckCircle2 className="w-6 h-6 flex-shrink-0" />
                  <div>
                    <h3 className="text-sm font-bold text-emerald-300">SAFE SELLING PRICE RANGE</h3>
                    <p className="text-xs text-emerald-400/80">All your shop rules are satisfied inside this range.</p>
                  </div>
                </div>

                <div className="bg-[#181E30] rounded-2xl p-6 border border-slate-800 text-center space-y-4">
                  <div className="flex items-center justify-between text-2xl font-extrabold text-white">
                    <span>₹{evaluation.min_allowed_price.toFixed(2)}</span>
                    <span className="text-slate-600 text-base">─────────</span>
                    <span>₹{evaluation.max_allowed_price.toFixed(2)}</span>
                  </div>

                  <div className="relative w-full h-3 rounded-full bg-slate-800 overflow-hidden">
                    <div className="absolute inset-0 bg-gradient-to-r from-purple-600 to-indigo-500 rounded-full"></div>
                  </div>

                  <div className="flex justify-between text-[11px] text-slate-400 font-medium px-1">
                    <span>Lowest Safe Price</span>
                    <span>Highest Safe Price</span>
                  </div>
                </div>

                <div className="space-y-3 pt-2">
                  {evaluation.checks.map((chk, idx) => (
                    <div key={idx} className="flex items-center gap-3 text-xs">
                      <div className={`w-5 h-5 rounded-full ${chk.passed ? 'bg-emerald-500/10 text-emerald-400' : 'bg-amber-500/10 text-amber-400'} flex items-center justify-center flex-shrink-0`}>
                        {chk.passed ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                      </div>
                      <span className="font-semibold text-slate-200">{chk.label}</span>
                      <span className="text-[11px] text-slate-500 ml-auto text-right">{chk.detail}</span>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-6">
                <div className="flex items-center gap-3 p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400">
                  <AlertTriangle className="w-6 h-6 flex-shrink-0" />
                  <div>
                    <h3 className="text-sm font-bold text-rose-300">CONFLICT IN PRICING RULES</h3>
                    <p className="text-xs text-rose-400/90">No selling price can satisfy all your rules at once.</p>
                  </div>
                </div>

                <div className="bg-[#181E30] rounded-2xl p-6 border border-slate-800 text-center space-y-3">
                  <AlertTriangle className="w-10 h-10 text-rose-400 mx-auto" />
                  <h4 className="text-sm font-bold text-white">Why These Rules Clash</h4>
                  <div className="text-xs text-rose-300 space-y-1 text-left bg-rose-950/20 p-4 rounded-xl border border-rose-900/40">
                    {evaluation?.conflict_reasons.map((r, i) => (
                      <p key={i}>• {r}</p>
                    ))}
                  </div>
                  <p className="text-xs text-slate-400">Adjust your cost, MRP, margin, or price jump % on the left.</p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
