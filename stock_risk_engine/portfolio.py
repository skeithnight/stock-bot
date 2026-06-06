class PortfolioEngine:
    def __init__(self):
        self.MAX_OPEN_POSITIONS = 5
        self.MAX_POSITION_SIZE = 0.10 # 10%
        self.MAX_SECTOR_EXPOSURE = 0.30 # 30%
        
    def check_constraints(self, current_portfolio: dict, new_trade: dict) -> bool:
        """
        current_portfolio:
        {
            "total_value": 100000000,
            "positions": [
                {"symbol": "BBCA", "sector": "IDXFINANCE", "value": 10000000},
                ...
            ]
        }
        """
        # Check Max Open Positions
        if len(current_portfolio.get("positions", [])) >= self.MAX_OPEN_POSITIONS:
            return False
            
        total_value = current_portfolio.get("total_value", 1)
        new_trade_value = new_trade.get("value", 0)
        new_trade_sector = new_trade.get("sector", "")
        
        # Check Max Position Size
        if (new_trade_value / total_value) > self.MAX_POSITION_SIZE:
            return False
            
        # Check Sector Exposure
        current_sector_value = sum(
            p["value"] for p in current_portfolio.get("positions", []) 
            if p["sector"] == new_trade_sector
        )
        if ((current_sector_value + new_trade_value) / total_value) > self.MAX_SECTOR_EXPOSURE:
            return False
            
        return True

    def calculate_position_size(self, total_capital: float, kelly_fraction: float, risk_factor: float = 0.5) -> float:
        """
        Calculates absolute position size using half-Kelly or risk factor adjusted Kelly.
        Caps at MAX_POSITION_SIZE.
        """
        adjusted_fraction = kelly_fraction * risk_factor
        fraction_to_use = min(adjusted_fraction, self.MAX_POSITION_SIZE)
        return total_capital * fraction_to_use
