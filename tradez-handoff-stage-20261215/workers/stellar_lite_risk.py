"""Offline risk decisions with explicit broker-neutral USD inputs."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_FLOOR
from zoneinfo import ZoneInfo

from tick_execution import instant

D = Decimal
ZERO = D("0")
CENT = D("0.01")


def usd(value):
    amount = D(str(value))
    if not amount.is_finite():
        raise ValueError("non-finite amount")
    return amount


@dataclass(frozen=True)
class Exposure:
    notional: Decimal
    floating_pnl: Decimal
    remaining_to_stress_stop: Decimal
    planned_all_in_stop_risk: Decimal
    firm_stop_risk_ex_fees: Decimal
    firm_adverse_pnl_ex_fees: Decimal
    stop_attached: bool = True

    def __post_init__(self):
        if self.notional <= 0 or min(self.remaining_to_stress_stop,
                self.planned_all_in_stop_risk, self.firm_stop_risk_ex_fees,
                self.firm_adverse_pnl_ex_fees) < 0:
            raise ValueError("invalid exposure")

    @property
    def aggregate_risk(self):
        return max(self.planned_all_in_stop_risk,
                   max(ZERO, -self.floating_pnl) + self.remaining_to_stress_stop)

    @property
    def firm_risk_proxy(self):
        return max(self.firm_stop_risk_ex_fees, self.firm_adverse_pnl_ex_fees)


@dataclass(frozen=True)
class Order:
    notional_per_lot: Decimal
    all_in_stop_loss_per_lot: Decimal
    stop_attached: bool
    min_lots: Decimal = D("0.01")
    lot_step: Decimal = D("0.01")
    requested_lots: Decimal | None = None


class StellarLiteRisk:
    def __init__(self, profile, stage="phase1", qualifying_days_required=None):
        if profile["mode"] != "offline_only" or profile["live_trading"] or profile["broker_access"]:
            raise ValueError("this policy accepts offline profiles only")
        if stage not in {"phase1", "phase2", "funded", "reclassified"}:
            raise ValueError("unknown account stage")
        self.profile = profile
        self.initial = self.amount("initial_balance_usd")
        hard_notional = self.amount("max_gross_notional_usd")
        notional_buffer = usd(profile.get("gross_notional_entry_buffer_usd", 0))
        if not ZERO <= notional_buffer < hard_notional:
            raise ValueError("notional sizing buffer must be smaller than the hard cap")
        self.notional_entry_cap = hard_notional - notional_buffer
        self.stage = stage
        self.zone = ZoneInfo(profile["server_clock_proxy"])
        self.days_required = (profile["qualifying_days_assumption"] if qualifying_days_required is None
                              else qualifying_days_required)
        if type(self.days_required) is not int or self.days_required < 0:
            raise ValueError("invalid qualifying day minimum")
        self.target = (usd(profile["phase_targets_usd"][stage])
                       if stage in profile["phase_targets_usd"] else None)
        self.firm_cap = {"funded": self.amount("firm_funded_aggregate_risk_usd"),
                         "reclassified": self.amount("firm_reclassified_aggregate_risk_usd")}.get(stage)
        self.open_cap = self.amount("internal_reclassified_aggregate_risk_usd" if stage == "reclassified"
                                    else "internal_aggregate_risk_usd")
        if self.firm_cap is not None and self.open_cap >= self.firm_cap:
            raise ValueError("internal aggregate cap needs firm headroom")
        self.day = self.time = self.day_open_balance = None
        self.balance = self.initial
        self.positions = self.pending = ()
        self.daily_lock = self.total_lock = self.phase_lock = self.firm_loss_lock = False

    def amount(self, key):
        return usd(self.profile[key])

    def observe(self, timestamp, balance, positions=(), pending=(), qualifying_days=0):
        time = instant(timestamp)
        if self.time is not None and time < self.time:
            raise ValueError("out-of-order account event")
        balance = usd(balance)
        positions, pending = tuple(positions), tuple(pending)
        if any(p.floating_pnl for p in pending):
            raise ValueError("unfilled orders cannot have floating P&L")
        day = time.astimezone(self.zone).date()
        if day != self.day:
            if self.time is not None and (self.positions or self.pending):
                local = time.astimezone(self.zone)
                if (day - self.day).days != 1 or any((local.hour, local.minute, local.second, local.microsecond)):
                    raise ValueError("overnight exposure requires an explicit server-midnight snapshot")
            self.day = day
            self.day_open_balance = balance if self.time is None else self.balance
            self.daily_lock = False
        self.time, self.balance = time, balance
        self.positions, self.pending = positions, pending
        floating = sum((p.floating_pnl for p in positions), ZERO)
        self.equity = balance + floating
        self.daily_loss = self.day_open_balance - self.equity
        self.total_loss = self.initial - min(self.balance, self.equity)
        self.remaining_open_loss = sum((p.remaining_to_stress_stop for p in positions), ZERO)
        self.remaining_open_loss += sum((p.planned_all_in_stop_risk for p in pending), ZERO)
        self.open_risk = sum((p.aggregate_risk for p in positions + pending), ZERO)
        self.notional = sum((p.notional for p in positions + pending), ZERO)
        self.firm_proxy = sum((p.firm_risk_proxy for p in positions), ZERO)
        self.drawdown_brake = self.initial - self.equity >= self.amount("drawdown_brake_usd")
        remaining_target = None if self.target is None else self.target - (balance - self.initial)
        self.finish_brake = remaining_target is not None and remaining_target <= self.amount("finish_line_distance_usd")
        self.phase_lock |= remaining_target is not None and remaining_target <= 0 and qualifying_days >= self.days_required
        self.internal_breaches = []
        self.firm_breaches = []
        self.funded_risk_proxy_flags = []
        if self.daily_loss >= self.amount("internal_daily_loss_usd"):
            self.internal_breaches.append("daily_loss")
            self.daily_lock = True
        if self.total_loss >= self.amount("internal_total_loss_usd"):
            self.internal_breaches.append("total_loss")
            self.total_lock = True
        if self.open_risk > self.open_cap:
            self.internal_breaches.append("aggregate_risk")
        if self.notional > self.amount("max_gross_notional_usd"):
            self.internal_breaches.append("gross_notional")
        if len(positions + pending) > self.profile["max_open_and_pending_positions"]:
            self.internal_breaches.append("position_count")
        if any(not p.stop_attached for p in positions + pending):
            self.internal_breaches.append("missing_stop")
            if self.firm_cap is not None and any(not p.stop_attached for p in positions):
                self.funded_risk_proxy_flags.append("missing_stop")
        if self.daily_loss >= self.amount("firm_daily_loss_usd"):
            self.firm_breaches.append("daily_loss")
        if self.total_loss >= self.amount("firm_total_loss_usd"):
            self.firm_breaches.append("total_loss")
        self.firm_loss_lock |= bool(self.firm_breaches)
        if self.firm_cap is not None and self.firm_proxy > self.firm_cap:
            self.funded_risk_proxy_flags.append("aggregate_risk")
        return {
            "timestamp_utc": time.isoformat(), "server_day": day.isoformat(),
            "equity_usd": str(self.equity), "daily_loss_usd": str(self.daily_loss),
            "total_loss_usd": str(self.total_loss), "internal_aggregate_risk_usd": str(self.open_risk),
            "gross_notional_usd": str(self.notional),
            "funded_risk_proxy_usd": str(self.firm_proxy) if self.firm_cap is not None else None,
            "drawdown_brake": self.drawdown_brake, "finish_line_brake": self.finish_brake,
            "phase_entry_lock": self.phase_lock,
            "cancel_pending_entries": bool(pending and (
                self.phase_lock or self.daily_lock or self.total_lock or self.firm_loss_lock
                or self.internal_breaches or self.funded_risk_proxy_flags)),
            "reduce_or_close_exposure_requested": bool(positions and (
                self.daily_lock or self.total_lock or self.firm_loss_lock
                or self.internal_breaches or self.funded_risk_proxy_flags)),
            "internal_breaches": self.internal_breaches,
            "firm_loss_limit_breaches": self.firm_breaches,
            "funded_risk_proxy_flags": self.funded_risk_proxy_flags,
        }

    def pre_order(self, order):
        if self.time is None:
            raise ValueError("observe the account before sizing")
        reason = next((label for condition, label in (
            (self.firm_loss_lock, "firm_loss_lock"),
            (self.total_lock, "total_loss_lock"),
            (self.daily_lock, "daily_loss_lock"),
            (self.phase_lock, "phase_target_lock"),
            (self.internal_breaches or self.funded_risk_proxy_flags, "existing_exposure_violation"),
            (not order.stop_attached, "missing_stop"),
            (len(self.positions + self.pending) >= self.profile["max_open_and_pending_positions"], "position_count"),
        ) if condition), None)
        if reason:
            return {"decision": "REJECT", "reason": reason}
        if min(order.notional_per_lot, order.all_in_stop_loss_per_lot, order.min_lots, order.lot_step) <= 0:
            raise ValueError("invalid lot specification or stop cost")
        if order.requested_lots is not None and order.requested_lots <= 0:
            raise ValueError("invalid requested lots")
        trade_limit = self.amount("max_trade_risk_usd")
        if self.drawdown_brake or self.finish_brake:
            trade_limit = min(trade_limit, self.amount("braked_trade_risk_usd"))
        loss_budget = {
            "trade_cap": trade_limit,
            "daily": self.amount("internal_daily_loss_usd") - max(ZERO, self.daily_loss)
                     - self.remaining_open_loss - CENT,
            "total": min(self.amount("internal_total_loss_usd"), self.amount("internal_total_loss_usd")
                         - self.total_loss) - self.remaining_open_loss - CENT,
            "aggregate": self.open_cap - self.open_risk,
        }
        max_by_notional = (self.notional_entry_cap - self.notional) / order.notional_per_lot
        raw_lots = min(min(loss_budget.values()) / order.all_in_stop_loss_per_lot, max_by_notional)
        if order.requested_lots is not None:
            raw_lots = min(raw_lots, order.requested_lots)
        lots = max(ZERO, (raw_lots / order.lot_step).to_integral_value(rounding=ROUND_FLOOR) * order.lot_step)
        result = {"risk_budgets_usd": {key: str(value) for key, value in loss_budget.items()},
                  "trade_risk_cap_usd": str(trade_limit), "max_lots_by_notional": str(max_by_notional),
                  "gross_notional_entry_cap_usd": str(self.notional_entry_cap)}
        if lots < order.min_lots:
            return dict(result, decision="REJECT", reason="minimum_lot_exceeds_headroom")
        return dict(result, decision="ALLOW", lots=str(lots),
                    stressed_stop_loss_usd=str(lots * order.all_in_stop_loss_per_lot),
                    gross_notional_usd=str(lots * order.notional_per_lot))
