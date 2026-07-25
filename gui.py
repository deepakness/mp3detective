import os
import sys
import json
import time
import queue
import logging
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# Import generator from app.py
from app import MusicMetadataGenerator

logger = logging.getLogger("gui")

CONFIG_FILE = os.path.expanduser("~/.mp3detective_config.json")

DEFAULT_CONFIG = {
    "input_folder": "",
    "output_folder": "",
    "batch_size": 10,
    "rate_limit_delay": 1.0,
    "overwrite": True,
    "llm_provider": "lmstudio",
    "openai_api_key": "",
    "openai_model": "gpt-4o",
    "ollama_base_url": "http://localhost:11434",
    "ollama_model": "gemma3:4b",
    "lmstudio_base_url": "http://localhost:1234/v1",
    "lmstudio_model": "meta-llama-3-8b-instruct"
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                cfg = json.load(f)
                # Ensure all default keys exist
                for k, v in DEFAULT_CONFIG.items():
                    if k not in cfg:
                        cfg[k] = v
                return cfg
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()

def save_config(cfg):
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(cfg, f, indent=4)
    except Exception as e:
        logger.error(f"Failed to save config: {e}")

class TextHandler(logging.Handler):
    """Logging handler to redirect log messages into Tkinter Text console."""
    def __init__(self, text_widget):
        super().__init__()
        self.text_widget = text_widget

    def emit(self, record):
        msg = self.format(record)
        def append():
            self.text_widget.configure(state='normal')
            self.text_widget.insert('end', msg + '\n')
            self.text_widget.configure(state='disabled')
            self.text_widget.yview('end')
        self.text_widget.after(0, append)

class MP3DetectiveApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MP3Detective")
        self.root.geometry("850x650")
        self.root.minsize(800, 600)
        
        self.config = load_config()
        self.queue = queue.Queue()
        self.stop_event = threading.Event()
        self.bg_thread = None
        
        self.setup_ui()
        self.setup_logger()
        self.poll_queue()
        
        # Workaround for macOS Tkinter initial rendering bug (blank window)
        self.root.update_idletasks()
        self.root.geometry("851x651")
        self.root.update_idletasks()
        self.root.geometry("850x650")
        
    def setup_ui(self):
        # Configure grid weight to make window resizable
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        # Main container with padding
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(1, weight=1)
        
        # Header Area
        header_frame = ttk.Frame(main_frame)
        header_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        header_frame.columnconfigure(1, weight=1)
        
        title_label = ttk.Label(header_frame, text="MP3Detective", font=("Helvetica", 18, "bold"))
        title_label.grid(row=0, column=0, sticky="w")
        
        desc_label = ttk.Label(header_frame, text="Update music tags automatically using local or cloud AI models", foreground="gray")
        desc_label.grid(row=1, column=0, sticky="w")
        
        # Tabs
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.grid(row=1, column=0, sticky="nsew")
        
        # Tab 1: Processing
        self.process_tab = ttk.Frame(self.notebook, padding="15")
        self.process_tab.columnconfigure(0, weight=1)
        self.process_tab.rowconfigure(3, weight=1) # Log area row resizable
        self.notebook.add(self.process_tab, text=" Processing ")
        
        # Tab 2: Configuration
        self.config_tab = ttk.Frame(self.notebook, padding="15")
        self.config_tab.columnconfigure(0, weight=1)
        self.notebook.add(self.config_tab, text=" Configuration ")
        
        self.build_process_tab()
        self.build_config_tab()
        
        # Initially update processing tab header summary
        self.update_processing_summary()
        
    def setup_logger(self):
        # Setup logging redirect to Text widget
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', '%H:%M:%S')
        
        # File Logger
        file_handler = logging.FileHandler("metadata_updater.log")
        file_handler.setFormatter(formatter)
        logging.getLogger().addHandler(file_handler)
        
        # GUI Logger
        self.text_handler = TextHandler(self.log_text)
        self.text_handler.setFormatter(formatter)
        logging.getLogger().addHandler(self.text_handler)
        logging.getLogger().setLevel(logging.INFO)
        
    def build_process_tab(self):
        # Header / Status Card
        self.summary_frame = ttk.LabelFrame(self.process_tab, text="Active Configuration", padding="10")
        self.summary_frame.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        self.summary_frame.columnconfigure(1, weight=1)
        
        self.summary_label = ttk.Label(self.summary_frame, text="Loading config...", font=("Courier", 11))
        self.summary_label.grid(row=0, column=0, sticky="w")
        
        # Control Buttons & Progress
        control_frame = ttk.Frame(self.process_tab)
        control_frame.grid(row=1, column=0, sticky="ew", pady=(0, 15))
        control_frame.columnconfigure(2, weight=1)
        
        self.start_btn = ttk.Button(control_frame, text="Start Processing", command=self.start_processing)
        self.start_btn.grid(row=0, column=0, padx=(0, 10))
        
        self.stop_btn = ttk.Button(control_frame, text="Stop", command=self.stop_processing, state="disabled")
        self.stop_btn.grid(row=0, column=1, padx=(0, 10))
        
        self.progress_bar = ttk.Progressbar(control_frame, mode="determinate")
        self.progress_bar.grid(row=0, column=2, sticky="ew", padx=(10, 10))
        
        self.progress_label = ttk.Label(control_frame, text="0 / 0 files", font=("Helvetica", 11, "bold"))
        self.progress_label.grid(row=0, column=3, padx=(10, 0))
        
        # File status label
        self.file_label = ttk.Label(self.process_tab, text="Idle", foreground="gray")
        self.file_label.grid(row=2, column=0, sticky="w", pady=(0, 10))
        
        # Logs View Console
        log_frame = ttk.LabelFrame(self.process_tab, text="Execution Logs", padding="5")
        log_frame.grid(row=3, column=0, sticky="nsew", pady=(0, 15))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = tk.Text(log_frame, wrap="word", height=15, font=("Courier", 11), state="disabled", background="#1e1e1e", foreground="#d4d4d4")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=scrollbar.set)
        
        # Stats Cards Grid
        stats_frame = ttk.Frame(self.process_tab)
        stats_frame.grid(row=4, column=0, sticky="ew")
        for i in range(4):
            stats_frame.columnconfigure(i, weight=1)
            
        self.stat_total = self.create_stat_card(stats_frame, 0, "Total", "0")
        self.stat_success = self.create_stat_card(stats_frame, 1, "Succeeded", "0", "green")
        self.stat_skipped = self.create_stat_card(stats_frame, 2, "Skipped", "0", "orange")
        self.stat_errors = self.create_stat_card(stats_frame, 3, "Errors", "0", "red")
        
    def create_stat_card(self, parent, col, title, initial_value, color_tag=None):
        card = ttk.Frame(parent, padding="8", relief="solid")
        card.grid(row=0, column=col, padx=5, sticky="ew")
        card.columnconfigure(0, weight=1)
        
        title_lbl = ttk.Label(card, text=title, font=("Helvetica", 10), foreground="gray", anchor="center")
        title_lbl.grid(row=0, column=0, sticky="ew")
        
        val_lbl = ttk.Label(card, text=initial_value, font=("Helvetica", 16, "bold"), anchor="center")
        val_lbl.grid(row=1, column=0, sticky="ew")
        
        if color_tag == "green":
            val_lbl.configure(foreground="#2e7d32")
        elif color_tag == "orange":
            val_lbl.configure(foreground="#ef6c00")
        elif color_tag == "red":
            val_lbl.configure(foreground="#c62828")
            
        return val_lbl
        
    def build_config_tab(self):
        canvas = tk.Canvas(self.config_tab, borderwidth=0, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.config_tab, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas, padding="5")
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.config_tab.rowconfigure(0, weight=1)
        
        # Configure column widths in config pane
        scrollable_frame.columnconfigure(0, weight=1)
        
        # Folders Group
        folder_group = ttk.LabelFrame(scrollable_frame, text=" Folder Settings ", padding="15")
        folder_group.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        folder_group.columnconfigure(1, weight=1)
        
        ttk.Label(folder_group, text="Input Folder:").grid(row=0, column=0, sticky="w", pady=5)
        self.input_entry = ttk.Entry(folder_group, width=50)
        self.input_entry.grid(row=0, column=1, sticky="ew", padx=10, pady=5)
        self.input_entry.insert(0, self.config["input_folder"])
        ttk.Button(folder_group, text="Browse...", command=self.browse_input).grid(row=0, column=2, pady=5)
        
        ttk.Label(folder_group, text="Output Folder:").grid(row=1, column=0, sticky="w", pady=5)
        self.output_entry = ttk.Entry(folder_group, width=50)
        self.output_entry.grid(row=1, column=1, sticky="ew", padx=10, pady=5)
        self.output_entry.insert(0, self.config["output_folder"])
        ttk.Button(folder_group, text="Browse...", command=self.browse_output).grid(row=1, column=2, pady=5)
        
        # Provider Group
        prov_group = ttk.LabelFrame(scrollable_frame, text=" LLM Provider Settings ", padding="15")
        prov_group.grid(row=1, column=0, sticky="ew", pady=(0, 15))
        prov_group.columnconfigure(1, weight=1)
        
        ttk.Label(prov_group, text="LLM Provider:").grid(row=0, column=0, sticky="w", pady=5)
        self.prov_var = tk.StringVar(value=self.config["llm_provider"])
        self.prov_combo = ttk.Combobox(prov_group, textvariable=self.prov_var, values=["lmstudio", "ollama", "openai"], state="readonly")
        self.prov_combo.grid(row=0, column=1, sticky="w", padx=10, pady=5)
        self.prov_combo.bind("<<ComboboxSelected>>", self.on_provider_change)
        
        # Dynamic connection frame
        self.conn_frame = ttk.Frame(prov_group)
        self.conn_frame.grid(row=1, column=0, columnspan=3, sticky="ew", pady=10)
        self.conn_frame.columnconfigure(1, weight=1)
        
        self.on_provider_change(None)
        
        # Parameters Group
        param_group = ttk.LabelFrame(scrollable_frame, text=" Tuning Parameters ", padding="15")
        param_group.grid(row=2, column=0, sticky="ew", pady=(0, 20))
        param_group.columnconfigure(1, weight=1)
        
        self.overwrite_var = tk.BooleanVar(value=self.config["overwrite"])
        self.overwrite_chk = ttk.Checkbutton(param_group, text="Overwrite Existing Metadata Tags", variable=self.overwrite_var)
        self.overwrite_chk.grid(row=0, column=0, columnspan=2, sticky="w", pady=5)
        
        ttk.Label(param_group, text="Rate Limit Delay (sec):").grid(row=1, column=0, sticky="w", pady=5)
        self.delay_entry = ttk.Entry(param_group, width=10)
        self.delay_entry.grid(row=1, column=1, sticky="w", padx=10, pady=5)
        self.delay_entry.insert(0, str(self.config["rate_limit_delay"]))
        
        ttk.Label(param_group, text="Progress Batch Size:").grid(row=2, column=0, sticky="w", pady=5)
        self.batch_entry = ttk.Entry(param_group, width=10)
        self.batch_entry.grid(row=2, column=1, sticky="w", padx=10, pady=5)
        self.batch_entry.insert(0, str(self.config["batch_size"]))
        
        # Action Buttons
        act_frame = ttk.Frame(scrollable_frame)
        act_frame.grid(row=3, column=0, sticky="ew")
        
        ttk.Button(act_frame, text="Save Configuration", command=self.save_settings).grid(row=0, column=0, padx=(0, 10))
        
    def browse_input(self):
        path = filedialog.askdirectory(title="Select Input Audio Folder")
        if path:
            self.input_entry.delete(0, "end")
            self.input_entry.insert(0, path)
            
    def browse_output(self):
        path = filedialog.askdirectory(title="Select Output Audio Folder")
        if path:
            self.output_entry.delete(0, "end")
            self.output_entry.insert(0, path)
            
    def on_provider_change(self, event):
        # Clear fields in connection frame
        for widget in self.conn_frame.winfo_children():
            widget.destroy()
            
        provider = self.prov_var.get()
        if provider == "lmstudio":
            ttk.Label(self.conn_frame, text="Server URL:").grid(row=0, column=0, sticky="w", pady=5)
            self.lm_url_entry = ttk.Entry(self.conn_frame)
            self.lm_url_entry.grid(row=0, column=1, sticky="ew", padx=10, pady=5)
            self.lm_url_entry.insert(0, self.config["lmstudio_base_url"])
            
            ttk.Label(self.conn_frame, text="Model Identifier:").grid(row=1, column=0, sticky="w", pady=5)
            self.lm_model_entry = ttk.Entry(self.conn_frame)
            self.lm_model_entry.grid(row=1, column=1, sticky="ew", padx=10, pady=5)
            self.lm_model_entry.insert(0, self.config["lmstudio_model"])
            
        elif provider == "ollama":
            ttk.Label(self.conn_frame, text="Server URL:").grid(row=0, column=0, sticky="w", pady=5)
            self.ollama_url_entry = ttk.Entry(self.conn_frame)
            self.ollama_url_entry.grid(row=0, column=1, sticky="ew", padx=10, pady=5)
            self.ollama_url_entry.insert(0, self.config["ollama_base_url"])
            
            ttk.Label(self.conn_frame, text="Model Identifier:").grid(row=1, column=0, sticky="w", pady=5)
            self.ollama_model_entry = ttk.Entry(self.conn_frame)
            self.ollama_model_entry.grid(row=1, column=1, sticky="ew", padx=10, pady=5)
            self.ollama_model_entry.insert(0, self.config["ollama_model"])
            
        elif provider == "openai":
            ttk.Label(self.conn_frame, text="API Key:").grid(row=0, column=0, sticky="w", pady=5)
            self.oa_key_entry = ttk.Entry(self.conn_frame, show="*")
            self.oa_key_entry.grid(row=0, column=1, sticky="ew", padx=10, pady=5)
            self.oa_key_entry.insert(0, self.config["openai_api_key"])
            
            ttk.Label(self.conn_frame, text="Model Name:").grid(row=1, column=0, sticky="w", pady=5)
            self.oa_model_entry = ttk.Entry(self.conn_frame)
            self.oa_model_entry.grid(row=1, column=1, sticky="ew", padx=10, pady=5)
            self.oa_model_entry.insert(0, self.config["openai_model"])
            
    def save_settings(self):
        self.config["input_folder"] = self.input_entry.get()
        self.config["output_folder"] = self.output_entry.get()
        self.config["llm_provider"] = self.prov_var.get()
        
        provider = self.config["llm_provider"]
        if provider == "lmstudio":
            self.config["lmstudio_base_url"] = self.lm_url_entry.get()
            self.config["lmstudio_model"] = self.lm_model_entry.get()
        elif provider == "ollama":
            self.config["ollama_base_url"] = self.ollama_url_entry.get()
            self.config["ollama_model"] = self.ollama_model_entry.get()
        elif provider == "openai":
            self.config["openai_api_key"] = self.oa_key_entry.get()
            self.config["openai_model"] = self.oa_model_entry.get()
            
        self.config["overwrite"] = self.overwrite_var.get()
        
        try:
            self.config["rate_limit_delay"] = float(self.delay_entry.get())
            self.config["batch_size"] = int(self.batch_entry.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid numeric values for delay or batch size.")
            return
            
        save_config(self.config)
        self.update_processing_summary()
        messagebox.showinfo("Success", "Configuration settings saved successfully!")
        
    def update_processing_summary(self):
        input_dir = self.config["input_folder"] or "Not Selected"
        output_dir = self.config["output_folder"] or "Not Selected"
        provider = self.config["llm_provider"]
        
        if provider == "lmstudio":
            model = self.config["lmstudio_model"]
            url = self.config["lmstudio_base_url"]
        elif provider == "ollama":
            model = self.config["ollama_model"]
            url = self.config["ollama_base_url"]
        else:
            model = self.config["openai_model"]
            url = "OpenAI Cloud API"
            
        summary_text = (
            f"Input Folder:  {input_dir}\n"
            f"Output Folder: {output_dir}\n"
            f"LLM Provider:  {provider.upper()} ({model})\n"
            f"Host Endpoint: {url}"
        )
        self.summary_label.configure(text=summary_text)
        
    def poll_queue(self):
        while not self.queue.empty():
            try:
                msg = self.queue.get_nowait()
                self.handle_bg_message(msg)
            except queue.Empty:
                break
        self.root.after(100, self.poll_queue)
        
    def handle_bg_message(self, msg):
        msg_type = msg.get("type")
        if msg_type == "start":
            total = msg["total"]
            self.progress_bar.configure(maximum=total, value=0)
            self.progress_label.configure(text=f"0 / {total} files")
            self.stat_total.configure(text=str(total))
            self.stat_success.configure(text="0")
            self.stat_skipped.configure(text="0")
            self.stat_errors.configure(text="0")
            
        elif msg_type == "file_start":
            idx = msg["index"]
            total = self.progress_bar.cget("maximum")
            self.file_label.configure(text=f"Processing ({idx}/{int(total)}): {msg['file']}")
            
        elif msg_type == "file_complete":
            idx = msg["index"]
            self.progress_bar.configure(value=idx)
            total = self.progress_bar.cget("maximum")
            self.progress_label.configure(text=f"{idx} / {int(total)} files")
            
            stats = msg["stats"]
            self.stat_success.configure(text=str(stats["success"]))
            self.stat_skipped.configure(text=str(stats["skipped"]))
            self.stat_errors.configure(text=str(stats["errors"]))
            
        elif msg_type == "complete":
            self.file_label.configure(text="Processing Completed successfully!")
            self.cleanup_run()
            messagebox.showinfo("Completed", "Audio file tagging completed successfully!")
            
        elif msg_type == "cancelled":
            self.file_label.configure(text="Processing cancelled.")
            self.cleanup_run()
            messagebox.showwarning("Cancelled", "Processing was stopped by the user.")
            
        elif msg_type == "error":
            err_msg = msg["message"]
            self.file_label.configure(text=f"Error: {err_msg}")
            self.cleanup_run()
            messagebox.showerror("Error", err_msg)
            
    def start_processing(self):
        if not self.config["input_folder"] or not self.config["output_folder"]:
            messagebox.showerror("Error", "Please configure input and output directory paths first.")
            return
            
        if not os.path.exists(self.config["input_folder"]):
            messagebox.showerror("Error", f"Input folder path does not exist: {self.config['input_folder']}")
            return
            
        # Lock UI controls
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.notebook.tab(1, state="disabled") # Disable configuration tab while running
        
        self.stop_event.clear()
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        
        logger.info("Initializing metadata generator thread...")
        
        self.bg_thread = threading.Thread(
            target=self.run_background_processing,
            args=(self.config.copy(), self.queue, self.stop_event)
        )
        self.bg_thread.daemon = True
        self.bg_thread.start()
        
    def stop_processing(self):
        self.file_label.configure(text="Cancelling processing run...")
        self.stop_event.set()
        self.stop_btn.configure(state="disabled")
        
    def cleanup_run(self):
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.notebook.tab(1, state="normal") # Enable config tab
        self.bg_thread = None
        
    def run_background_processing(self, cfg, out_queue, stop_sig):
        try:
            generator = MusicMetadataGenerator(config=cfg)
            audio_files = generator.get_audio_files()
            
            if not audio_files:
                out_queue.put({"type": "error", "message": "No audio files found in input directory."})
                return
                
            out_queue.put({"type": "start", "total": len(audio_files)})
            
            for i, file_path in enumerate(audio_files):
                if stop_sig.is_set():
                    out_queue.put({"type": "cancelled"})
                    return
                    
                song_name = generator.clean_filename(file_path.name)
                logger.info(f"Processing ({i+1}/{len(audio_files)}): '{song_name}' [{file_path.suffix.upper()}]")
                out_queue.put({
                    "type": "file_start",
                    "index": i + 1,
                    "file": file_path.name,
                    "song_name": song_name
                })
                
                # Fetch and Update
                try:
                    metadata = generator.get_metadata_from_llm(song_name)
                    if stop_sig.is_set():
                        out_queue.put({"type": "cancelled"})
                        return
                    success = generator.update_audio_metadata(file_path, metadata)
                except Exception as e:
                    logger.error(f"Failed to process file metadata: {e}")
                    success = False
                    generator.stats["errors"] += 1
                    
                generator.stats["processed_files"] += 1
                
                out_queue.put({
                    "type": "file_complete",
                    "index": i + 1,
                    "file": file_path.name,
                    "success": success,
                    "stats": generator.stats.copy()
                })
                
                if i < len(audio_files) - 1:
                    # Delay helper responding quickly to cancels
                    delay = generator.rate_limit_delay
                    steps = int(delay * 10)
                    for _ in range(max(1, steps)):
                        if stop_sig.is_set():
                            out_queue.put({"type": "cancelled"})
                            return
                        time.sleep(0.1)
                        
            out_queue.put({"type": "complete", "stats": generator.stats.copy()})
            
        except Exception as e:
            logger.error(f"Fatal error during background processing: {e}")
            out_queue.put({"type": "error", "message": f"Background processing failed: {str(e)}"})

def main():
    root = tk.Tk()
    
    # Configure macOS Aqua look and feel
    style = ttk.Style()
    if sys.platform == 'darwin':
        style.theme_use('aqua')
        
    app = MP3DetectiveApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
