import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import time
import pandas as pd
import numpy as np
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
    
    def setup_ui(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(5, weight=1)

        # connection frame
        conn_frame = ttk.LabelFrame(main_frame, text="Interactive Brokers Connection", padding="5")
        conn_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

        ttk.Label(conn_frame, text="Host:").grid(row=0, column=0, padx=(0, 5))
        self.host_var = tk.StringVar(value="127.0.0.1") # house data for host field
        ttk.Entry(conn_frame, textvariable=self.host_var, width=10).grid(row=0, column=1, padx=(0, 10))

        ttk.Label(conn_frame, text="Port:").grid(row=0, column=2, padx=(0, 5))
        self.port_var = tk.StringVar(value="7497")
        ttk.Entry(conn_frame, textvariable=self.port_var, width=10).grid(row=0, column=3, padx=(0, 10))

        self.connect_btn = ttk.Button(conn_frame, text="Connect", command=self.connect_ib)
        self.connect_btn.grid(row=0, column=4, padx=(0, 10))

        self.disconnect_btn = ttk.Button(conn_frame, text="Disconnect", command=self.disconnect_ib, state="disabled")
        self.disconnect_btn.grid(row=0, column=5, padx=(0, 10))

        # data query frame
        data_frame = ttk.LabelFrame(main_frame, text="Data Query", padding="5") # NOT pandas data frame, just a section for user input to query data
        data_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

        ttk.Label(data_frame, text="Symbol:").grid(row=0, column=0, padx=(0, 5))
        self.symbol_var = tk.StringVar(value="SPY") # default symbol for data query
        ttk.Entry(data_frame, textvariable=self.symbol_var, width=10).grid(row=0, column=1, padx=(0, 10))

        ttk.Label(data_frame, text="Duration:").grid(row=0, column=2, padx=(0, 5))
        self.duration_var = tk.StringVar(value="2 Y") # default duration for historical data query
        ttk.Entry(data_frame, textvariable=self.duration_var, width=10).grid(row=0, column=3, padx=(0, 10))

        self.query_btn = ttk.Button(data_frame, text="Query IV Data", command=self.query_data, state="disabled")
        self.query_btn.grid(row=0, column=4, padx=(0, 10))
       
        self.analyze_btn = ttk.Button(data_frame, text="Analyze Implied Vol", command=self.analyze_volatility, state="disabled")
        self.analyze_btn.grid(row=0, column=5, padx=(0, 10))

        # vol frame
        vol_frame = ttk.LabelFrame(main_frame, text="CurrentImplied Volatility Analysis", padding="5")
        vol_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

        ttk.Label(vol_frame, text="Current IV:").grid(row=0, column=0, padx=(0, 5))
        self.current_vol_label = ttk.Label(vol_frame, text="N/A", font=("Arial", 12, "bold"))
        self.current_vol_label.grid(row=0, column=1, padx=(0, 20))

        ttk.Label(vol_frame, text="Computation:").grid(row=0, column=2, padx=(0, 5))
        self.vol_computation_label = ttk.Label(vol_frame, text="No data", font=("Arial", 10))
        self.vol_computation_label.grid(row=0, column=3, padx=(0, 10))

        ttk.Label(vol_frame, text="Vol Range:").grid(row=0, column=4, padx=(0, 5))
        self.vol_range_label = ttk.Label(vol_frame, text="N/A", font=("Arial", 10))
        self.vol_range_label.grid(row=0, column=5)

        # regime frame
        regime_frame = ttk.LabelFrame(main_frame, text="Volatility Regime Analysis", padding="5")
        regime_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

        ttk.Label(regime_frame, text="Current Regime:").grid(row=0, column=0, padx=(0, 5))
        self.regime_label = ttk.Label(regime_frame, text="N/A", font=("Arial", 12, "bold"))
        self.regime_label.grid(row=0, column=1, padx=(0, 20))

        ttk.Label(regime_frame, text="Percentile:").grid(row=0, column=2, padx=(0, 5))
        self.percentile_label = ttk.Label(regime_frame, text="N/A", font=("Arial", 10))
        self.percentile_label.grid(row=0, column=3, padx=(0, 20))

        ttk.Label(regime_frame, text="Mean Reversion Signal:").grid(row=0, column=4, padx=(0, 5))
        self.reversion_label = ttk.Label(regime_frame, text="N/A", font=("Arial", 10))
        self.reversion_label.grid(row=0, column=5, padx=(0, 20))

        status_frame = ttk.LabelFrame(main_frame, text="Status", padding="5")
        status_frame.grid(row=4, column=0, sticky=(tk.W, tk.E), pady=(0, 10))

        self.status_text = scrolledtext.ScrolledText(status_frame, height=6, width=80)
        self.status_text.grid(row=0, column=0, sticky=(tk.W, tk.E))
        status_frame.columnconfigure(0, weight=1)

        plot_frame = ttk.LabelFrame(main_frame, text="Implied Volatility Analysis Results", padding="5")
        plot_frame.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        plot_frame.columnconfigure(0, weight=1)
        plot_frame.rowconfigure(0, weight=1)

        # ax2 diff regression, ax3 time series of implied vol and percentiles
        self.fig, (self.ax1, self.ax2, self.ax3) = plt.subplots(1, 3, figsize=(18, 6))
        self.canvas = FigureCanvasTkAgg(self.fig, plot_frame)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

    def log_message(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.status_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.status_text.see(tk.END)
        self.root.update_idletasks()

    def connect_ib(self):
        try:
            host = self.host_var.get()
            port = self.port_var.get()

            self.log_message(f"Connecting to IB at {host}:{port}")

            def connect_thread():
                try:
                    self.ib_app.connect(host, int(port), clientId=1)
                    self.ib_app.run()
                except Exception as e:
                    self.log_message(f"Connection error: {e}")
                
            thread = threading.Thread(target=connect_thread, daemon=True)
            thread.start()

            for _ in range(50):
                if self.ib_app.connected:
                    break
                time.sleep(.1)
            
            if self.ib_app.connected:
                self.connected = True
                self.connect_btn.config(state="disabled")
                self.disconnect_btn.config(state="normal")
                self.query_btn.config(state="normal")
                self.log_message("Successfully connected to IBTWS")
            else:
                self.log_message("Failed to connect to IBTWS")

        except Exception as e:
            self.log_message(f"Connection error: {e}")

    def disconnect_ib(self):
        try:
            self.ib_app.disconnect()
            self.connected = False
            self.connect_btn.config(state="normal")
            self.disconnect_btn.config(state="disabled")
            self.query_btn.config(state="disabled")
            self.analyze_btn.config(state="disabled")

            self.current_implied_vol = None
            self.update_current_vol_display()

            self.log_message("Disconnected from IBTWS")
        except Exception as e:
            self.log_message(f"Disconnection error: {e}")
    
    def query_data(self):
        if not self.connected:
            messagebox.showerror("Error", "Not connected to IBTWS")
        
        symbol = self.symbol_var.get().upper()
        duration = self.duration_var.get()

        self.log_message(f"Querying Implied Volatility for {symbol}...")

        self.ib_app.historical_data.clear()

        contract = self.create_equity_contract(symbol)

        self.ib_app.reqHistoricalData(
            reqId = 1, 
            contract = contract, 
            endDateTime = "", 
            durationStr = duration,
            barSizeSetting = "1 day", 
            whatToShow = "OPTION_IMPLIED_VOLATILITY", 
            useRTH = 1, 
            formatDate = 1, 
            keepUpToDate = False, 
            chartOptions = []
        )

        timeout = 15
        start_time = time.time()

        while 1 not in self.ib_app.historical_data and (time.time() - start_time) < timeout:
            time.sleep(.1)

        if 1 in self.ib_app.historical_data:
            data = self.ib_app.historical_data[1]
            if len(data) > 0:
                self.equity_data = pd.DataFrame(data)
                self.equity_data['date'] = pd.to_datetime(self.equity_data['date'])
                self.equity_data.set_index('date', inplace=True)

                self.equity_data['implied_vol'] = self.equity_data['close']

                self.log_message(f"Received {len(self.equity_data)} implied vol points for {symbol}")
                self.log_message(f"Data range: {self.equity_data.index.min()} to {self.equity_data.index.max()}")
                self.log_message(f"Note: All iVol Values are Annualized")

                self.process_implied_volatility()

                self.analyze_btn.config(state="normal")
            else:
                self.log_message("No iVol data received")
                self.equity_data = None
        else:
            self.log_message("No iVol Data Received - May Not Be Available for Symbol")
            self.equity_data = None
    
    def process_implied_volatility(self):
        if self.equity_data is not None:
            return
        
        self.log_message("Processing iVol data...")
        self.log_message("All iVol Data is Annualized")

        self.equity_data['implied_vol'] = self.equity_data['close']*np.sqrt(self.vol_annualization)
        
        self.equity_data['iv_percentile'] = self.equity_data['implied_vol'].rolling(window=252).rank(pct=True)

        self.current_implied_vol = self.equity_data['implied_vol'].iloc[-1] if len(self.equity_data) > 0 else None

        self.volatility_data = self.equity_data[['implied_vol', 'iv_percentile']].copy()

        self.update_current_vol_display()

        if self.current_implied_vol is not None:
            self.log_message(f"Current iVol: {self.current_implied_vol:.4f} ({self.current_implied_vol*100:.2f}%)")
            self.log_message(f"IV Range: {self.equity_data['implied_vol'].min():.4f} - {self.equity_data['implied_vol'].max():.4f}")
        else:
            self.log_message("Failed to Process iVol Data")

        def update_current_vol_display(self):
            if self.current_implied_vol is not None:
                self.current_vol_label.config(text=f"{self.current_implied_vol*100:.2f}%")
                self.computation_label.config(text="Annualized by root (252) factor")

                if self.equity_data is not None:
                    vol_min = self.equity_data['implied_vol'].min()
                    vol_max = self.equity_data['implied_vol'].max()
                    vol_mean = self.equity_data['implied_vol'].mean()
                    range_text = f"Min: {vol_min*100:.2f}% | Max: {vol_max*100:.2f}% | Mean: {vol_mean*100:.2f}%"
                else:
                    range_text = "N/A"
                
                self.vol_range_label.config(text=range_text)

                # try later: make this based on percentile (25%, 75%)
                if self.current_implied_vol > .4:
                    self.current_vol_label.config(foreground="red")
                elif self.current_implied_vol < .15:
                    self.current_vol_label.config(foreground="green")
                else:
                    self.current_vol_label.config(foreground="black")

                self.update_regime_analysis()
            else:
                self.current_vol_label.config(text="N/A", foreground="black")
                self.vol_computation_label.config(text="No data")
                self.vol_range_label.config(text="N/A")
                self.regime_label.config(text="N/A")
                self.percentile_label.config(text="N/A")
                self.reversion_label.config(text="N/A")

    def update_regime_analysis(self):
        if self.volatility_data is None or self.current_implied_vol is None:
            return
        
        current_percentile = self.volatility_data['iv_percentile'].iloc[-1]

        if current_percentile > .8:
            regime = "HIGH iVOL"
            color = "red"
        elif current_percentile > .6:
            regime = "ABOVE AVG iVOL"
            color = "orange"
        elif current_percentile > .4:
            regime = "NORMAL iVOL"
            color = "black"
        elif current_percentile > .2:
            regime = "BELOW AVG iVOL"
            color = "blue"
        else:
            regime = "LOW iVOL"
            color = "green"
        
        self.regime_label.config(text=regime, foreground=color)
        self.percentile_label.config(text=f"{current_percentile:.1%}")

        if current_percentile > .8:
            reversion = "EXPECT MEAN REVERSION DOWN"
            rcolor = 'blue'
        elif current_percentile < .2:
            reversion = "EXPECT MEAN REVERSION UP"
            rcolor = 'orange'
        else:
            reversion = "NEUTRAL"
            rcolor = 'black'

        self.reversion_label.config(text=reversion, foreground=rcolor)

    