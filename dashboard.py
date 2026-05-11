import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import time
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from datetime import datetime
import warnings
warnings.filterwarnings("ignore", category=UserWarning, module="matplotlib")

class IBApp(EWrapper, EClient):

    def __init__(self):
        EClient.__init__(self, self)
        self.connected = False
        self.historical_data = {}

    def error(self, reqId, errorCode, errorString):
        print(f"Error {reqId} {errorCode}: {errorString}")

    def historicalData(self, reqId, bar):
        if reqId not in self.historicalData:
            self.historical_data[reqId] = []
        self.historical_data[reqId].append({
            'date': bar.date,
            'open': bar.open,
            'high': bar.high,
            'low': bar.low,
            'close': bar.close,
            'volume': bar.volume
        })

    def historicalDataEnd(self, reqId, start, end):
        print(f"Historical data has been received for reqId {reqId}")

class ImpliedVolatilityDashboard:

    def __init__(self, root):

        self.root = root

        self.root.title("Implied Volatility Trading Dashboard")
        self.root.geometry("1400x1200") # window size

        self.option_data = None
        self.volatility_data = None
        self.current_implied_vol = None

        self.ib_app = IBApp() # handle requests to server
        self.connected = False

        self.vol_annualization = 252 # scaling of implied volatility

        self.setup_ui() # buttons, charts, etc

    def create_equity_contract(self, symbol):
        contract = Contract()
        contract.symbol = symbol.upper()
        contract.secType = "STK"
        contract.exchange = "SMART"
        contract.currency = "USD"
        return contract