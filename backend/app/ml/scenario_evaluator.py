from typing import Any, Dict, List, Optional
import numpy as np
from app.constraint_engine.evaluator import ConstraintEngine
from app.ml.price_response import PriceResponseEstimator
from app.schemas.constraint import ConstraintInput


class ScenarioEvaluator:
    """
    Stage I / Module 6 — Unified Scenario Evaluation & Feasible Filtering Engine.
    For each candidate (price, promotion) scenario:
      1. Determines effective price and discount percentage.
      2. Obtains demand & uncertainty estimates from Module 4 PriceResponseEstimator
         (automatically falling back to Statistical Fallback on sparse/constant-price data).
      3. Applies inventory cap Q_f = min(Q_predicted, available_stock) over the horizon.
      4. Computes expected revenue, gross profit = (P - C) * Q_f, and profit margin %.
      5. Evaluates and filters scenarios against retailer business constraints.
    """

    @staticmethod
    def check_scenario_feasibility(
        candidate_price: float,
        discount_pct: float,
        cost_price: float,
        mrp: float,
        max_discount_pct: float,
        min_margin_pct: float,
        max_price_change_pct: Optional[float],
        current_price: Optional[float],
        available_stock: int,
        promotion_type: str = "No Promotion",
    ) -> Dict[str, Any]:
        reasons: List[str] = []
        violated_rules: List[str] = []

        if available_stock <= 0:
            reasons.append("No available inventory (stock = 0).")
            violated_rules.append("Zero Inventory")
        if candidate_price > mrp + 0.01:
            reasons.append(f"Price ₹{candidate_price:.2f} exceeds MRP ₹{mrp:.2f}.")
            violated_rules.append("Exceeds MRP")
        if candidate_price < cost_price - 0.01:
            reasons.append(f"Price ₹{candidate_price:.2f} is below cost ₹{cost_price:.2f}.")
            violated_rules.append("Below Cost")
        if mrp > 0:
            effective_disc = ((mrp - candidate_price) / mrp) * 100.0
            if effective_disc > max_discount_pct + 0.05 or discount_pct > max_discount_pct + 0.05:
                reasons.append(f"Discount {max(effective_disc, discount_pct):.1f}% exceeds max {max_discount_pct:.1f}%.")
                violated_rules.append("Exceeds Max Discount")
        if promotion_type == "Percentage Discount" and max_discount_pct <= 0.0:
            reasons.append("Percentage discount promotions are disabled (max discount = 0%).")
            violated_rules.append("Promotion Not Allowed")

        margin_pct = ((candidate_price - cost_price) / candidate_price * 100.0) if candidate_price > 0 else 0.0
        if margin_pct < min_margin_pct - 0.05:
            reasons.append(f"Margin {margin_pct:.1f}% is below minimum {min_margin_pct:.1f}%.")
            violated_rules.append("Below Min Margin")

        if current_price and current_price > 0 and max_price_change_pct is not None:
            pct_diff = abs(candidate_price - current_price) / current_price * 100.0
            if pct_diff > max_price_change_pct + 0.05:
                reasons.append(f"Price change {pct_diff:.1f}% exceeds max change {max_price_change_pct:.1f}%.")
                violated_rules.append("Exceeds Max Price Change")

        return {
            "is_feasible": len(reasons) == 0,
            "margin_pct": round(margin_pct, 1),
            "reasons": reasons,
            "violated_rules": violated_rules,
        }

    @staticmethod
    def filter_feasible_scenarios(evaluated_scenarios: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Separates evaluated scenarios into feasible and rejected lists and computes
        a rule-level rejection breakdown summary.
        """
        feasible: List[Dict[str, Any]] = []
        rejected: List[Dict[str, Any]] = []
        rejection_breakdown: Dict[str, int] = {}

        for s in evaluated_scenarios:
            if s.get("is_feasible", True):
                feasible.append(s)
            else:
                rejected.append(s)
                for rule in s.get("violated_rules") or ["Constraint Violation"]:
                    rejection_breakdown[rule] = rejection_breakdown.get(rule, 0) + 1

        return {
            "feasible": feasible,
            "rejected": rejected,
            "summary": {
                "total_evaluated": len(evaluated_scenarios),
                "feasible_count": len(feasible),
                "rejected_count": len(rejected),
                "rejection_breakdown": rejection_breakdown,
            },
        }

    @staticmethod
    def enrich_grid_scenarios(
        raw_scenarios: List[Dict[str, Any]],
        cost_price: float,
        mrp: float,
        max_discount_pct: float,
        min_margin_pct: float,
        max_price_change_pct: Optional[float],
        current_price: Optional[float],
        available_stock: int,
        horizon_days: int = 7,
    ) -> List[Dict[str, Any]]:
        """
        Attaches inventory-capped demand, horizon revenue, gross profit, margin %,
        profit delta vs current baseline, and per-scenario constraint feasibility checks.
        """
        stock_cap = max(0.0, float(available_stock))

        # Locate baseline current-price No Promotion profit if present for delta comparison
        baseline_profit: Optional[float] = None
        if current_price and current_price > 0:
            for s in raw_scenarios:
                if (
                    abs(float(s["candidate_price"]) - float(current_price)) < 0.015
                    and s.get("promotion_type") == "No Promotion"
                ):
                    q_raw = float(s.get("estimated_7d_demand", s["estimated_daily_demand"] * horizon_days))
                    q_ful = min(q_raw, stock_cap)
                    baseline_profit = (float(s["candidate_price"]) - cost_price) * q_ful
                    break

        evaluated: List[Dict[str, Any]] = []
        for s in raw_scenarios:
            p = float(s["candidate_price"])
            promo_type = s.get("promotion_type", "No Promotion")
            disc_pct = float(s.get("discount_pct", 0.0))
            est_daily = float(s["estimated_daily_demand"])
            raw_horizon_q = round(est_daily * horizon_days, 2)
            fulfilled_q = round(min(raw_horizon_q, stock_cap), 2)
            inventory_capped = raw_horizon_q > stock_cap

            est_revenue = round(p * fulfilled_q, 2)
            est_gross_profit = round((p - cost_price) * fulfilled_q, 2)
            profit_vs_current = (
                round(est_gross_profit - baseline_profit, 2)
                if baseline_profit is not None
                else None
            )

            feas = ScenarioEvaluator.check_scenario_feasibility(
                candidate_price=p,
                discount_pct=disc_pct,
                cost_price=cost_price,
                mrp=mrp,
                max_discount_pct=max_discount_pct,
                min_margin_pct=min_margin_pct,
                max_price_change_pct=max_price_change_pct,
                current_price=current_price,
                available_stock=available_stock,
                promotion_type=promo_type,
            )

            evaluated.append({
                **s,
                "estimated_7d_demand": raw_horizon_q,
                "raw_predicted_demand": raw_horizon_q,
                "fulfilled_demand": fulfilled_q,
                "inventory_capped": inventory_capped,
                "uncertainty_low_7d": round(float(s.get("uncertainty_low_daily", est_daily)) * horizon_days, 2),
                "uncertainty_high_7d": round(float(s.get("uncertainty_high_daily", est_daily)) * horizon_days, 2),
                "estimated_7d_revenue": est_revenue,
                "estimated_7d_gross_profit": est_gross_profit,
                "profit_margin_pct": feas["margin_pct"],
                "profit_vs_current": profit_vs_current,
                "is_feasible": feas["is_feasible"],
                "constraint_notes": feas["reasons"],
                "violated_rules": feas["violated_rules"],
            })

        return evaluated

    @staticmethod
    def evaluate_product_scenarios(
        shop_id: int,
        product_id: int,
        sales_records: List[Any],
        constraint_input: ConstraintInput,
        num_steps: int = 7,
        horizon_days: int = 7,
        preferred_model: Optional[str] = None,
        prior_daily_demand: float = 1.0,
        prior_price: float = 0.0,
        prior_source: str = "conservative cold-start baseline",
        include_current_baseline: bool = True,
        include_infeasible_audit: bool = False,
    ) -> Dict[str, Any]:
        """
        End-to-end scenario evaluation & feasible scenario filtering combining Module 5
        ConstraintEngine, Module 4 PriceResponseEstimator (with Statistical Fallback),
        inventory caps, gross profit computation, and optional out-of-range audit candidates.
        """
        eval_result = ConstraintEngine.evaluate(constraint_input)
        curr_p = constraint_input.current_price if constraint_input.current_price and constraint_input.current_price > 0 else constraint_input.mrp

        if not eval_result.is_valid:
            return {
                "constraints_valid": False,
                "conflict_reasons": eval_result.conflict_reasons,
                "min_allowed_price": eval_result.min_allowed_price or constraint_input.cost_price,
                "max_allowed_price": eval_result.max_allowed_price or constraint_input.mrp,
                "selected_model": preferred_model or "None",
                "is_fallback": False,
                "warnings": eval_result.conflict_reasons,
                "scenarios": [],
                "feasible_scenarios": [],
                "infeasible_scenarios": [],
                "filter_summary": {
                    "total_evaluated": 0,
                    "feasible_count": 0,
                    "rejected_count": 0,
                    "rejection_breakdown": {},
                },
            }

        min_p = eval_result.min_allowed_price
        max_p = eval_result.max_allowed_price

        audit_prices: List[float] = []
        if include_current_baseline and curr_p and curr_p > 0:
            audit_prices.append(round(float(curr_p), 2))
        if include_infeasible_audit and constraint_input.mrp > constraint_input.cost_price:
            span = np.linspace(constraint_input.cost_price, constraint_input.mrp, 5)
            audit_prices.extend([round(float(p), 2) for p in span])

        grid_res = PriceResponseEstimator.estimate_price_promotion_grid(
            shop_id=shop_id,
            product_id=product_id,
            sales_records=sales_records,
            min_price=min_p,
            max_price=max_p,
            mrp=constraint_input.mrp,
            current_price=curr_p,
            num_steps=num_steps,
            preferred_model=preferred_model,
            prior_daily_demand=prior_daily_demand,
            prior_price=prior_price,
            prior_source=prior_source,
            extra_prices=audit_prices or None,
        )

        evaluated = ScenarioEvaluator.enrich_grid_scenarios(
            raw_scenarios=grid_res["scenarios"],
            cost_price=constraint_input.cost_price,
            mrp=constraint_input.mrp,
            max_discount_pct=constraint_input.max_discount_pct,
            min_margin_pct=constraint_input.min_margin_pct,
            max_price_change_pct=constraint_input.max_price_change_pct,
            current_price=constraint_input.current_price,
            available_stock=constraint_input.available_stock,
            horizon_days=horizon_days,
        )

        filtered = ScenarioEvaluator.filter_feasible_scenarios(evaluated)

        return {
            "constraints_valid": True,
            "conflict_reasons": [],
            "min_allowed_price": min_p,
            "max_allowed_price": max_p,
            "selected_model": grid_res["selected_model"],
            "is_fallback": grid_res.get("is_fallback", False),
            "fallback_method": grid_res.get("fallback_method"),
            "fallback_reason": grid_res.get("fallback_reason"),
            "warnings": grid_res.get("warnings", []),
            "scenarios": evaluated,
            "feasible_scenarios": filtered["feasible"],
            "infeasible_scenarios": filtered["rejected"],
            "filter_summary": filtered["summary"],
        }
