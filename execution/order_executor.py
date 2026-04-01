from __future__ import annotations
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))


from config import settings
from logger.trade_logger import get_logger, log_trade, log_signal
from risk.risk_manager import RiskManager
from strategy.signals import SignalResult

log = get_logger("order_executor")


class OrderExecutor:

    def __init__(self, risk_manager: RiskManager):
        self.risk  = risk_manager
        self._mode = settings.BOT_MODE
        self._client = None

        if self._mode == "DEMO":
            try:
                from broker.simplefx_client import get_client
                self._client = get_client()
                log.info("OrderExecutor: DEMO rejimi — SimpleFX client yükləndi")
            except Exception as e:
                log.error(f"OrderExecutor: SimpleFX client yüklənmədi: {e}")
                log.warning("SIGNAL_ONLY rejiminə keçildi")
                self._mode = "SIGNAL_ONLY"
        else:
            log.info("OrderExecutor: SIGNAL_ONLY rejimi — sifariş verilməyəcək")

    def execute(self, signal: SignalResult) -> bool:
        if not signal.is_valid():
            log.debug(f"[{signal.symbol}] Etibarsız siqnal — keçildi: {signal.block_reason}")
            return False

        can_trade, risk_msg = self.risk.can_trade(signal.symbol)
        if not can_trade:
            log.info(f"[{signal.symbol}] Risk bloku: {risk_msg}")
            return False

        valid, val_msg = self.risk.validate_signal(
            symbol    = signal.symbol,
            direction = signal.direction,
            entry     = signal.entry_price,
            sl        = signal.stop_loss,
            tp        = signal.take_profit,
        )
        if not valid:
            log.warning(f"[{signal.symbol}] Doğrulama uğursuz: {val_msg}")
            return False

        log.info(
            f"[{signal.symbol}] ✅ Siqnal: {signal.direction} | "
            f"Giriş={signal.entry_price:.5f} | "
            f"SL={signal.stop_loss:.5f} | "
            f"TP={signal.take_profit:.5f} | "
            f"ATR={signal.atr:.5f} | "
            f"Lot={signal.lot_size}"
        )
        log.info(f"[{signal.symbol}] Səbəblər: {signal.reason_str()}")

        if self._mode == "SIGNAL_ONLY":
            return self._handle_signal_only(signal)
        elif self._mode == "DEMO":
            return self._handle_demo(signal)
        else:
            log.error(f"Naməlum BOT_MODE: {self._mode}")
            return False

    def _handle_signal_only(self, signal: SignalResult) -> bool:
        log_signal(
            symbol      = signal.symbol,
            asset_class = signal.asset_class,
            direction   = signal.direction,
            entry_price = signal.entry_price,
            stop_loss   = signal.stop_loss,
            take_profit = signal.take_profit,
            atr         = signal.atr,
            lot_size    = signal.lot_size,
            reason      = signal.reason_str(),
            pip_size    = signal.pip_size,
        )
        self.risk.record_trade(signal.symbol)
        log.info(f"[{signal.symbol}] 📋 Siqnal CSV-ə yazıldı (SIGNAL_ONLY)")
        return True

    def _handle_demo(self, signal: SignalResult) -> bool:
        if self._client is None:
            log.error(f"[{signal.symbol}] DEMO rejimi amma broker client yoxdur")
            return False

        order_response = self._client.place_market_order(
            symbol      = signal.symbol,
            direction   = signal.direction,
            lot_size    = signal.lot_size,
            stop_loss   = signal.stop_loss,
            take_profit = signal.take_profit,
            comment     = f"Bot-{signal.direction}-{signal.symbol}",
        )

        if order_response:
            order_id = (
                order_response.get("orderId")
                or order_response.get("id")
                or order_response.get("OrderId")
                or "placed"
            )
            log_trade(
                symbol      = signal.symbol,
                asset_class = signal.asset_class,
                direction   = signal.direction,
                entry_price = signal.entry_price,
                stop_loss   = signal.stop_loss,
                take_profit = signal.take_profit,
                atr         = signal.atr,
                lot_size    = signal.lot_size,
                reason      = signal.reason_str(),
                order_id    = str(order_id),
                status      = "PLACED",
                pip_size    = signal.pip_size,
            )
            self.risk.record_trade(signal.symbol)
            log.info(f"[{signal.symbol}] 🟢 Sifariş verildi — ID={order_id}")
            return True
        else:
            log_trade(
                symbol      = signal.symbol,
                asset_class = signal.asset_class,
                direction   = signal.direction,
                entry_price = signal.entry_price,
                stop_loss   = signal.stop_loss,
                take_profit = signal.take_profit,
                atr         = signal.atr,
                lot_size    = signal.lot_size,
                reason      = signal.reason_str(),
                order_id    = "",
                status      = "ERROR",
                pip_size    = signal.pip_size,
            )
            log.error(f"[{signal.symbol}] 🔴 Sifariş uğursuz — ERROR olaraq yazıldı")
            return False