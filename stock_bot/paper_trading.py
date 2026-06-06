from stock_db.database import SessionLocal
from stock_db.models import Trade
from datetime import datetime

class PaperTradingEngine:
    def __init__(self, initial_capital=100000000):
        self.capital = initial_capital
        
    def execute_trade(self, symbol: str, side: str, price: float, quantity: float):
        """
        Simulate a trade execution with commission and tax for IDX.
        """
        commission = 0.0015 # 0.15% Buy/Sell commission
        tax = 0.001 # 0.1% Final tax on selling
        
        trade_value = price * quantity
        cost = trade_value * commission
        
        if side == "SELL":
            cost += (trade_value * tax)
            self.capital += (trade_value - cost)
        elif side == "BUY":
            self.capital -= (trade_value + cost)
            
        db = SessionLocal()
        # Assume stock_id = 1 for mock
        trade = Trade(
            stock_id=1, 
            side=side,
            price=price,
            quantity=quantity,
            timestamp=datetime.utcnow(),
            status="OPEN" if side == "BUY" else "CLOSED"
        )
        db.add(trade)
        db.commit()
        db.close()
        
        return {
            "status": "success",
            "executed_price": price,
            "quantity": quantity,
            "total_cost": cost,
            "remaining_capital": self.capital
        }
