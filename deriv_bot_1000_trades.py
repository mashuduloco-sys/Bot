"""
Deriv Trading Bot - 1000 Trades Close at Profit
This bot takes 1000 trades on any market and closes each trade at the first profit
"""

import websocket
import json
import time
import sys
from datetime import datetime

# ===================== CONFIGURATION =====================
APP_ID = "1089"                    # Your Deriv App ID
TOKEN = "wY1XwlpIIhFz8P5"         # Your Deriv API Token

# TRADE SETTINGS
SYMBOL = "CRASH300"               # Market symbol (CRASH300, EURUSD, etc.)
STAKE = 0.35                      # Stake per trade in USD
MAX_TRADES = 1000                 # Total number of trades to open
PROFIT_TARGET = 0.01              # Close trade at any profit > 0
CHECK_INTERVAL = 0.3              # Seconds between profit checks

# CONTRACT SETTINGS
CONTRACT_TYPE = "MULTUP"          # Contract type (MULTUP, MULTDOWN, etc.)
CURRENCY = "USD"                  # Currency
MULTIPLIER = 20                   # Multiplier for contract
BASIS = "stake"                   # Basis type

# ===================== GLOBAL VARIABLES =====================
trades_opened = 0
trades_closed = 0
total_profit = 0.0
active_contracts = {}
ws = None

# ===================== HELPER FUNCTIONS =====================

def log(message):
    """Print timestamped log message"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {message}")

def send_request(request_dict):
    """Send WebSocket request and receive response"""
    try:
        ws.send(json.dumps(request_dict))
        response = ws.recv()
        return json.loads(response)
    except Exception as e:
        log(f"ERROR in send_request: {e}")
        return None

def authorize():
    """Authorize with Deriv API"""
    log("Authorizing with Deriv API...")
    response = send_request({"authorize": TOKEN})
    
    if response and "authorize" in response:
        log("✓ Successfully authorized")
        return True
    else:
        log("✗ Authorization failed")
        return False

def open_trade():
    """Open a single trade"""
    global trades_opened
    
    request = {
        "buy": 1,
        "price": STAKE,
        "parameters": {
            "amount": STAKE,
            "basis": BASIS,
            "contract_type": CONTRACT_TYPE,
            "currency": CURRENCY,
            "symbol": SYMBOL,
            "multiplier": MULTIPLIER
        }
    }
    
    response = send_request(request)
    
    if response and "buy" in response:
        contract_id = response["buy"]["contract_id"]
        purchase_price = response["buy"]["buy_price"]
        trades_opened += 1
        
        active_contracts[contract_id] = {
            "purchase_price": purchase_price,
            "opened_at": datetime.now()
        }
        
        log(f"✓ Trade #{trades_opened} opened | Contract ID: {contract_id} | Price: {purchase_price}")
        return contract_id
    else:
        log("✗ Failed to open trade")
        return None

def check_profit(contract_id):
    """Check profit for a specific contract"""
    request = {
        "proposal_open_contract": 1,
        "contract_id": contract_id
    }
    
    response = send_request(request)
    
    if response and "proposal_open_contract" in response:
        contract_data = response["proposal_open_contract"]
        profit = contract_data.get("profit", 0)
        return profit, contract_data
    else:
        return None, None

def close_trade(contract_id):
    """Close a specific trade"""
    global trades_closed, total_profit
    
    request = {
        "sell": contract_id,
        "price": 0
    }
    
    response = send_request(request)
    
    if response and "sell" in response:
        sell_price = response["sell"]["sell_price"]
        profit, _ = check_profit(contract_id)
        
        trades_closed += 1
        if profit:
            total_profit += profit
        
        log(f"✓ Trade #{trades_closed} CLOSED | Contract ID: {contract_id} | Profit: {profit} USD | Sell Price: {sell_price}")
        
        # Remove from active contracts
        if contract_id in active_contracts:
            del active_contracts[contract_id]
        
        return True
    else:
        log(f"✗ Failed to close trade {contract_id}")
        return False

def monitor_and_close_trades():
    """Monitor all active trades and close at profit"""
    while len(active_contracts) > 0:
        contracts_to_remove = []
        
        for contract_id in list(active_contracts.keys()):
            profit, contract_data = check_profit(contract_id)
            
            if profit is not None:
                # Close trade if profit is positive
                if profit > PROFIT_TARGET:
                    close_trade(contract_id)
                    contracts_to_remove.append(contract_id)
                # Also close if the contract is finished
                elif contract_data.get("status") == "sold":
                    log(f"Trade {contract_id} already closed by contract")
                    trades_closed += 1
                    if contract_id in active_contracts:
                        del active_contracts[contract_id]
                    contracts_to_remove.append(contract_id)
        
        # Remove closed contracts
        for contract_id in contracts_to_remove:
            if contract_id in active_contracts:
                del active_contracts[contract_id]
        
        if len(active_contracts) > 0:
            time.sleep(CHECK_INTERVAL)
    
    log("All trades have been closed")

def print_statistics():
    """Print bot statistics"""
    print("\n" + "="*60)
    print("TRADING BOT STATISTICS")
    print("="*60)
    print(f"Total Trades Opened:    {trades_opened}")
    print(f"Total Trades Closed:    {trades_closed}")
    print(f"Total Profit:           {total_profit:.2f} USD")
    print(f"Average Profit/Trade:   {total_profit/trades_closed:.2f} USD" if trades_closed > 0 else "N/A")
    print(f"Active Trades:          {len(active_contracts)}")
    print("="*60 + "\n")

# ===================== MAIN EXECUTION =====================

def main():
    """Main bot execution"""
    global ws
    
    try:
        log("Starting Deriv Trading Bot...")
        log(f"Configuration: Market={SYMBOL}, Stake={STAKE}, Max Trades={MAX_TRADES}")
        
        # Connect to WebSocket
        log("Connecting to Deriv WebSocket...")
        ws = websocket.create_connection(
            f"wss://ws.derivws.com/websockets/v3?app_id={APP_ID}"
        )
        log("✓ WebSocket connected")
        
        # Authorize
        if not authorize():
            return
        
        # Open trades
        log(f"\nStarting to open {MAX_TRADES} trades...")
        for i in range(MAX_TRADES):
            contract_id = open_trade()
            
            if contract_id is None:
                log(f"Failed to open trade #{i+1}. Retrying...")
                time.sleep(1)
                continue
            
            # Small delay between trades
            time.sleep(0.1)
            
            # Print progress every 100 trades
            if (i + 1) % 100 == 0:
                log(f"Progress: {i + 1}/{MAX_TRADES} trades opened")
        
        log(f"\n✓ All {trades_opened} trades have been opened!")
        log("Now monitoring trades for profit and closing...")
        
        # Monitor and close trades
        monitor_and_close_trades()
        
        # Print final statistics
        print_statistics()
        
        log("✓ Bot completed successfully!")
        
    except Exception as e:
        log(f"FATAL ERROR: {e}")
        sys.exit(1)
    
    finally:
        if ws:
            ws.close()
            log("WebSocket closed")

if __name__ == "__main__":
    main()
