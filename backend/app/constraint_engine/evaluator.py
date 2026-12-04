from typing import List
from app.schemas.constraint import ConstraintInput, ConstraintEvaluationResponse, ConstraintCheckItem

class ConstraintEngine:
    """
    Module 5 — Business Constraint Management Engine.
    Enforces retailer-defined pricing and inventory constraints:
    1. Selling Price >= Cost Price (C)
    2. Selling Price <= MRP (M)
    3. Selling Price >= MRP * (1 - D_max / 100)
    4. Selling Price >= Cost Price / (1 - R_min / 100)
    5. Maximum permitted price change (%) from current price (when specified)
    6. Available inventory awareness
    """

    @staticmethod
    def evaluate(inputs: ConstraintInput) -> ConstraintEvaluationResponse:
        cost = inputs.cost_price
        mrp = inputs.mrp
        max_disc = inputs.max_discount_pct
        min_margin = inputs.min_margin_pct
        max_chg = inputs.max_price_change_pct
        curr_price = inputs.current_price
        stock = inputs.available_stock

        conflict_reasons: List[str] = []
        checks: List[ConstraintCheckItem] = []

        # 1. Base validation
        if cost <= 0:
            conflict_reasons.append("Cost price must be greater than 0.")
        if mrp <= 0:
            conflict_reasons.append("MRP must be greater than 0.")
        if cost > mrp:
            conflict_reasons.append(f"Cost price (₹{cost:.2f}) cannot exceed MRP (₹{mrp:.2f}).")

        # 2. Core lower bounds
        bound_cost = cost
        bound_disc = mrp * (1.0 - (max_disc / 100.0))

        if min_margin >= 100.0:
            conflict_reasons.append("Minimum margin percentage must be less than 100%.")
            bound_margin = float("inf")
        else:
            bound_margin = cost / (1.0 - (min_margin / 100.0))

        base_min_price = max(bound_cost, bound_disc, bound_margin)
        base_max_price = mrp

        # 3. Optional maximum permitted price change bounds
        lower_bounds = [bound_cost, bound_disc, bound_margin]
        upper_bounds = [mrp]
        bound_chg_low = None
        bound_chg_high = None

        if max_chg is not None and curr_price is not None and curr_price > 0:
            bound_chg_low = curr_price * (1.0 - (max_chg / 100.0))
            bound_chg_high = curr_price * (1.0 + (max_chg / 100.0))
            lower_bounds.append(bound_chg_low)
            upper_bounds.append(bound_chg_high)

        min_allowed_price = max(lower_bounds)
        max_allowed_price = min(upper_bounds)

        # 4. Checklist items
        checks.append(ConstraintCheckItem(
            label="Above cost price",
            passed=min_allowed_price >= cost - 0.001,
            detail=f"Min feasible price (₹{min_allowed_price:.2f}) >= Cost (₹{cost:.2f})"
        ))

        checks.append(ConstraintCheckItem(
            label="Below MRP",
            passed=min_allowed_price <= mrp + 0.001 and max_allowed_price <= mrp + 0.001,
            detail=f"Feasible ceiling (₹{max_allowed_price:.2f}) <= MRP (₹{mrp:.2f})"
        ))

        eff_disc = ((mrp - min_allowed_price) / mrp * 100.0) if mrp > 0 else 0.0
        checks.append(ConstraintCheckItem(
            label="Discount limit respected",
            passed=eff_disc <= max_disc + 0.01 if mrp > 0 else False,
            detail=f"Max discount at min price is {max(0.0, eff_disc):.1f}% (Allowed: {max_disc:.1f}%)"
        ))

        margin_at_min = ((min_allowed_price - cost) / min_allowed_price * 100.0) if min_allowed_price > 0 else 0.0
        checks.append(ConstraintCheckItem(
            label="Margin requirement respected",
            passed=margin_at_min >= min_margin - 0.01,
            detail=f"Margin at min price is {margin_at_min:.1f}% (Min required: {min_margin:.1f}%)"
        ))

        if max_chg is not None and curr_price is not None and curr_price > 0:
            chg_within = (min_allowed_price <= max_allowed_price) and (
                bound_chg_low - 0.001 <= min_allowed_price and max_allowed_price <= bound_chg_high + 0.001
            )
            checks.append(ConstraintCheckItem(
                label="Max price change respected",
                passed=chg_within,
                detail=f"Allowed ±{max_chg:.1f}% around ₹{curr_price:.2f} (₹{bound_chg_low:.2f} – ₹{bound_chg_high:.2f})"
            ))

        checks.append(ConstraintCheckItem(
            label="Inventory cap configured",
            passed=stock > 0,
            detail=f"{stock} units available in stock" if stock > 0 else "0 units in stock (fulfilled demand capped at 0)"
        ))

        # 5. Feasibility check
        if min_allowed_price > max_allowed_price:
            if bound_margin > mrp:
                conflict_reasons.append(
                    f"Minimum required price for {min_margin:.1f}% margin is ₹{bound_margin:.2f}, which exceeds MRP of ₹{mrp:.2f}."
                )
            if bound_chg_high is not None and base_min_price > bound_chg_high:
                conflict_reasons.append(
                    f"Minimum business floor (₹{base_min_price:.2f}) exceeds max +{max_chg:.1f}% price change ceiling (₹{bound_chg_high:.2f} from current ₹{curr_price:.2f})."
                )
            if bound_chg_low is not None and bound_chg_low > mrp:
                conflict_reasons.append(
                    f"Max -{max_chg:.1f}% price change floor (₹{bound_chg_low:.2f}) exceeds MRP (₹{mrp:.2f})."
                )
            if not conflict_reasons:
                conflict_reasons.append(
                    f"Effective minimum price (₹{min_allowed_price:.2f}) exceeds maximum allowed price (₹{max_allowed_price:.2f})."
                )

            return ConstraintEvaluationResponse(
                is_valid=False,
                min_allowed_price=round(min_allowed_price, 2),
                max_allowed_price=round(max_allowed_price, 2),
                base_min_price=round(base_min_price, 2),
                base_max_price=round(base_max_price, 2),
                status_title="NO VALID PRICE RANGE",
                status_description="Your selected constraints conflict. Please modify your constraints.",
                checks=checks,
                conflict_reasons=conflict_reasons
            )

        if conflict_reasons:
            return ConstraintEvaluationResponse(
                is_valid=False,
                min_allowed_price=None,
                max_allowed_price=None,
                base_min_price=round(base_min_price, 2),
                base_max_price=round(base_max_price, 2),
                status_title="NO VALID PRICE RANGE",
                status_description="Invalid constraint inputs detected.",
                checks=checks,
                conflict_reasons=conflict_reasons
            )

        return ConstraintEvaluationResponse(
            is_valid=True,
            min_allowed_price=round(min_allowed_price, 2),
            max_allowed_price=round(max_allowed_price, 2),
            base_min_price=round(base_min_price, 2),
            base_max_price=round(base_max_price, 2),
            status_title="VALID PRICE RANGE",
            status_description="Based on your constraints.",
            checks=checks,
            conflict_reasons=[]
        )
