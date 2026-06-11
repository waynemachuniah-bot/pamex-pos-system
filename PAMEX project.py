import os
import sys
import json
import shutil
from datetime import datetime, timedelta, date
import tkinter as tk
from tkinter import messagebox, ttk, filedialog, simpledialog
import hashlib
import threading
from collections import defaultdict
import tempfile
import webbrowser
import copy
import time
from contextlib import contextmanager
import platform
import math
import customtkinter as ctk
import sys
import os

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

# Example usage for your icon path:
icon_path = resource_path("PAMEX_beauty_shop_icon.ico")

# ---------- INITIALIZE VARIABLES ----------
current_theme = "light"
THEME_FILE = "theme_config.json"
CATEGORIES_FILE = "categories.json"
SERVICES_FILE = "services.json"
PROFILE_PICS_DIR = "profile_pics"

os.makedirs(PROFILE_PICS_DIR, exist_ok=True)

# ---------- SCREEN SCALING ----------
screen_scale = 1.0
base_width = 1366
base_height = 768

def calculate_screen_scale():
    global screen_scale
    try:
        temp_root = tk.Tk()
        screen_width = temp_root.winfo_screenwidth()
        screen_height = temp_root.winfo_screenheight()
        temp_root.destroy()
        
        scale = min(screen_width / base_width, screen_height / base_height)
        screen_scale = max(0.8, min(1.2, scale))
    except:
        screen_scale = 1.0

def scale_value(value, min_value=10):
    scaled = int(value * screen_scale)
    return max(min_value, scaled)

calculate_screen_scale()

# ---------- THEME FUNCTIONS ----------
def load_theme_setting():
    global current_theme
    try:
        with open(THEME_FILE, "r", encoding='utf-8') as f:
            config = json.load(f)
            current_theme = config.get("theme", "light")
    except:
        current_theme = "light"

def save_theme_setting(theme):
    try:
        with open(THEME_FILE, "w", encoding='utf-8') as f:
            json.dump({"theme": theme}, f)
    except:
        pass

load_theme_setting()

# Try to import optional packages gracefully since they are listed in requirements.txt
try:
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    pass

try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
except ImportError:
    pass

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
except ImportError:
    pass

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
except ImportError:
    pass

# ---------- MODERN COLOR PALETTE ----------
class ModernColors:
    PRIMARY = "#d63384"
    PRIMARY_DARK = "#b82c6f"
    PRIMARY_LIGHT = "#ffe6f0"
    SECONDARY = "#6c757d"
    SUCCESS = "#28a745"
    DANGER = "#dc3545"
    WARNING = "#ffc107"
    INFO = "#17a2b8"
    LIGHT = "#f8f9fa"
    DARK = "#343a40"
    WHITE = "#ffffff"
    BLACK = "#000000"
    LOW_STOCK = "#ffe0b3"
    OUT_OF_STOCK = "#ffcccc"
    NORMAL_STOCK = "#e8f5e9"

# ---------- DATA STORAGE ----------
PRODUCTS_FILE = "products.json"
SALES_FILE = "sales.json"
USERS_FILE = "users.json"
BACKUP_DIR = "backups"
CURRENCY = "KES"
CURRENCY_SYMBOL = "KSh"

os.makedirs(BACKUP_DIR, exist_ok=True)

# ---------- GLOBAL VARIABLES ----------
products = {}
sales = []
users = {}
categories = {}
services = {}
current_user = None
root = None
data_lock = threading.RLock()
session_timer = None
active_windows = {}
session_timeout = 1800

# ---------- SECURITY PROTOCOLS ----------
def secure_hash(password, salt=None):
    """Creates a secure salted hash for passwords to prevent rainbow-table attacks."""
    if salt is None:
        salt = os.urandom(16).hex()
    hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 100000)
    return salt, hash_obj.hex()

def verify_password(stored_salt, stored_hash, provided_password):
    """Verifies a login attempt against the secure hash."""
    _, newly_hashed = secure_hash(provided_password, salt=stored_salt)
    return newly_hashed == stored_hash

def check_and_setup_users():
    """First-time setup: Asks the user to set an admin password if the database is empty."""
    global users
    try:
        with open(USERS_FILE, "r", encoding='utf-8') as f:
            users = json.load(f)
            # Backward compatibility check for older un-salted setup
            if "admin" in users and "salt" not in users["admin"]:
                salt, pass_hash = secure_hash("admin123")
                users["admin"]["salt"] = salt
                users["admin"]["password"] = pass_hash
                safe_save_json(users, USERS_FILE)
    except:
        temp_root = ctk.CTk()
        temp_root.withdraw()
        admin_pass = simpledialog.askstring(
            "First Time Setup", 
            "Welcome to PAMEX POS!\n\nPlease create your secure Administrator password:", 
            show='*'
        )
        if not admin_pass:
            admin_pass = "admin123"
            
        salt, pass_hash = secure_hash(admin_pass)
        users = {
            "admin": {
                "password": pass_hash,
                "salt": salt,
                "role": "admin",
                "name": "Administrator",
                "profile_pic": None
            }
        }
        safe_save_json(users, USERS_FILE)
        temp_root.destroy()

# ---------- THREAD-SAFE DATA OPERATIONS ----------
def safe_save_json(data, filename):
    temp_file = filename + ".tmp"
    backup_file = filename + ".backup"
    
    try:
        with open(temp_file, "w", encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        
        if os.path.exists(filename):
            shutil.copy2(filename, backup_file)
        
        os.replace(temp_file, filename)
        
        if os.path.exists(backup_file):
            os.remove(backup_file)
        return True
    except Exception as e:
        if os.path.exists(backup_file):
            shutil.copy2(backup_file, filename)
        print(f"Error saving {filename}: {e}")
        return False

@contextmanager
def safe_data_operation():
    with data_lock:
        backup_products = copy.deepcopy(products)
        backup_sales = copy.deepcopy(sales)
        backup_services = copy.deepcopy(services)
        try:
            yield
            safe_save_json(products, PRODUCTS_FILE)
            safe_save_json(sales, SALES_FILE)
            safe_save_json(users, USERS_FILE)
            safe_save_json(categories, CATEGORIES_FILE)
            safe_save_json(services, SERVICES_FILE)
        except Exception as e:
            products.clear()
            products.update(backup_products)
            sales.clear()
            sales.extend(backup_sales)
            services.clear()
            services.update(backup_services)
            raise e

# ---------- DATA LOADING ----------
def load_data():
    global products, sales, users, categories, services
    
    try:
        with open(PRODUCTS_FILE, "r", encoding='utf-8') as f:
            products = json.load(f)
    except:
        products = {}
    
    try:
        with open(SALES_FILE, "r", encoding='utf-8') as f:
            sales = json.load(f)
    except:
        sales = []
    
    check_and_setup_users()
    
    try:
        with open(CATEGORIES_FILE, "r", encoding='utf-8') as f:
            categories = json.load(f)
    except:
        categories = {
            "Perfumes": {"name": "Perfumes", "icon": "🌸", "color": "#9b59b6", "description": "Fragrances, perfumes, and scents"},
            "Skincare": {"name": "Skincare", "icon": "🧴", "color": "#27ae60", "description": "Moisturizers, serums, cleansers, masks"},
            "Hair Care": {"name": "Hair Care", "icon": "💇", "color": "#f39c12", "description": "Shampoo, conditioner, treatments"},
            "Nails": {"name": "Nails", "icon": "💅", "color": "#e84393", "description": "Nail polish, treatments, tools"},
            "Clothing & Accessories": {"name": "Clothing & Accessories", "icon": "👗", "color": "#3498db", "description": "Apparel, jewelry, accessories"},
            "Beauty Care": {"name": "Beauty Care", "icon": "💄", "color": "#e67e22", "description": "General beauty products, tools"}
        }
        safe_save_json(categories, CATEGORIES_FILE)
    
    try:
        with open(SERVICES_FILE, "r", encoding='utf-8') as f:
            services = json.load(f)
    except:
        services = {
            "1": {"name": "Gel Polish", "price": 400, "item_no": "1"},
            "2": {"name": "Nail Polish", "price": 150, "item_no": "2"},
            "3": {"name": "Builder Gel", "price": 600, "item_no": "3"},
            "4": {"name": "Stick-ons", "price": 600, "item_no": "4"},
            "5": {"name": "Tips", "price": 800, "item_no": "5"},
            "6": {"name": "Overlay", "price": 700, "item_no": "6"},
            "7": {"name": "Heena Polish", "price": 150, "item_no": "7"},
            "8": {"name": "Heena Clear Gel", "price": 300, "item_no": "8"},
            "9": {"name": "Manicure", "price": 200, "item_no": "9"},
            "10": {"name": "Pedicure/Gel", "price": 700, "item_no": "10"}
        }
        safe_save_json(services, SERVICES_FILE)

def save_data():
    with data_lock:
        safe_save_json(products, PRODUCTS_FILE)
        safe_save_json(sales, SALES_FILE)
        safe_save_json(users, USERS_FILE)
        safe_save_json(categories, CATEGORIES_FILE)
        safe_save_json(services, SERVICES_FILE)

load_data()

# ---------- USER AUTHENTICATION ----------
def reset_session_timer():
    global session_timer
    if session_timer:
        try:
            session_timer.cancel()
        except:
            pass
    session_timer = threading.Timer(session_timeout, auto_logout)
    session_timer.daemon = True
    session_timer.start()

def auto_logout():
    global current_user, root
    if current_user and root and root.winfo_exists():
        messagebox.showinfo("Session Expired", "Logged out due to inactivity.")
        current_user = None
        root.withdraw()
        login_screen()

def deduct_stock(product_name, quantity):
    with data_lock:
        if product_name not in products:
            return False, "Product not found"
        current_stock = products[product_name]['quantity']
        if quantity > current_stock:
            return False, f"Insufficient stock. Available: {current_stock}"
        products[product_name]['quantity'] = current_stock - quantity
        return True, "Success"

def restore_stock(product_name, quantity):
    with data_lock:
        if product_name in products:
            products[product_name]['quantity'] += quantity

def open_unique_window(window_name, create_func):
    global active_windows
    if window_name in active_windows:
        try:
            if active_windows[window_name].winfo_exists():
                active_windows[window_name].lift()
                active_windows[window_name].focus()
                return
            else:
                del active_windows[window_name]
        except:
            if window_name in active_windows:
                del active_windows[window_name]
    
    window = create_func()
    active_windows[window_name] = window
    
    def on_close():
        if window_name in active_windows:
            del active_windows[window_name]
        try:
            window.destroy()
        except:
            pass
    
    window.protocol("WM_DELETE_WINDOW", on_close)
    return window

def close_all_windows():
    global active_windows
    for window_name in list(active_windows.keys()):
        try:
            if active_windows[window_name].winfo_exists():
                active_windows[window_name].destroy()
        except:
            pass
    active_windows.clear()

# ---------- SWITCH USER FUNCTION ----------
def switch_user():
    def attempt_switch():
        username = username_entry.get().strip()
        password = password_entry.get()
        
        if not username:
            error_label.configure(text="❌ Please enter username", fg=ModernColors.DANGER)
            return
        
        if not password:
            error_label.configure(text="❌ Please enter password", fg=ModernColors.DANGER)
            return
        
        if username in users and verify_password(users[username]["salt"], users[username]["password"], password):
            global current_user
            current_user = {"username": username, "role": users[username]["role"], "name": users[username]["name"], "profile_pic": users[username].get("profile_pic", None)}
            switch_win.destroy()
            reset_session_timer()
            refresh_main_menu()
            messagebox.showinfo("User Switched", f"Switched to {current_user['name']} ({current_user['role'].upper()})")
        else:
            error_label.configure(text="❌ Invalid username or password!", fg=ModernColors.DANGER)
            password_entry.delete(0, tk.END)
    
    switch_win = tk.Toplevel(root)
    switch_win.title("Switch User")
    switch_win.geometry(f"{scale_value(450)}x{scale_value(450)}")
    switch_win.configure(bg=ModernColors.LIGHT)
    switch_win.resizable(False, False)
    
    switch_win.update_idletasks()
    x = (switch_win.winfo_screenwidth() // 2) - (scale_value(450) // 2)
    y = (switch_win.winfo_screenheight() // 2) - (scale_value(450) // 2)
    switch_win.geometry(f'{scale_value(450)}x{scale_value(450)}+{x}+{y}')
    
    title_frame = tk.Frame(switch_win, bg=ModernColors.PRIMARY, height=scale_value(80))
    title_frame.pack(fill=tk.X)
    title_frame.pack_propagate(False)
    tk.Label(title_frame, text="🔄 Switch User Account", font=("Arial", scale_value(18), "bold"),
             bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
    
    form_frame = tk.Frame(switch_win, bg=ModernColors.LIGHT)
    form_frame.pack(pady=scale_value(30), padx=scale_value(40), fill=tk.BOTH)
    
    current_info = f"Current: {current_user['name']} ({current_user['role'].upper()})"
    tk.Label(form_frame, text=current_info, font=("Arial", scale_value(12), "bold"),
             bg=ModernColors.LIGHT, fg=ModernColors.SECONDARY).pack(pady=(0, scale_value(20)))
    
    tk.Label(form_frame, text="Login to another account:", font=("Arial", scale_value(12)),
             bg=ModernColors.LIGHT).pack(pady=(0, scale_value(15)))
    
    tk.Label(form_frame, text="Username:", font=("Arial", scale_value(11), "bold"),
             bg=ModernColors.LIGHT).pack(anchor="w")
    username_entry = create_modern_entry(form_frame, placeholder="Enter username", width=scale_value(350))
    username_entry.pack(fill=tk.X, pady=(scale_value(5), scale_value(15)))
    
    tk.Label(form_frame, text="Password:", font=("Arial", scale_value(11), "bold"),
             bg=ModernColors.LIGHT).pack(anchor="w")
    password_entry = create_modern_entry(form_frame, placeholder="Enter password", width=scale_value(350), show="*")
    password_entry.pack(fill=tk.X, pady=(scale_value(5), scale_value(15)))
    
    error_label = tk.Label(form_frame, text="", font=("Arial", scale_value(10)),
                           bg=ModernColors.LIGHT, fg=ModernColors.DANGER)
    error_label.pack(pady=scale_value(5))
    
    btn_frame = tk.Frame(form_frame, bg=ModernColors.LIGHT)
    btn_frame.pack(pady=scale_value(20))
    
    def on_enter_key(event):
        attempt_switch()
    
    username_entry.bind('<Return>', on_enter_key)
    password_entry.bind('<Return>', on_enter_key)
    
    create_modern_button(btn_frame, "Switch User", attempt_switch, ModernColors.PRIMARY, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))
    create_modern_button(btn_frame, "Cancel", switch_win.destroy, ModernColors.SECONDARY, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))

def refresh_main_menu():
    for widget in root.winfo_children():
        widget.destroy()
    launch_main_gui()

# ---------- MODERN WIDGET HELPERS ----------
def create_modern_button(parent, text, command, color=ModernColors.PRIMARY, width=200, height=45, **kwargs):
    if isinstance(width, int):
        width = scale_value(width)
    if isinstance(height, int):
        height = scale_value(height)
    
    btn = ctk.CTkButton(
        parent, 
        text=text,
        command=command,
        fg_color=color,
        hover_color=ModernColors.PRIMARY_DARK if color == ModernColors.PRIMARY else color,
        corner_radius=scale_value(10),
        width=width,
        height=height,
        font=("Arial", scale_value(14), "bold"),
        **kwargs
    )
    return btn

def create_modern_label(parent, text, font_size=12, bold=False, **kwargs):
    font_size = scale_value(font_size)
    font = ("Arial", font_size, "bold" if bold else "normal")
    return ctk.CTkLabel(parent, text=text, font=font, **kwargs)

def create_modern_entry(parent, placeholder="", **kwargs):
    return ctk.CTkEntry(parent, placeholder_text=placeholder, corner_radius=scale_value(8), height=scale_value(40), font=("Arial", scale_value(12)), **kwargs)

def make_fullscreen(window):
    window.state('zoomed')
    window.update_idletasks()

# ---------- LOW STOCK FUNCTIONS ----------
def get_low_stock_items():
    low_stock = []
    for name, info in products.items():
        if info['quantity'] <= info.get('threshold', 5):
            low_stock.append(name)
    return low_stock

def get_low_stock_count():
    return len(get_low_stock_items())

# ---------- ADD PROFILE PICTURE ----------
def add_profile_picture():
    file_path = filedialog.askopenfilename(
        title="Select Profile Picture",
        filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.bmp")]
    )
    if file_path:
        ext = os.path.splitext(file_path)[1]
        dest_path = os.path.join(PROFILE_PICS_DIR, f"{current_user['username']}{ext}")
        shutil.copy2(file_path, dest_path)
        
        with safe_data_operation():
            users[current_user['username']]['profile_pic'] = dest_path
            safe_save_json(users, USERS_FILE)
        
        current_user['profile_pic'] = dest_path
        refresh_main_menu()
        messagebox.showinfo("Success", "Profile picture updated successfully!")

# ---------- WELCOME SCREEN ----------
def show_welcome_screen(callback):
    welcome_win = tk.Toplevel(root)
    welcome_win.overrideredirect(True)
    make_fullscreen(welcome_win)
    welcome_win.configure(bg=ModernColors.PRIMARY_LIGHT)
    
    content_frame = tk.Frame(welcome_win, bg=ModernColors.PRIMARY_LIGHT)
    content_frame.pack(expand=True)
    
    title = tk.Label(content_frame, text="✨ PAMEX BEAUTY SHOP ✨",
                     font=("Helvetica", scale_value(48), "bold"), fg=ModernColors.PRIMARY, 
                     bg=ModernColors.PRIMARY_LIGHT)
    title.pack(pady=scale_value(20))
    
    subtitle = tk.Label(content_frame, text="Professional Point of Sale System",
                        font=("Helvetica", scale_value(18)), fg=ModernColors.SECONDARY,
                        bg=ModernColors.PRIMARY_LIGHT)
    subtitle.pack()
    
    loading_frame = tk.Frame(content_frame, bg=ModernColors.PRIMARY_LIGHT)
    loading_frame.pack(pady=scale_value(40))
    
    progress = ttk.Progressbar(loading_frame, mode='indeterminate', length=scale_value(400))
    progress.pack()
    progress.start(10)
    
    loading_text = tk.Label(loading_frame, text="Loading System...", 
                            font=("Arial", scale_value(12)), fg=ModernColors.SECONDARY,
                            bg=ModernColors.PRIMARY_LIGHT)
    loading_text.pack(pady=scale_value(10))
    
    tk.Label(content_frame, text="Made by Machuniah", font=("Helvetica", scale_value(12)),
             fg=ModernColors.SECONDARY, bg=ModernColors.PRIMARY_LIGHT).pack(side="bottom", pady=scale_value(20))
    
    def fade_away():
        welcome_win.destroy()
        callback()
    
    welcome_win.after(3000, fade_away)

# ---------- BACKUP FUNCTIONS ----------
def backup_data_async():
    threading.Thread(target=backup_data, daemon=True).start()

def backup_data():
    with data_lock:
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = os.path.join(BACKUP_DIR, f"backup_{timestamp}")
            os.makedirs(backup_path, exist_ok=True)
            
            for file in [PRODUCTS_FILE, SALES_FILE, USERS_FILE, CATEGORIES_FILE, SERVICES_FILE]:
                if os.path.exists(file):
                    shutil.copy2(file, os.path.join(backup_path, file))
            
            backups = sorted([d for d in os.listdir(BACKUP_DIR) if d.startswith("backup_")])
            if len(backups) > 10:
                for old_backup in backups[:-10]:
                    shutil.rmtree(os.path.join(BACKUP_DIR, old_backup))
            return timestamp
        except Exception as e:
            print(f"Backup error: {e}")
            return None

def restore_backup():
    def create_restore_window():
        backup_win = tk.Toplevel(root)
        backup_win.title("Restore Backup")
        make_fullscreen(backup_win)
        backup_win.configure(bg=ModernColors.LIGHT)
        
        header = tk.Frame(backup_win, bg=ModernColors.PRIMARY, height=scale_value(80))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="Restore Backup", font=("Arial", scale_value(24), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        main_frame = tk.Frame(backup_win, bg=ModernColors.LIGHT)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(50), pady=scale_value(30))
        
        create_modern_label(main_frame, "Select a backup to restore:", font_size=16, bold=True).pack(pady=scale_value(20))
        
        backup_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT)
        backup_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = tk.Scrollbar(backup_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        backup_listbox = tk.Listbox(backup_frame, yscrollcommand=scrollbar.set, 
                                    font=("Arial", scale_value(12)), height=15)
        backups = sorted([d for d in os.listdir(BACKUP_DIR) if d.startswith("backup_")], reverse=True)
        for backup in backups:
            backup_listbox.insert(tk.END, backup)
        backup_listbox.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=backup_listbox.yview)
        
        def do_restore():
            selection = backup_listbox.curselection()
            if not selection:
                messagebox.showwarning("No Selection", "Please select a backup to restore.")
                return
            
            selected_backup = backup_listbox.get(selection[0])
            backup_path = os.path.join(BACKUP_DIR, selected_backup)
            
            confirm = messagebox.askyesno("Confirm Restore", 
                                         f"Restoring from {selected_backup} will overwrite current data. Continue?")
            if confirm:
                with safe_data_operation():
                    for file in [PRODUCTS_FILE, SALES_FILE, USERS_FILE, CATEGORIES_FILE, SERVICES_FILE]:
                        backup_file = os.path.join(backup_path, file)
                        if os.path.exists(backup_file):
                            shutil.copy2(backup_file, file)
                    load_data()
                messagebox.showinfo("Restore Complete", "Data restored successfully!")
                backup_win.destroy()
        
        btn_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT)
        btn_frame.pack(pady=scale_value(30))
        create_modern_button(btn_frame, "Restore Selected Backup", do_restore, ModernColors.SUCCESS, width=scale_value(300)).pack()
        
        return backup_win
    
    open_unique_window("restore_backup", create_restore_window)

# ---------- THEME MANAGEMENT ----------
def change_theme():
    def create_theme_window():
        theme_win = tk.Toplevel(root)
        theme_win.title("Change Theme")
        theme_win.geometry(f"{scale_value(600)}x{scale_value(550)}")
        theme_win.configure(bg=ModernColors.LIGHT)
        
        theme_win.update_idletasks()
        x = (theme_win.winfo_screenwidth() // 2) - (scale_value(600) // 2)
        y = (theme_win.winfo_screenheight() // 2) - (scale_value(550) // 2)
        theme_win.geometry(f'{scale_value(600)}x{scale_value(550)}+{x}+{y}')
        
        create_modern_label(theme_win, "🎨 Theme Settings", font_size=24, bold=True).pack(pady=scale_value(20))
        
        current_label = create_modern_label(theme_win, f"Current Theme: {current_theme.capitalize()}", 
                                            font_size=14, bold=True)
        current_label.pack(pady=scale_value(10))
        
        preview_frame = tk.Frame(theme_win, bg=ModernColors.LIGHT)
        preview_frame.pack(pady=scale_value(20))
        
        light_frame = tk.Frame(preview_frame, bg=ModernColors.LIGHT, relief="groove", bd=3, width=scale_value(250), height=scale_value(150))
        light_frame.pack(side=tk.LEFT, padx=scale_value(20))
        light_frame.pack_propagate(False)
        tk.Label(light_frame, text="☀️ LIGHT THEME", bg=ModernColors.LIGHT, fg=ModernColors.DARK, 
                 font=("Arial", scale_value(14), "bold")).pack(expand=True, pady=scale_value(20))
        tk.Label(light_frame, text="Bright and clean interface", bg=ModernColors.LIGHT, fg=ModernColors.SECONDARY).pack()
        
        dark_frame = tk.Frame(preview_frame, bg=ModernColors.DARK, relief="groove", bd=3, width=scale_value(250), height=scale_value(150))
        dark_frame.pack(side=tk.LEFT, padx=scale_value(20))
        dark_frame.pack_propagate(False)
        tk.Label(dark_frame, text="🌙 DARK THEME", bg=ModernColors.DARK, fg=ModernColors.LIGHT, 
                 font=("Arial", scale_value(14), "bold")).pack(expand=True, pady=scale_value(20))
        tk.Label(dark_frame, text="Easy on the eyes", bg=ModernColors.DARK, fg=ModernColors.LIGHT).pack()
        
        def set_theme(theme_name):
            global current_theme
            current_theme = theme_name
            save_theme_setting(theme_name)
            
            if theme_name == "dark":
                ctk.set_appearance_mode("dark")
            else:
                ctk.set_appearance_mode("light")
            
            messagebox.showinfo("Theme Changed", f"Theme changed to {theme_name.capitalize()}!\nChanges will take effect on next login.")
            theme_win.destroy()
        
        btn_frame = tk.Frame(theme_win, bg=ModernColors.LIGHT)
        btn_frame.pack(pady=scale_value(30))
        
        create_modern_button(btn_frame, "☀️ Apply Light Theme", lambda: set_theme("light"), 
                            ModernColors.INFO, width=scale_value(200), height=scale_value(50)).pack(side=tk.LEFT, padx=scale_value(15))
        create_modern_button(btn_frame, "🌙 Apply Dark Theme", lambda: set_theme("dark"), 
                            ModernColors.DARK, width=scale_value(200), height=scale_value(50)).pack(side=tk.LEFT, padx=scale_value(15))
        
        return theme_win
    
    open_unique_window("change_theme", create_theme_window)

# ---------- PRODUCT FUNCTIONS ----------
def find_product_by_barcode(barcode):
    for name, info in products.items():
        if info.get('barcode', '') == barcode:
            return name, info
    return None, None

def add_product_with_barcode():
    if current_user['role'] not in ['admin', 'manager']:
        messagebox.showerror("Access Denied", "Only admin and manager can add/update products!")
        return
    
    barcode = simpledialog.askstring("Barcode", "Enter product barcode:")
    if barcode:
        for name, info in products.items():
            if info.get('barcode') == barcode:
                messagebox.showerror("Error", f"Barcode {barcode} already exists for product: {name}")
                return
        add_product_gui(barcode=barcode)

# ---------- ADD PRODUCT GUI ----------
def add_product_gui(barcode=None):
    if current_user['role'] not in ['admin', 'manager']:
        messagebox.showerror("Access Denied", "Only admin and manager can add/update products!")
        return
    
    def create_add_window():
        add_win = tk.Toplevel(root)
        add_win.title("Add / Update Product")
        make_fullscreen(add_win)
        add_win.configure(bg=ModernColors.LIGHT)
        
        header = tk.Frame(add_win, bg=ModernColors.PRIMARY, height=scale_value(80))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="Add / Update Product", font=("Arial", scale_value(24), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        category_list = list(categories.keys())
        
        form_frame = tk.Frame(add_win, bg=ModernColors.LIGHT)
        form_frame.pack(padx=scale_value(50), pady=scale_value(30), fill=tk.BOTH, expand=True)
        
        fields_frame = tk.Frame(form_frame, bg=ModernColors.LIGHT)
        fields_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=scale_value(20))
        
        row = 0
        create_modern_label(fields_frame, "Product Name:", font_size=12, bold=True).grid(row=row, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
        name_entry = create_modern_entry(fields_frame, placeholder="Enter product name", width=scale_value(300))
        name_entry.grid(row=row, column=1, padx=scale_value(10), pady=scale_value(10), sticky="w")
        row += 1
        
        create_modern_label(fields_frame, f"Price ({CURRENCY_SYMBOL}):", font_size=12, bold=True).grid(row=row, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
        price_entry = create_modern_entry(fields_frame, placeholder="0.00", width=scale_value(300))
        price_entry.grid(row=row, column=1, padx=scale_value(10), pady=scale_value(10), sticky="w")
        row += 1
        
        create_modern_label(fields_frame, "Quantity to ADD:", font_size=12, bold=True).grid(row=row, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
        qty_entry = create_modern_entry(fields_frame, placeholder="0 (will add to existing stock)", width=scale_value(300))
        qty_entry.grid(row=row, column=1, padx=scale_value(10), pady=scale_value(10), sticky="w")
        
        stock_info_label = create_modern_label(fields_frame, "", font_size=10)
        stock_info_label.grid(row=row, column=2, padx=scale_value(10), pady=scale_value(10), sticky="w")
        row += 1
        
        create_modern_label(fields_frame, "Low Stock Threshold:", font_size=12, bold=True).grid(row=row, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
        threshold_entry = create_modern_entry(fields_frame, placeholder="5", width=scale_value(300))
        threshold_entry.insert(0, "5")
        threshold_entry.grid(row=row, column=1, padx=scale_value(10), pady=scale_value(10), sticky="w")
        row += 1
        
        create_modern_label(fields_frame, "Category:", font_size=12, bold=True).grid(row=row, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
        category_var = tk.StringVar()
        category_menu = ttk.Combobox(fields_frame, textvariable=category_var, values=category_list, width=scale_value(40))
        category_menu.grid(row=row, column=1, padx=scale_value(10), pady=scale_value(10), sticky="w")
        row += 1
        
        create_modern_label(fields_frame, "Barcode:", font_size=12, bold=True).grid(row=row, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
        barcode_entry = create_modern_entry(fields_frame, placeholder="Scan or enter barcode", width=scale_value(300))
        barcode_entry.grid(row=row, column=1, padx=scale_value(10), pady=scale_value(10), sticky="w")
        row += 1
        
        create_modern_label(fields_frame, "Product Image:", font_size=12, bold=True).grid(row=row, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
        img_path_var = tk.StringVar()
        img_entry = create_modern_entry(fields_frame, placeholder="Select image file", width=scale_value(250))
        img_entry.grid(row=row, column=1, padx=scale_value(10), pady=scale_value(10), sticky="w")
        
        def check_product_stock(*args):
            name = name_entry.get().strip()
            if name in products:
                current_qty = products[name]['quantity']
                stock_info_label.configure(text=f"Current stock: {current_qty}", text_color=ModernColors.INFO)
            else:
                stock_info_label.configure(text="New product", text_color=ModernColors.SUCCESS)
        
        name_entry.bind('<KeyRelease>', check_product_stock)
        current_image = [None]
        
        def upload_image():
            path = filedialog.askopenfilename(filetypes=[("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp")])
            if path:
                img_path_var.set(path)
                try:
                    if hasattr(preview_label, 'image'):
                        del preview_label.image
                    preview_img = Image.open(path)
                    preview_img.thumbnail((scale_value(150), scale_value(150)))
                    current_image[0] = ImageTk.PhotoImage(preview_img)
                    preview_label.config(image=current_image[0])
                except Exception as e:
                    print(f"Image preview error: {e}")
        
        browse_btn = create_modern_button(fields_frame, "Browse", upload_image, ModernColors.INFO, width=scale_value(100), height=scale_value(35))
        browse_btn.grid(row=row, column=2, padx=scale_value(5), pady=scale_value(10))
        
        preview_frame = tk.Frame(form_frame, bg=ModernColors.WHITE, relief="ridge", bd=2, width=scale_value(250), height=scale_value(250))
        preview_frame.pack(side=tk.RIGHT, padx=scale_value(20), pady=scale_value(10))
        preview_frame.pack_propagate(False)
        
        preview_label = tk.Label(preview_frame, text="No Image\n\nClick Browse\nto add image", 
                                 width=scale_value(25), height=scale_value(12), bg=ModernColors.WHITE, fg=ModernColors.SECONDARY,
                                 font=("Arial", scale_value(10)))
        preview_label.pack(expand=True)
        
        if barcode:
            barcode_entry.insert(0, barcode)
        
        def save_product():
            name = name_entry.get().strip()
            if not name:
                messagebox.showerror("Error", "Product name cannot be empty")
                return
            
            try:
                price = float(price_entry.get())
                if price < 0:
                    messagebox.showerror("Error", "Price cannot be negative")
                    return
            except ValueError:
                messagebox.showerror("Error", "Enter valid price")
                return
            
            try:
                qty_to_add = int(qty_entry.get())
                if qty_to_add < 0:
                    messagebox.showerror("Error", "Quantity cannot be negative")
                    return
            except ValueError:
                messagebox.showerror("Error", "Enter valid quantity")
                return
            
            try:
                threshold = int(threshold_entry.get())
                if threshold < 0:
                    messagebox.showerror("Error", "Threshold cannot be negative")
                    return
            except ValueError:
                messagebox.showerror("Error", "Enter valid threshold")
                return
            
            category = category_var.get() if category_var.get() else "Uncategorized"
            img_path = img_path_var.get() if img_path_var.get() else ""
            barcode_val = barcode_entry.get().strip() if barcode_entry.get() else ""
            
            if barcode_val:
                for existing_name, existing_info in products.items():
                    if existing_info.get('barcode') == barcode_val and existing_name != name:
                        messagebox.showerror("Error", f"Barcode {barcode_val} already exists for product: {existing_name}")
                        return
            
            if img_path:
                try:
                    img_path = os.path.relpath(img_path, os.path.dirname(__file__))
                except:
                    pass
            
            with safe_data_operation():
                if name in products:
                    old_quantity = products[name]['quantity']
                    new_quantity = old_quantity + qty_to_add
                    products[name] = {
                        "price": price,
                        "quantity": new_quantity,
                        "threshold": threshold,
                        "image": img_path if img_path else products[name].get('image', ''),
                        "category": category,
                        "barcode": barcode_val if barcode_val else products[name].get('barcode', ''),
                        "added_date": products[name].get('added_date', datetime.now().strftime("%Y-%m-%d"))
                    }
                    messagebox.showinfo("Success", f"{name} updated!\n\nOld stock: {old_quantity}\nAdded: {qty_to_add}\nNew stock: {new_quantity}")
                else:
                    if qty_to_add == 0:
                        if not messagebox.askyesno("Warning", "Quantity is 0. Are you sure you want to add this product with zero stock?"):
                            return
                    products[name] = {
                        "price": price,
                        "quantity": qty_to_add,
                        "threshold": threshold,
                        "image": img_path,
                        "category": category,
                        "barcode": barcode_val,
                        "added_date": datetime.now().strftime("%Y-%m-%d")
                    }
                    messagebox.showinfo("Success", f"{name} added successfully with stock: {qty_to_add}")
            
            add_win.destroy()
        
        btn_frame = tk.Frame(add_win, bg=ModernColors.LIGHT)
        btn_frame.pack(pady=scale_value(30))
        create_modern_button(btn_frame, "💾 Save Product", save_product, ModernColors.SUCCESS, width=scale_value(250), height=scale_value(50)).pack()
        
        return add_win
    
    open_unique_window("add_product", create_add_window)
    
# ---------- VIEW PRODUCTS GUI ----------
def view_products_gui():
    def create_view_window():
        view_win = tk.Toplevel(root)
        view_win.title("Products List")
        make_fullscreen(view_win)
        view_win.configure(bg=ModernColors.LIGHT)
        
        header = tk.Frame(view_win, bg=ModernColors.PRIMARY, height=scale_value(80))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="Product Inventory", font=("Arial", scale_value(24), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        main_frame = tk.Frame(view_win, bg=ModernColors.LIGHT)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(20), pady=scale_value(20))
        
        stats_frame = tk.Frame(main_frame, bg=ModernColors.PRIMARY_LIGHT, relief="ridge", bd=1)
        stats_frame.pack(fill=tk.X, pady=(0, scale_value(15)))
        
        total_products = len(products)
        low_stock_count = get_low_stock_count()
        out_of_stock = sum(1 for p in products.values() if p['quantity'] <= 0)
        
        stats_text = f"📊 Total Products: {total_products}  |  ⚠️ Low Stock: {low_stock_count}  |  ❌ Out of Stock: {out_of_stock}"
        stats_label = create_modern_label(stats_frame, stats_text, font_size=14, bold=True)
        stats_label.pack(pady=scale_value(15))
        
        filter_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT)
        filter_frame.pack(fill=tk.X, pady=(0, scale_value(15)))
        
        create_modern_label(filter_frame, "🔍 Search:", font_size=12).pack(side=tk.LEFT, padx=scale_value(5))
        search_var = tk.StringVar()
        search_entry = create_modern_entry(filter_frame, placeholder="Product name...", width=scale_value(250))
        search_entry.pack(side=tk.LEFT, padx=scale_value(5))
        
        create_modern_label(filter_frame, "📁 Category:", font_size=12).pack(side=tk.LEFT, padx=(scale_value(20), scale_value(5)))
        category_list = ["All"] + sorted(list(categories.keys()))
        category_filter = ttk.Combobox(filter_frame, values=category_list, width=scale_value(20))
        category_filter.set("All")
        category_filter.pack(side=tk.LEFT, padx=scale_value(5))
        
        create_modern_label(filter_frame, "⚠️ Status:", font_size=12).pack(side=tk.LEFT, padx=(scale_value(20), scale_value(5)))
        status_filter = ttk.Combobox(filter_frame, values=["All", "Low Stock", "Normal Stock", "Out of Stock"], width=scale_value(15))
        status_filter.set("All")
        status_filter.pack(side=tk.LEFT, padx=scale_value(5))
        
        tree_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        
        vsb = ttk.Scrollbar(tree_frame, orient="vertical")
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal")
        
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("Treeview", font=("Arial", scale_value(11)), rowheight=scale_value(30))
        style.configure("Treeview.Heading", font=("Arial", scale_value(12), "bold"))
        
        tree = ttk.Treeview(tree_frame, 
                            columns=("Name", "Price", "Stock", "Threshold", "Category", "Barcode", "Status"), 
                            show='headings',
                            yscrollcommand=vsb.set,
                            xscrollcommand=hsb.set,
                            height=25)
        
        vsb.config(command=tree.yview)
        hsb.config(command=tree.xview)
        
        tree.heading("Name", text="Product Name")
        tree.heading("Price", text=f"Price ({CURRENCY_SYMBOL})")
        tree.heading("Stock", text="Stock")
        tree.heading("Threshold", text="Threshold")
        tree.heading("Category", text="Category")
        tree.heading("Barcode", text="Barcode")
        tree.heading("Status", text="Status")
        
        tree.column("Name", width=scale_value(250))
        tree.column("Price", width=scale_value(100), anchor="center")
        tree.column("Stock", width=scale_value(80), anchor="center")
        tree.column("Threshold", width=scale_value(80), anchor="center")
        tree.column("Category", width=scale_value(150))
        tree.column("Barcode", width=scale_value(150))
        tree.column("Status", width=scale_value(120), anchor="center")
        
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        tree.tag_configure('low_stock', background=ModernColors.LOW_STOCK)
        tree.tag_configure('out_of_stock', background=ModernColors.OUT_OF_STOCK)
        tree.tag_configure('normal', background=ModernColors.NORMAL_STOCK)
        
        status_frame = tk.Frame(main_frame, bg=ModernColors.PRIMARY_LIGHT, relief="sunken", bd=1)
        status_frame.pack(fill=tk.X, pady=(scale_value(10), 0))
        status_label = tk.Label(status_frame, text="", font=("Arial", scale_value(11)), anchor="w", bg=ModernColors.PRIMARY_LIGHT)
        status_label.pack(fill=tk.X, padx=scale_value(15), pady=scale_value(8))
        
        def refresh_tree():
            for row in tree.get_children():
                tree.delete(row)
            
            search_term = search_var.get().lower()
            category = category_filter.get()
            status = status_filter.get()
            
            low_stock_items = []
            for name, info in products.items():
                if info['quantity'] <= 0:
                    stock_status = "Out of Stock"
                elif info['quantity'] <= info.get('threshold', 5):
                    stock_status = "Low Stock"
                    low_stock_items.append(name)
                else:
                    stock_status = "Normal Stock"
                
                if search_term and search_term not in name.lower():
                    continue
                if category != "All" and info.get('category', 'Uncategorized') != category:
                    continue
                if status != "All" and status != stock_status:
                    continue
                
                tag = 'normal'
                if info['quantity'] <= 0:
                    tag = 'out_of_stock'
                elif info['quantity'] <= info.get('threshold', 5):
                    tag = 'low_stock'
                
                if stock_status == "Low Stock":
                    status_display = "⚠️ Low Stock"
                elif stock_status == "Out of Stock":
                    status_display = "❌ Out of Stock"
                else:
                    status_display = "✅ In Stock"
                
                tree.insert("", tk.END, values=(
                    name, 
                    f"{info['price']:.2f}", 
                    info['quantity'], 
                    info.get('threshold', 5),
                    info.get('category', 'Uncategorized'),
                    info.get('barcode', ''),
                    status_display
                ), tags=(tag,))
            
            if low_stock_items:
                status_label.config(text=f"⚠️ Low Stock Alert: {len(low_stock_items)} product(s) low on stock! {', '.join(low_stock_items[:5])}{'...' if len(low_stock_items) > 5 else ''}")
                status_label.config(fg=ModernColors.WARNING)
            else:
                status_label.config(text="✅ All products have sufficient stock")
                status_label.config(fg=ModernColors.SUCCESS)
        
        search_var.trace_add('write', lambda *args: refresh_tree())
        category_filter.bind('<<ComboboxSelected>>', lambda e: refresh_tree())
        status_filter.bind('<<ComboboxSelected>>', lambda e: refresh_tree())
        
        refresh_tree()
        
        btn_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT)
        btn_frame.pack(pady=scale_value(15))
        
        export_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT)
        export_frame.pack(pady=scale_value(5))
        
        def export_products_excel():
            export_to_excel("products", products)
        
        def export_products_pdf():
            export_to_pdf("products", products)
        
        create_modern_button(export_frame, "📊 Export to Excel", export_products_excel, ModernColors.SUCCESS, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(export_frame, "📄 Export to PDF", export_products_pdf, ModernColors.DANGER, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(5))
        
        def delete_selected():
            if current_user['role'] not in ['admin', 'manager']:
                messagebox.showerror("Access Denied", "Only admin and manager can delete products!")
                return
            
            selected = tree.selection()
            if not selected:
                messagebox.showinfo("Info", "No product selected")
                return
            confirm = messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete {len(selected)} product(s)?")
            if confirm:
                backup_data_async()
                with safe_data_operation():
                    for item in selected:
                        values = tree.item(item)['values']
                        name = values[0]
                        if name in products:
                            del products[name]
                refresh_tree()
                messagebox.showinfo("Deleted", f"{len(selected)} product(s) deleted")
        
        def edit_selected():
            if current_user['role'] not in ['admin', 'manager']:
                messagebox.showerror("Access Denied", "Only admin and manager can edit products!")
                return
            
            selected = tree.selection()
            if not selected:
                messagebox.showinfo("Info", "No product selected")
                return
            
            for item in selected:
                values = tree.item(item)['values']
                name = values[0]
                product = products.get(name)
                if product:
                    edit_win = tk.Toplevel(view_win)
                    edit_win.title(f"Edit {name}")
                    edit_win.geometry(f"{scale_value(500)}x{scale_value(550)}")
                    edit_win.configure(bg=ModernColors.LIGHT)
                    
                    edit_win.update_idletasks()
                    x = (edit_win.winfo_screenwidth() // 2) - (scale_value(500) // 2)
                    y = (edit_win.winfo_screenheight() // 2) - (scale_value(500) // 2)
                    edit_win.geometry(f'{scale_value(500)}x{scale_value(550)}+{x}+{y}')
                    
                    create_modern_label(edit_win, f"✏️ Editing: {name}", font_size=18, bold=True).pack(pady=scale_value(20))
                    
                    form_frame = tk.Frame(edit_win, bg=ModernColors.LIGHT)
                    form_frame.pack(pady=scale_value(20), padx=scale_value(30))
                    
                    create_modern_label(form_frame, f"Price ({CURRENCY_SYMBOL}):", font_size=12).grid(row=0, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
                    price_entry = create_modern_entry(form_frame, width=scale_value(200))
                    price_entry.insert(0, product['price'])
                    price_entry.grid(row=0, column=1, padx=scale_value(10), pady=scale_value(10))
                    
                    create_modern_label(form_frame, "Quantity:", font_size=12).grid(row=1, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
                    qty_entry = create_modern_entry(form_frame, width=scale_value(200))
                    qty_entry.insert(0, product['quantity'])
                    qty_entry.grid(row=1, column=1, padx=scale_value(10), pady=scale_value(10))
                    
                    create_modern_label(form_frame, "Threshold:", font_size=12).grid(row=2, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
                    thresh_entry = create_modern_entry(form_frame, width=scale_value(200))
                    thresh_entry.insert(0, product['threshold'])
                    thresh_entry.grid(row=2, column=1, padx=scale_value(10), pady=scale_value(10))
                    
                    create_modern_label(form_frame, "Barcode:", font_size=12).grid(row=3, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
                    barcode_entry = create_modern_entry(form_frame, width=scale_value(200))
                    barcode_entry.insert(0, product.get('barcode', ''))
                    barcode_entry.grid(row=3, column=1, padx=scale_value(10), pady=scale_value(10))
                    
                    def save_edit():
                        try:
                            new_price = float(price_entry.get())
                            new_qty = int(qty_entry.get())
                            new_thresh = int(thresh_entry.get())
                            new_barcode = barcode_entry.get().strip()
                            
                            if new_price < 0 or new_qty < 0 or new_thresh < 0:
                                messagebox.showerror("Error", "Values cannot be negative!")
                                return
                            
                            if new_barcode:
                                for existing_name, existing_info in products.items():
                                    if existing_info.get('barcode') == new_barcode and existing_name != name:
                                        messagebox.showerror("Error", f"Barcode {new_barcode} already exists for product: {existing_name}")
                                        return
                            
                            with safe_data_operation():
                                product['price'] = new_price
                                product['quantity'] = new_qty
                                product['threshold'] = new_thresh
                                product['barcode'] = new_barcode
                            
                            refresh_tree()
                            edit_win.destroy()
                            messagebox.showinfo("Success", "Product updated successfully!")
                        except ValueError:
                            messagebox.showerror("Error", "Invalid input! Please enter valid numbers.")
                    
                    create_modern_button(edit_win, "💾 Save Changes", save_edit, ModernColors.SUCCESS, width=scale_value(200), height=scale_value(45)).pack(pady=scale_value(20))
        
        create_modern_button(btn_frame, "✏️ Edit Selected", edit_selected, ModernColors.WARNING, width=scale_value(140)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(btn_frame, "🗑️ Delete Selected", delete_selected, ModernColors.DANGER, width=scale_value(140)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(btn_frame, "🔄 Refresh", refresh_tree, ModernColors.INFO, width=scale_value(140)).pack(side=tk.LEFT, padx=scale_value(5))
        
        return view_win
    
    open_unique_window("view_products", create_view_window)

# ---------- EXPORT FUNCTIONS ----------
def export_to_excel(data_type, data):
    filename = filedialog.asksaveasfilename(
        defaultextension=".xlsx",
        filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
        initialfile=f"{data_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    )
    
    if not filename:
        return
    
    progress_win = tk.Toplevel(root)
    progress_win.title("Exporting...")
    progress_win.geometry(f"{scale_value(400)}x{scale_value(150)}")
    progress_win.configure(bg=ModernColors.LIGHT)
    
    progress_win.update_idletasks()
    x = (progress_win.winfo_screenwidth() // 2) - (scale_value(400) // 2)
    y = (progress_win.winfo_screenheight() // 2) - (scale_value(150) // 2)
    progress_win.geometry(f'{scale_value(400)}x{scale_value(150)}+{x}+{y}')
    
    tk.Label(progress_win, text=f"Exporting {data_type}...\nPlease wait", 
             font=("Arial", scale_value(12)), bg=ModernColors.LIGHT).pack(pady=scale_value(20))
    progress_bar = ttk.Progressbar(progress_win, mode='indeterminate')
    progress_bar.pack(pady=scale_value(10))
    progress_bar.start()
    
    def do_export():
        try:
            wb = Workbook()
            ws = wb.active
            ws.title = data_type
            
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color=ModernColors.PRIMARY[1:], end_color=ModernColors.PRIMARY[1:], fill_type="solid")
            header_alignment = Alignment(horizontal="center", vertical="center")
            
            if data_type == "products":
                ws.append(["Name", f"Price ({CURRENCY_SYMBOL})", "Quantity", "Threshold", "Category", "Barcode", "Added Date"])
                for name, info in products.items():
                    ws.append([name, info['price'], info['quantity'], info.get('threshold', 5), info.get('category', 'Uncategorized'), info.get('barcode', ''), info.get('added_date', '')])
                for column in ws.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    ws.column_dimensions[column_letter].width = adjusted_width
            
            elif data_type == "sales":
                ws.append(["Date", "Time", "Product", "Quantity", f"Total ({CURRENCY_SYMBOL})", "Cashier", "Payment Method"])
                for sale in data:
                    ws.append([sale.get('date', ''), sale.get('time', ''), sale.get('product', ''), sale.get('quantity', 0), sale.get('total', 0), sale.get('cashier', ''), sale.get('payment_method', 'Cash')])
                ws.append([])
                ws.append(["SUMMARY"])
                total_revenue = sum(s.get('total', 0) for s in data)
                ws.append(["Total Revenue", f"{CURRENCY_SYMBOL} {total_revenue:,.2f}"])
                ws.append(["Total Transactions", len(data)])
                ws.append(["Total Items Sold", sum(s.get('quantity', 0) for s in data)])
            
            for cell in ws[1]:
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
            
            wb.save(filename)
            progress_win.destroy()
            messagebox.showinfo("Export Complete", f"Data exported successfully to:\n{filename}")
        except Exception as e:
            progress_win.destroy()
            messagebox.showerror("Export Failed", f"Error: {str(e)}")
    
    threading.Thread(target=do_export, daemon=True).start()

def export_to_pdf(data_type, data):
    data_list = list(data.items() if isinstance(data, dict) else data)
    
    if len(data_list) > 100:
        if not messagebox.askyesno("Large Dataset", f"Only first 100 of {len(data_list)} items will be exported to PDF. Continue?"):
            return
    
    filename = filedialog.asksaveasfilename(
        defaultextension=".pdf",
        filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        initialfile=f"{data_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    
    if not filename:
        return
    
    try:
        doc = SimpleDocTemplate(filename, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []
        
        title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=24, textColor=colors.HexColor(ModernColors.PRIMARY[1:]), alignment=1, spaceAfter=30)
        story.append(Paragraph(f"PAMEX Beauty Shop - {data_type.title()} Report", title_style))
        story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
        story.append(Spacer(1, 20))
        
        if data_type == "products":
            table_data = [["Name", f"Price ({CURRENCY_SYMBOL})", "Stock", "Category"]]
            for name, info in data_list[:100]:
                table_data.append([name[:30], f"{info['price']:,.2f}", str(info['quantity']), info.get('category', 'Uncategorized')[:20]])
            table = Table(table_data)
            table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(ModernColors.PRIMARY[1:])), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('GRID', (0, 0), (-1, -1), 1, colors.black)]))
            story.append(table)
        
        elif data_type == "sales":
            table_data = [["Date", "Time", "Product", "Qty", f"Total ({CURRENCY_SYMBOL})", "Payment"]]
            for sale in data_list[:100]:
                table_data.append([sale.get('date', ''), sale.get('time', ''), sale.get('product', '')[:25], str(sale.get('quantity', 0)), f"{sale.get('total', 0):,.2f}", sale.get('payment_method', 'Cash')])
            total_revenue = sum(s.get('total', 0) for s in data_list)
            table_data.append(["", "", "", "TOTAL:", f"{total_revenue:,.2f}", ""])
            table = Table(table_data)
            table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(ModernColors.PRIMARY[1:])), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor(ModernColors.PRIMARY_LIGHT[1:])), ('GRID', (0, 0), (-1, -1), 1, colors.black)]))
            story.append(table)
        
        doc.build(story)
        messagebox.showinfo("Export Complete", f"PDF exported successfully to:\n{filename}")
    except Exception as e:
        messagebox.showerror("Export Failed", f"Error: {str(e)}")

# ---------- PRINTER FUNCTIONS ----------
def print_receipt(receipt_text):
    try:
        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8')
        temp_file.write(receipt_text)
        temp_file.close()
        
        if platform.system() == "Windows":
            os.startfile(temp_file.name)
        elif platform.system() == "Darwin":
            os.system(f"open {temp_file.name}")
        else:
            os.system(f"xdg-open {temp_file.name}")
        
        messagebox.showinfo("Print", "Receipt opened in text editor. Use File > Print to print.")
    except Exception as e:
        messagebox.showerror("Print Error", f"Could not open receipt: {str(e)}")

def print_to_thermal_printer(receipt_text):
    if platform.system() == "Windows":
        try:
            import win32print
            printer_name = win32print.GetDefaultPrinter()
            hprinter = win32print.OpenPrinter(printer_name)
            try:
                win32print.StartDocPrinter(hprinter, 1, ("Receipt", None, "RAW"))
                win32print.StartPagePrinter(hprinter)
                win32print.WritePrinter(hprinter, receipt_text.encode('utf-8'))
                win32print.EndPagePrinter(hprinter)
                win32print.EndDocPrinter(hprinter)
            finally:
                win32print.ClosePrinter(hprinter)
            messagebox.showinfo("Print", "Receipt sent to printer!")
            return True
        except ImportError:
            pass
        except Exception as e:
            messagebox.showerror("Print Error", f"Could not print: {str(e)}\n\nSaving to file instead.")
    
    print_receipt(receipt_text)
    return False

# ---------- SERVICES MODULE ----------
def process_services():
    selected_services = []
    services_total = 0
    
    def create_services_window():
        nonlocal selected_services, services_total
        
        services_win = tk.Toplevel(root)
        services_win.title("Book Services")
        make_fullscreen(services_win)
        services_win.configure(bg=ModernColors.LIGHT)
        
        header = tk.Frame(services_win, bg=ModernColors.PRIMARY, height=scale_value(80))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="💅 Book Services", font=("Arial", scale_value(24), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        main_frame = tk.Frame(services_win, bg=ModernColors.LIGHT)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(20), pady=scale_value(20))
        
        left_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT, relief="groove", bd=1)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, scale_value(10)))
        
        tk.Label(left_frame, text="📋 Available Services", font=("Arial", scale_value(16), "bold"),
                 bg=ModernColors.LIGHT).pack(pady=scale_value(10))
        
        services_frame = tk.Frame(left_frame, bg=ModernColors.LIGHT)
        services_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(15), pady=scale_value(10))
        
        canvas = tk.Canvas(services_frame, bg=ModernColors.LIGHT, highlightthickness=0)
        scrollbar = ttk.Scrollbar(services_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=ModernColors.LIGHT)
        
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        service_vars = {}
        for item_no, service in services.items():
            var = tk.BooleanVar()
            service_vars[item_no] = var
            frame = tk.Frame(scrollable_frame, bg=ModernColors.LIGHT)
            frame.pack(fill=tk.X, pady=scale_value(5))
            
            chk = tk.Checkbutton(frame, variable=var, bg=ModernColors.LIGHT, font=("Arial", scale_value(12)))
            chk.pack(side=tk.LEFT)
            
            tk.Label(frame, text=f"{item_no}. {service['name']} - {CURRENCY_SYMBOL}{service['price']:,.2f}",
                     bg=ModernColors.LIGHT, font=("Arial", scale_value(12))).pack(side=tk.LEFT, padx=scale_value(10))
        
        quick_frame = tk.Frame(left_frame, bg=ModernColors.PRIMARY_LIGHT, relief="ridge", bd=1)
        quick_frame.pack(fill=tk.X, padx=scale_value(15), pady=scale_value(15))
        
        tk.Label(quick_frame, text="⚡ Quick Select (Enter item numbers separated by commas):",
                 bg=ModernColors.PRIMARY_LIGHT, font=("Arial", scale_value(11))).pack(pady=scale_value(5))
        
        quick_entry = create_modern_entry(quick_frame, placeholder="e.g., 1,3,5,7", width=scale_value(300))
        quick_entry.pack(pady=scale_value(5), padx=scale_value(10))
        
        def quick_select():
            numbers = quick_entry.get().strip()
            if numbers:
                for num in numbers.split(','):
                    num = num.strip()
                    if num in service_vars:
                        service_vars[num].set(True)
                quick_entry.delete(0, tk.END)
        
        create_modern_button(quick_frame, "Quick Select", quick_select, ModernColors.INFO, width=scale_value(120), height=scale_value(35)).pack(pady=scale_value(5))
        
        right_frame = tk.Frame(main_frame, bg=ModernColors.PRIMARY_LIGHT, relief="groove", bd=2)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        tk.Label(right_frame, text="📝 Selected Services", font=("Arial", scale_value(16), "bold"),
                 bg=ModernColors.PRIMARY_LIGHT, fg=ModernColors.PRIMARY).pack(pady=scale_value(15))
        
        summary_text = tk.Text(right_frame, width=45, height=15, font=("Courier", scale_value(11)),
                               bg=ModernColors.WHITE, relief="solid", bd=1)
        summary_text.pack(padx=scale_value(15), pady=scale_value(10), fill=tk.BOTH, expand=True)
        
        total_var = tk.StringVar(value=f"Total: {CURRENCY_SYMBOL}0.00")
        total_label = tk.Label(right_frame, textvariable=total_var, font=("Arial", scale_value(16), "bold"),
                               bg=ModernColors.PRIMARY_LIGHT, fg=ModernColors.SUCCESS)
        total_label.pack(pady=scale_value(10))
        
        def update_summary():
            nonlocal selected_services, services_total
            summary_text.delete(1.0, tk.END)
            total = 0
            selected = []
            for item_no, var in service_vars.items():
                if var.get():
                    service = services[item_no]
                    price = service['price']
                    total += price
                    selected.append(item_no)
                    summary_text.insert(tk.END, f"{item_no}. {service['name']:<20} {CURRENCY_SYMBOL}{price:>8,.2f}\n")
            summary_text.insert(tk.END, f"\n{'-'*40}\n")
            summary_text.insert(tk.END, f"{'TOTAL':>32} {CURRENCY_SYMBOL}{total:>8,.2f}\n")
            total_var.set(f"Total: {CURRENCY_SYMBOL}{total:.2f}")
            selected_services = selected
            services_total = total
        
        def on_check_change(*args):
            update_summary()
        
        for var in service_vars.values():
            var.trace_add('write', on_check_change)
        
        def clear_all():
            for var in service_vars.values():
                var.set(False)
            quick_entry.delete(0, tk.END)
        
        def select_all():
            for var in service_vars.values():
                var.set(True)
        
        def continue_to_payment():
            if not selected_services:
                messagebox.showwarning("No Selection", "Please select at least one service.")
                return
            
            add_products = messagebox.askyesno("Add Products", 
                                               "Does the customer also want to purchase products?\n\n"
                                               "Yes - Go to product selection\n"
                                               "No - Proceed to payment for services only")
            
            if add_products:
                services_win.destroy()
                record_sale_with_services(selected_services, services_total)
            else:
                process_service_payment(selected_services, services_total, services_win)
        
        def process_service_payment(selected, total, window):
            receipt_lines = []
            receipt_lines.append("="*45)
            receipt_lines.append("     PAMEX BEAUTY SHOP")
            receipt_lines.append("        SERVICES RECEIPT")
            receipt_lines.append("="*45)
            receipt_lines.append(f"Cashier: {current_user['name']}")
            receipt_lines.append(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            receipt_lines.append("-"*45)
            receipt_lines.append(f"{'Service':<30} {'Price':>10}")
            receipt_lines.append("-"*45)
            
            service_details = []
            for item_no in selected:
                service = services[item_no]
                receipt_lines.append(f"{service['name']:<30} {CURRENCY_SYMBOL}{service['price']:>8,.2f}")
                service_details.append(f"{service['name']} - {CURRENCY_SYMBOL}{service['price']:,.2f}")
            
            receipt_lines.append("-"*45)
            receipt_lines.append(f"{'TOTAL':>30} {CURRENCY_SYMBOL}{total:>8,.2f}")
            receipt_lines.append("="*45)
            receipt_lines.append("     Thank you for your service!")
            receipt_lines.append("     Please come again!")
            receipt_lines.append("="*45)
            
            receipt_text = "\n".join(receipt_lines)
            
            with safe_data_operation():
                sales.append({
                    "type": "services",
                    "services": service_details,
                    "total": total,
                    "date": date.today().isoformat(),
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "cashier": current_user['username'],
                    "payment_method": "Cash"
                })
            
            receipt_win = tk.Toplevel(window)
            receipt_win.title("Services Receipt")
            receipt_win.geometry(f"{scale_value(550)}x{scale_value(600)}")
            receipt_win.configure(bg=ModernColors.LIGHT)
            
            receipt_win.update_idletasks()
            x = (receipt_win.winfo_screenwidth() // 2) - (scale_value(550) // 2)
            y = (receipt_win.winfo_screenheight() // 2) - (scale_value(600) // 2)
            receipt_win.geometry(f'{scale_value(550)}x{scale_value(600)}+{x}+{y}')
            
            create_modern_label(receipt_win, "🧾 SERVICE RECEIPT", font_size=18, bold=True).pack(pady=scale_value(12))
            
            receipt_display = tk.Text(receipt_win, font=("Courier", scale_value(10)), width=65, height=28,
                                      bg=ModernColors.WHITE, relief="solid", bd=1)
            receipt_display.pack(padx=scale_value(20), pady=scale_value(10), fill=tk.BOTH, expand=True)
            receipt_display.insert(tk.END, receipt_text)
            receipt_display.config(state="disabled")
            
            btn_frame = tk.Frame(receipt_win, bg=ModernColors.LIGHT)
            btn_frame.pack(pady=scale_value(15))
            
            def print_receipt_file():
                filename = f"service_receipt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                with open(filename, "w", encoding='utf-8') as f:
                    f.write(receipt_text)
                messagebox.showinfo("Receipt Saved", f"Receipt saved as {filename}")
                receipt_win.destroy()
                window.destroy()
            
            def print_to_printer():
                print_to_thermal_printer(receipt_text)
                receipt_win.destroy()
                window.destroy()
            
            create_modern_button(btn_frame, "💾 Save Receipt", print_receipt_file, ModernColors.SUCCESS, width=scale_value(140)).pack(side=tk.LEFT, padx=scale_value(10))
            create_modern_button(btn_frame, "🖨️ Print Receipt", print_to_printer, ModernColors.INFO, width=scale_value(140)).pack(side=tk.LEFT, padx=scale_value(10))
        
        btn_frame = tk.Frame(right_frame, bg=ModernColors.PRIMARY_LIGHT)
        btn_frame.pack(pady=scale_value(15))
        
        create_modern_button(btn_frame, "Select All", select_all, ModernColors.INFO, width=scale_value(100), height=scale_value(40)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(btn_frame, "Clear All", clear_all, ModernColors.WARNING, width=scale_value(100), height=scale_value(40)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(btn_frame, "Continue", continue_to_payment, ModernColors.SUCCESS, width=scale_value(120), height=scale_value(45)).pack(side=tk.LEFT, padx=scale_value(10))
        
        update_summary()
        return services_win
    
    open_unique_window("services", create_services_window)

def record_sale_with_services(selected_services_list, services_total):
    sale_items = {}
    payment_method = tk.StringVar(value="Cash")
    sale_lock = threading.Lock()
    selected_services = selected_services_list
    pre_services_total = services_total
    
    def create_sale_window():
        sale_win = tk.Toplevel(root)
        sale_win.title("Record Sale - PAMEX Beauty Shop")
        make_fullscreen(sale_win)
        sale_win.configure(bg=ModernColors.LIGHT)
        
        header_color = "#FF6B6B" if current_user['role'] == 'cashier' else ModernColors.PRIMARY
        header = tk.Frame(sale_win, bg=header_color, height=scale_value(80))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        
        sale_title = "💰💰 RECORD SALE 💰💰" if current_user['role'] == 'cashier' else "💰 Record Customer Purchase"
        tk.Label(header, text=sale_title, font=("Arial", scale_value(24), "bold"),
                 bg=header_color, fg=ModernColors.WHITE).pack(expand=True)
        
        status_frame = tk.Frame(sale_win, bg=ModernColors.PRIMARY_LIGHT, relief="ridge", bd=1)
        status_frame.pack(fill=tk.X, padx=scale_value(10), pady=scale_value(5))
        
        def update_status_label():
            low_stock_items = get_low_stock_items()
            if low_stock_items:
                status_text = f"⚠️ Low Stock Alert: {', '.join(low_stock_items[:5])}{'...' if len(low_stock_items) > 5 else ''}"
                status_color = ModernColors.WARNING
            else:
                status_text = "✅ All products have sufficient stock"
                status_color = ModernColors.SUCCESS
            status_label.config(text=status_text, fg=status_color)
        
        status_label = tk.Label(status_frame, text="", font=("Arial", scale_value(11)), 
                                bg=ModernColors.PRIMARY_LIGHT, anchor="w")
        status_label.pack(fill=tk.X, padx=scale_value(15), pady=scale_value(8))
        update_status_label()
        
        if selected_services:
            services_frame = tk.Frame(sale_win, bg=ModernColors.PRIMARY_LIGHT, relief="ridge", bd=1)
            services_frame.pack(fill=tk.X, padx=scale_value(10), pady=scale_value(5))
            
            tk.Label(services_frame, text="💅 Selected Services:", font=("Arial", scale_value(12), "bold"),
                     bg=ModernColors.PRIMARY_LIGHT).pack(side=tk.LEFT, padx=scale_value(15), pady=scale_value(8))
            
            services_text = ""
            for item_no in selected_services:
                service = services[item_no]
                services_text += f"{service['name']} ({CURRENCY_SYMBOL}{service['price']:,.2f})  "
            
            tk.Label(services_frame, text=services_text, font=("Arial", scale_value(11)),
                     bg=ModernColors.PRIMARY_LIGHT).pack(side=tk.LEFT, padx=scale_value(10), pady=scale_value(8))
            
            tk.Label(services_frame, text=f"Services Total: {CURRENCY_SYMBOL}{pre_services_total:,.2f}",
                     font=("Arial", scale_value(11), "bold"), bg=ModernColors.PRIMARY_LIGHT,
                     fg=ModernColors.SUCCESS).pack(side=tk.RIGHT, padx=scale_value(15), pady=scale_value(8))
        
        barcode_frame = tk.Frame(sale_win, bg=ModernColors.PRIMARY_LIGHT, relief="ridge", bd=2)
        barcode_frame.pack(fill=tk.X, padx=scale_value(10), pady=scale_value(5))
        
        tk.Label(barcode_frame, text="🔍 Barcode Scanner:", font=("Arial", scale_value(13), "bold"), 
                 bg=ModernColors.PRIMARY_LIGHT).pack(side=tk.LEFT, padx=scale_value(15))
        barcode_entry = tk.Entry(barcode_frame, font=("Arial", scale_value(14)), width=30, relief="solid", bd=1)
        barcode_entry.pack(side=tk.LEFT, padx=scale_value(10), pady=scale_value(8))
        tk.Label(barcode_frame, text="(Scan or type barcode, then press Enter)", 
                 bg=ModernColors.PRIMARY_LIGHT, fg=ModernColors.SECONDARY).pack(side=tk.LEFT, padx=scale_value(10))
        
        def process_barcode(event=None):
            barcode = barcode_entry.get().strip()
            if barcode:
                name, product = find_product_by_barcode(barcode)
                if name and product:
                    if product['quantity'] <= 0:
                        messagebox.showwarning("Out of Stock", f"{name} is out of stock.")
                    else:
                        qty_str = simpledialog.askstring("Quantity", f"Enter quantity for {name}:\n(Stock available: {product['quantity']})")
                        if qty_str:
                            try:
                                qty = int(qty_str)
                                if 0 < qty <= product['quantity']:
                                    with sale_lock:
                                        sale_items[name] = sale_items.get(name, 0) + qty
                                    refresh_summary()
                                    refresh_products()
                                    update_status_label()
                                    barcode_entry.delete(0, tk.END)
                                else:
                                    messagebox.showerror("Error", f"Invalid quantity! Available: {product['quantity']}")
                            except ValueError:
                                messagebox.showerror("Error", "Invalid quantity!")
                else:
                    if messagebox.askyesno("Product Not Found", f"Barcode {barcode} not found. Add new product?"):
                        add_product_gui(barcode=barcode)
                    barcode_entry.delete(0, tk.END)
        
        barcode_entry.bind('<Return>', process_barcode)
        
        content_frame = tk.Frame(sale_win, bg=ModernColors.LIGHT)
        content_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(10), pady=scale_value(10))
        
        left_frame = tk.Frame(content_frame, bg=ModernColors.LIGHT)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, scale_value(10)))
        
        search_frame = tk.Frame(left_frame, bg=ModernColors.LIGHT)
        search_frame.pack(fill=tk.X, pady=(0, scale_value(10)))
        
        tk.Label(search_frame, text="🔍 Search:", bg=ModernColors.LIGHT, font=("Arial", scale_value(11))).pack(side=tk.LEFT, padx=scale_value(5))
        search_var = tk.StringVar()
        search_entry = tk.Entry(search_frame, textvariable=search_var, width=30, font=("Arial", scale_value(11)))
        search_entry.pack(side=tk.LEFT, padx=scale_value(5))
        
        tk.Label(search_frame, text="📁 Category:", bg=ModernColors.LIGHT, font=("Arial", scale_value(11))).pack(side=tk.LEFT, padx=(scale_value(20), scale_value(5)))
        category_list = ["All"] + sorted(list(categories.keys()))
        category_filter = ttk.Combobox(search_frame, values=category_list, width=scale_value(20))
        category_filter.set("All")
        category_filter.pack(side=tk.LEFT, padx=scale_value(5))
        
        product_tree_frame = tk.Frame(left_frame)
        product_tree_frame.pack(fill=tk.BOTH, expand=True)
        
        product_scroll = ttk.Scrollbar(product_tree_frame, orient="vertical")
        product_tree = ttk.Treeview(product_tree_frame, columns=("Name", "Price", "Stock", "Category"), 
                                     show='headings', height=20, yscrollcommand=product_scroll.set)
        product_scroll.config(command=product_tree.yview)
        
        product_tree.heading("Name", text="Product Name")
        product_tree.heading("Price", text=f"Price ({CURRENCY_SYMBOL})")
        product_tree.heading("Stock", text="Stock")
        product_tree.heading("Category", text="Category")
        
        product_tree.column("Name", width=scale_value(300))
        product_tree.column("Price", width=scale_value(120), anchor="center")
        product_tree.column("Stock", width=scale_value(100), anchor="center")
        product_tree.column("Category", width=scale_value(150))
        
        product_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        product_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        product_tree.tag_configure('low_stock', background=ModernColors.LOW_STOCK)
        product_tree.tag_configure('out_of_stock', background=ModernColors.OUT_OF_STOCK)
        
        def refresh_products():
            for item in product_tree.get_children():
                product_tree.delete(item)
            
            search_term = search_var.get().lower()
            category = category_filter.get()
            
            with data_lock:
                for name, info in products.items():
                    if search_term and search_term not in name.lower():
                        continue
                    if category != "All" and info.get('category', 'Uncategorized') != category:
                        continue
                    
                    tag = ''
                    if info['quantity'] <= 0:
                        tag = 'out_of_stock'
                    elif info['quantity'] <= info.get('threshold', 5):
                        tag = 'low_stock'
                    
                    product_tree.insert("", tk.END, values=(name, f"{CURRENCY_SYMBOL}{info['price']}", info['quantity'], info.get('category', 'Uncategorized')), tags=(tag,))
        
        refresh_products()
        search_var.trace_add('write', lambda *args: refresh_products())
        category_filter.bind('<<ComboboxSelected>>', lambda e: refresh_products())
        
        right_frame = tk.Frame(content_frame, bg=ModernColors.PRIMARY_LIGHT, relief="groove", bd=2, width=scale_value(500))
        right_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(scale_value(10), 0))
        right_frame.pack_propagate(False)
        
        tk.Label(right_frame, text="🛒 SALE SUMMARY", font=("Arial", scale_value(20), "bold"), 
                 bg=ModernColors.PRIMARY_LIGHT, fg=ModernColors.PRIMARY).pack(pady=scale_value(15))
        
        summary_text = tk.Text(right_frame, width=50, height=18, font=("Courier", scale_value(11)), bg=ModernColors.WHITE, relief="solid", bd=1)
        summary_text.pack(padx=scale_value(15), pady=scale_value(10), fill=tk.BOTH, expand=True)
        
        total_var = tk.StringVar(value=f"Total: {CURRENCY_SYMBOL}{pre_services_total:.2f}")
        total_label = tk.Label(right_frame, textvariable=total_var, font=("Arial", scale_value(18), "bold"), 
                                bg=ModernColors.PRIMARY_LIGHT, fg=ModernColors.SUCCESS)
        total_label.pack(pady=scale_value(5))
        
        payment_frame = tk.Frame(right_frame, bg=ModernColors.PRIMARY_LIGHT)
        payment_frame.pack(pady=scale_value(10))
        tk.Label(payment_frame, text="💳 Payment Method:", font=("Arial", scale_value(12)), 
                 bg=ModernColors.PRIMARY_LIGHT).pack(side=tk.LEFT, padx=scale_value(5))
        payment_options = ["Cash", "M-Pesa", "Card", "Bank Transfer", "Credit"]
        payment_menu = ttk.Combobox(payment_frame, textvariable=payment_method, values=payment_options, width=scale_value(15))
        payment_menu.pack(side=tk.LEFT, padx=scale_value(5))
        
        def refresh_summary():
            summary_text.delete(1.0, tk.END)
            total = pre_services_total
            
            if selected_services:
                summary_text.insert(tk.END, "💅 SERVICES:\n")
                for item_no in selected_services:
                    service = services[item_no]
                    summary_text.insert(tk.END, f"   {service['name']:<25} {CURRENCY_SYMBOL}{service['price']:>8,.2f}\n")
                summary_text.insert(tk.END, f"\n{'-'*45}\n")
            
            if sale_items:
                summary_text.insert(tk.END, "📦 PRODUCTS:\n")
                with data_lock:
                    for name, qty in sale_items.items():
                        if name in products:
                            price = products[name]['price']
                            subtotal = price * qty
                            total += subtotal
                            summary_text.insert(tk.END, f"   {name[:25]:25} x{qty:3} = {CURRENCY_SYMBOL}{subtotal:>8,.2f}\n")
            
            summary_text.insert(tk.END, f"\n{'='*45}\n")
            summary_text.insert(tk.END, f"{'TOTAL':>36} {CURRENCY_SYMBOL}{total:>8,.2f}\n")
            total_var.set(f"Total: {CURRENCY_SYMBOL}{total:.2f}")
        
        def add_to_sale():
            selected = product_tree.selection()
            if not selected:
                messagebox.showinfo("Info", "Select a product first")
                return
            
            for item in selected:
                name = product_tree.item(item)['values'][0]
                with data_lock:
                    if name not in products:
                        continue
                    if products[name]['quantity'] <= 0:
                        messagebox.showwarning("Out of Stock", f"{name} is out of stock.")
                        continue
                    available = products[name]['quantity']
                
                qty_str = simpledialog.askstring("Quantity", f"Enter quantity for {name}:\n(Stock available: {available})")
                if not qty_str:
                    continue
                
                try:
                    qty = int(qty_str)
                except ValueError:
                    messagebox.showerror("Error", "Enter a valid number")
                    continue
                
                if qty <= 0:
                    messagebox.showerror("Error", "Quantity must be greater than 0")
                    continue
                
                if qty > available:
                    messagebox.showerror("Error", f"Only {available} in stock!")
                    continue
                
                with sale_lock:
                    sale_items[name] = sale_items.get(name, 0) + qty
            
            refresh_summary()
            refresh_products()
            update_status_label()
        
        def remove_from_sale():
            if not sale_items:
                messagebox.showinfo("Info", "No items in cart")
                return
            
            remove_win = tk.Toplevel(sale_win)
            remove_win.title("Remove Items")
            remove_win.geometry(f"{scale_value(400)}x{scale_value(500)}")
            remove_win.configure(bg=ModernColors.LIGHT)
            
            remove_win.update_idletasks()
            x = (remove_win.winfo_screenwidth() // 2) - (scale_value(400) // 2)
            y = (remove_win.winfo_screenheight() // 2) - (scale_value(400) // 2)
            remove_win.geometry(f'{scale_value(400)}x{scale_value(500)}+{x}+{y}')
            
            tk.Label(remove_win, text="Select item to remove:", font=("Arial", scale_value(14), "bold"), 
                     bg=ModernColors.LIGHT).pack(pady=scale_value(15))
            
            items_listbox = tk.Listbox(remove_win, height=15, font=("Arial", scale_value(11)))
            for name, qty in sale_items.items():
                items_listbox.insert(tk.END, f"{name} - {qty} pcs")
            items_listbox.pack(fill=tk.BOTH, expand=True, padx=scale_value(20), pady=scale_value(10))
            
            def do_remove():
                selection = items_listbox.curselection()
                if not selection:
                    return
                
                selected_item = items_listbox.get(selection[0])
                name = selected_item.split(" - ")[0]
                
                qty_str = simpledialog.askstring("Quantity", f"Enter quantity to remove (max {sale_items[name]}):")
                if qty_str:
                    try:
                        qty = int(qty_str)
                        if 0 < qty <= sale_items[name]:
                            with sale_lock:
                                sale_items[name] -= qty
                                if sale_items[name] == 0:
                                    del sale_items[name]
                            refresh_summary()
                            refresh_products()
                            update_status_label()
                            remove_win.destroy()
                        else:
                            messagebox.showerror("Error", "Invalid quantity!")
                    except ValueError:
                        messagebox.showerror("Error", "Invalid input!")
            
            create_modern_button(remove_win, "Remove Item", do_remove, ModernColors.DANGER, width=scale_value(200)).pack(pady=scale_value(20))
        
        def finish_sale():
            total = pre_services_total
            
            with data_lock:
                for name, qty in sale_items.items():
                    if name not in products:
                        messagebox.showerror("Error", f"Product {name} no longer exists!")
                        return
                    if products[name]['quantity'] < qty:
                        messagebox.showerror("Error", f"Insufficient stock for {name}. Available: {products[name]['quantity']}")
                        return
            
            receipt_lines = []
            receipt_lines.append("="*50)
            receipt_lines.append("     PAMEX BEAUTY SHOP")
            receipt_lines.append("="*50)
            receipt_lines.append(f"Cashier: {current_user['name']}")
            receipt_lines.append(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            receipt_lines.append(f"Payment: {payment_method.get()}")
            receipt_lines.append("-"*50)
            
            if selected_services:
                receipt_lines.append("💅 SERVICES:")
                for item_no in selected_services:
                    service = services[item_no]
                    receipt_lines.append(f"   {service['name']:<35} {CURRENCY_SYMBOL}{service['price']:>8,.2f}")
                receipt_lines.append("-"*50)
            
            if sale_items:
                receipt_lines.append("📦 PRODUCTS:")
                receipt_lines.append(f"{'Item':<30} {'Qty':>5} {'Price':>8} {'Total':>8}")
                receipt_lines.append("-"*50)
            
            new_sales = []
            
            with safe_data_operation():
                if selected_services:
                    service_details = []
                    for item_no in selected_services:
                        service = services[item_no]
                        service_details.append(f"{service['name']} - {CURRENCY_SYMBOL}{service['price']:,.2f}")
                    
                    new_sales.append({
                        "type": "services",
                        "services": service_details,
                        "total": pre_services_total,
                        "date": date.today().isoformat(),
                        "time": datetime.now().strftime("%H:%M:%S"),
                        "cashier": current_user['username'],
                        "payment_method": payment_method.get()
                    })
                
                for name, qty in sale_items.items():
                    if name in products:
                        price = products[name]['price']
                        subtotal = price * qty
                        total += subtotal
                        receipt_lines.append(f"{name[:30]:30} {qty:5d} {CURRENCY_SYMBOL}{price:7.2f} {CURRENCY_SYMBOL}{subtotal:7.2f}")
                        new_sales.append({
                            "type": "product",
                            "product": name, 
                            "quantity": qty, 
                            "total": price * qty, 
                            "date": date.today().isoformat(),
                            "time": datetime.now().strftime("%H:%M:%S"),
                            "cashier": current_user['username'],
                            "payment_method": payment_method.get()
                        })
                        products[name]['quantity'] -= qty
                
                sales.extend(new_sales)
            
            receipt_lines.append("-"*50)
            receipt_lines.append(f"{'TOTAL':>38} {CURRENCY_SYMBOL}{total:10.2f}")
            receipt_lines.append("="*50)
            receipt_lines.append("     Thank you for shopping!")
            receipt_lines.append("     Please come again!")
            receipt_lines.append("="*50)
            
            receipt_text = "\n".join(receipt_lines)
            
            with sale_lock:
                sale_items.clear()
            
            receipt_win = tk.Toplevel(sale_win)
            receipt_win.title("Receipt")
            receipt_win.geometry(f"{scale_value(600)}x{scale_value(750)}")
            receipt_win.configure(bg=ModernColors.LIGHT)
            
            receipt_win.update_idletasks()
            x = (receipt_win.winfo_screenwidth() // 2) - (scale_value(600) // 2)
            y = (receipt_win.winfo_screenheight() // 2) - (scale_value(750) // 2)
            receipt_win.geometry(f'{scale_value(600)}x{scale_value(750)}+{x}+{y}')
            
            create_modern_label(receipt_win, "🧾 SALE RECEIPT", font_size=20, bold=True).pack(pady=scale_value(15))
            
            receipt_display = tk.Text(receipt_win, font=("Courier", scale_value(10)), width=70, height=35, bg=ModernColors.WHITE, relief="solid", bd=1)
            receipt_display.pack(padx=scale_value(20), pady=scale_value(10), fill=tk.BOTH, expand=True)
            receipt_display.insert(tk.END, receipt_text)
            receipt_display.config(state="disabled")
            
            btn_frame = tk.Frame(receipt_win, bg=ModernColors.LIGHT)
            btn_frame.pack(pady=scale_value(15))
            
            def print_receipt_file():
                filename = f"receipt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                with open(filename, "w", encoding='utf-8') as f:
                    f.write(receipt_text)
                messagebox.showinfo("Receipt Saved", f"Receipt saved as {filename}")
                receipt_win.destroy()
                sale_win.destroy()
            
            def print_to_printer():
                print_to_thermal_printer(receipt_text)
                receipt_win.destroy()
                sale_win.destroy()
            
            create_modern_button(btn_frame, "💾 Save Receipt", print_receipt_file, ModernColors.SUCCESS, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))
            create_modern_button(btn_frame, "🖨️ Print Receipt", print_to_printer, ModernColors.INFO, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))
        
        action_frame = tk.Frame(right_frame, bg=ModernColors.PRIMARY_LIGHT)
        action_frame.pack(pady=scale_value(15))
        
        create_modern_button(action_frame, "➕ Add to Sale", add_to_sale, ModernColors.SUCCESS, width=scale_value(140), height=scale_value(45)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(action_frame, "➖ Remove Item", remove_from_sale, ModernColors.WARNING, width=scale_value(140), height=scale_value(45)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(action_frame, "✅ Complete Sale", finish_sale, "#FF6B6B" if current_user['role'] == 'cashier' else ModernColors.PRIMARY, width=scale_value(140), height=scale_value(45)).pack(side=tk.LEFT, padx=scale_value(5))
        
        refresh_summary()
        return sale_win
    
    open_unique_window("record_sale", create_sale_window)

def record_sale_gui():
    record_sale_with_services([], 0)

# ---------- CATEGORY MANAGEMENT ----------
def manage_categories():
    if current_user['role'] not in ['admin', 'manager']:
        messagebox.showerror("Access Denied", "Only admin and manager can manage categories!")
        return
    
    def create_category_window():
        cat_win = tk.Toplevel(root)
        cat_win.title("Manage Categories")
        cat_win.geometry(f"{scale_value(800)}x{scale_value(600)}")
        cat_win.configure(bg=ModernColors.LIGHT)
        
        cat_win.update_idletasks()
        x = (cat_win.winfo_screenwidth() // 2) - (scale_value(800) // 2)
        y = (cat_win.winfo_screenheight() // 2) - (scale_value(600) // 2)
        cat_win.geometry(f'{scale_value(800)}x{scale_value(600)}+{x}+{y}')
        
        header = tk.Frame(cat_win, bg=ModernColors.PRIMARY, height=scale_value(70))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="📁 Category Management", font=("Arial", scale_value(22), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        main_frame = tk.Frame(cat_win, bg=ModernColors.LIGHT)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(20), pady=scale_value(20))
        
        left_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT, relief="groove", bd=1)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, scale_value(10)))
        
        tk.Label(left_frame, text="📂 Categories", font=("Arial", scale_value(14), "bold"),
                 bg=ModernColors.LIGHT).pack(pady=scale_value(10))
        
        list_frame = tk.Frame(left_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(10), pady=scale_value(5))
        
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        category_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set,
                                       font=("Arial", scale_value(11)), height=15)
        category_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=category_listbox.yview)
        
        right_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT, relief="groove", bd=1)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        tk.Label(right_frame, text="✏️ Category Details", font=("Arial", scale_value(14), "bold"),
                 bg=ModernColors.LIGHT).pack(pady=scale_value(10))
        
        form_frame = tk.Frame(right_frame, bg=ModernColors.LIGHT)
        form_frame.pack(pady=scale_value(20), padx=scale_value(20))
        
        tk.Label(form_frame, text="Category Name:", font=("Arial", scale_value(12), "bold"),
                 bg=ModernColors.LIGHT).grid(row=0, column=0, sticky="e", padx=scale_value(8), pady=scale_value(10))
        name_entry = create_modern_entry(form_frame, width=scale_value(280))
        name_entry.grid(row=0, column=1, padx=scale_value(8), pady=scale_value(10))
        
        tk.Label(form_frame, text="Icon (emoji):", font=("Arial", scale_value(12), "bold"),
                 bg=ModernColors.LIGHT).grid(row=1, column=0, sticky="e", padx=scale_value(8), pady=scale_value(10))
        icon_entry = create_modern_entry(form_frame, width=scale_value(280), placeholder="🌸")
        icon_entry.grid(row=1, column=1, padx=scale_value(8), pady=scale_value(10))
        
        tk.Label(form_frame, text="Color:", font=("Arial", scale_value(12), "bold"),
                 bg=ModernColors.LIGHT).grid(row=2, column=0, sticky="e", padx=scale_value(8), pady=scale_value(10))
        color_entry = create_modern_entry(form_frame, width=scale_value(280), placeholder="#9b59b6")
        color_entry.grid(row=2, column=1, padx=scale_value(8), pady=scale_value(10))
        
        tk.Label(form_frame, text="Description:", font=("Arial", scale_value(12), "bold"),
                 bg=ModernColors.LIGHT).grid(row=3, column=0, sticky="ne", padx=scale_value(8), pady=scale_value(10))
        desc_text = tk.Text(form_frame, width=35, height=4, font=("Arial", scale_value(10)))
        desc_text.grid(row=3, column=1, padx=scale_value(8), pady=scale_value(10))
        
        current_category = [None]
        
        def refresh_category_list():
            category_listbox.delete(0, tk.END)
            for cat_name in sorted(categories.keys()):
                cat_info = categories[cat_name]
                display_text = f"{cat_info.get('icon', '📁')} {cat_name}"
                category_listbox.insert(tk.END, display_text)
        
        def on_category_select(event):
            selection = category_listbox.curselection()
            if selection:
                selected = category_listbox.get(selection[0])
                cat_name = selected.split(" ", 1)[-1]
                current_category[0] = cat_name
                cat_info = categories[cat_name]
                
                name_entry.delete(0, tk.END)
                name_entry.insert(0, cat_name)
                icon_entry.delete(0, tk.END)
                icon_entry.insert(0, cat_info.get("icon", "📁"))
                color_entry.delete(0, tk.END)
                color_entry.insert(0, cat_info.get("color", "#9b59b6"))
                desc_text.delete(1.0, tk.END)
                desc_text.insert(1.0, cat_info.get("description", ""))
        
        category_listbox.bind('<<ListboxSelect>>', on_category_select)
        
        def save_category():
            cat_name = name_entry.get().strip()
            if not cat_name:
                messagebox.showerror("Error", "Category name cannot be empty!")
                return
            
            if current_category[0] != cat_name and cat_name in categories:
                messagebox.showerror("Error", f"Category '{cat_name}' already exists!")
                return
            
            with safe_data_operation():
                categories[cat_name] = {
                    "name": cat_name,
                    "icon": icon_entry.get().strip() or "📁",
                    "color": color_entry.get().strip() or "#9b59b6",
                    "description": desc_text.get(1.0, tk.END).strip()
                }
                
                if current_category[0] and current_category[0] != cat_name:
                    for product in products.values():
                        if product.get("category") == current_category[0]:
                            product["category"] = cat_name
                    del categories[current_category[0]]
                
                safe_save_json(categories, CATEGORIES_FILE)
                safe_save_json(products, PRODUCTS_FILE)
            
            refresh_category_list()
            current_category[0] = cat_name
            messagebox.showinfo("Success", f"Category '{cat_name}' saved successfully!")
        
        def delete_category():
            if not current_category[0]:
                messagebox.showwarning("No Selection", "Please select a category to delete.")
                return
            
            if current_category[0] in ["Perfumes", "Skincare", "Hair Care", "Nails", "Clothing & Accessories", "Beauty Care"]:
                messagebox.showerror("Error", f"Cannot delete default category '{current_category[0]}'!")
                return
            
            products_in_category = [p for p in products.values() if p.get("category") == current_category[0]]
            
            confirm_msg = f"Delete category '{current_category[0]}'?"
            if products_in_category:
                confirm_msg += f"\n\nWarning: {len(products_in_category)} product(s) will be moved to 'Uncategorized'."
            
            if messagebox.askyesno("Confirm Delete", confirm_msg):
                with safe_data_operation():
                    for product in products.values():
                        if product.get("category") == current_category[0]:
                            product["category"] = "Uncategorized"
                    del categories[current_category[0]]
                    safe_save_json(categories, CATEGORIES_FILE)
                    safe_save_json(products, PRODUCTS_FILE)
                
                refresh_category_list()
                name_entry.delete(0, tk.END)
                icon_entry.delete(0, tk.END)
                color_entry.delete(0, tk.END)
                desc_text.delete(1.0, tk.END)
                current_category[0] = None
                messagebox.showinfo("Success", "Category deleted successfully!")
        
        def add_new_category():
            name_entry.delete(0, tk.END)
            icon_entry.delete(0, tk.END)
            icon_entry.insert(0, "📁")
            color_entry.delete(0, tk.END)
            color_entry.insert(0, "#6c757d")
            desc_text.delete(1.0, tk.END)
            current_category[0] = None
            category_listbox.selection_clear(0, tk.END)
            name_entry.focus()
        
        button_frame = tk.Frame(right_frame, bg=ModernColors.LIGHT)
        button_frame.pack(pady=scale_value(15))
        
        create_modern_button(button_frame, "➕ Add New", add_new_category, ModernColors.SUCCESS, width=scale_value(100), height=scale_value(40)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(button_frame, "💾 Save", save_category, ModernColors.INFO, width=scale_value(100), height=scale_value(40)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(button_frame, "🗑️ Delete", delete_category, ModernColors.DANGER, width=scale_value(100), height=scale_value(40)).pack(side=tk.LEFT, padx=scale_value(5))
        
        refresh_category_list()
        return cat_win
    
    open_unique_window("manage_categories", create_category_window)

# ---------- SERVICE MANAGEMENT ----------
def manage_services():
    if current_user['role'] not in ['admin', 'manager']:
        messagebox.showerror("Access Denied", "Only admin and manager can manage services!")
        return
    
    def create_service_window():
        service_win = tk.Toplevel(root)
        service_win.title("Manage Services")
        service_win.geometry(f"{scale_value(700)}x{scale_value(600)}")
        service_win.configure(bg=ModernColors.LIGHT)
        
        service_win.update_idletasks()
        x = (service_win.winfo_screenwidth() // 2) - (scale_value(700) // 2)
        y = (service_win.winfo_screenheight() // 2) - (scale_value(700) // 2)
        service_win.geometry(f'{scale_value(700)}x{scale_value(600)}+{x}+{y}')
        
        header = tk.Frame(service_win, bg=ModernColors.PRIMARY, height=scale_value(70))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="💅 Service Management", font=("Arial", scale_value(22), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        main_frame = tk.Frame(service_win, bg=ModernColors.LIGHT)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(20), pady=scale_value(20))
        
        left_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT, relief="groove", bd=1)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, scale_value(10)))
        
        tk.Label(left_frame, text="📋 Services List", font=("Arial", scale_value(14), "bold"),
                 bg=ModernColors.LIGHT).pack(pady=scale_value(10))
        
        list_frame = tk.Frame(left_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(10), pady=scale_value(5))
        
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        service_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set,
                                      font=("Arial", scale_value(11)), height=15)
        service_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=service_listbox.yview)
        
        right_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT, relief="groove", bd=1)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        tk.Label(right_frame, text="✏️ Service Details", font=("Arial", scale_value(14), "bold"),
                 bg=ModernColors.LIGHT).pack(pady=scale_value(10))
        
        form_frame = tk.Frame(right_frame, bg=ModernColors.LIGHT)
        form_frame.pack(pady=scale_value(20), padx=scale_value(20))
        
        tk.Label(form_frame, text="Item Number:", font=("Arial", scale_value(12), "bold"),
                 bg=ModernColors.LIGHT).grid(row=0, column=0, sticky="e", padx=scale_value(8), pady=scale_value(10))
        item_no_entry = create_modern_entry(form_frame, width=scale_value(150))
        item_no_entry.grid(row=0, column=1, padx=scale_value(8), pady=scale_value(10))
        
        tk.Label(form_frame, text="Service Name:", font=("Arial", scale_value(12), "bold"),
                 bg=ModernColors.LIGHT).grid(row=1, column=0, sticky="e", padx=scale_value(8), pady=scale_value(10))
        name_entry = create_modern_entry(form_frame, width=scale_value(250))
        name_entry.grid(row=1, column=1, padx=scale_value(8), pady=scale_value(10))
        
        tk.Label(form_frame, text=f"Price ({CURRENCY_SYMBOL}):", font=("Arial", scale_value(12), "bold"),
                 bg=ModernColors.LIGHT).grid(row=2, column=0, sticky="e", padx=scale_value(8), pady=scale_value(10))
        price_entry = create_modern_entry(form_frame, width=scale_value(150), placeholder="0.00")
        price_entry.grid(row=2, column=1, padx=scale_value(8), pady=scale_value(10))
        
        current_service = [None]
        
        def refresh_service_list():
            service_listbox.delete(0, tk.END)
            for item_no in sorted(services.keys(), key=lambda x: int(x)):
                service = services[item_no]
                service_listbox.insert(tk.END, f"{item_no}. {service['name']} - {CURRENCY_SYMBOL}{service['price']:,.2f}")
        
        def on_service_select(event):
            selection = service_listbox.curselection()
            if selection:
                selected = service_listbox.get(selection[0])
                item_no = selected.split(".")[0]
                current_service[0] = item_no
                service = services[item_no]
                
                item_no_entry.delete(0, tk.END)
                item_no_entry.insert(0, item_no)
                name_entry.delete(0, tk.END)
                name_entry.insert(0, service['name'])
                price_entry.delete(0, tk.END)
                price_entry.insert(0, service['price'])
        
        service_listbox.bind('<<ListboxSelect>>', on_service_select)
        
        def save_service():
            item_no = item_no_entry.get().strip()
            name = name_entry.get().strip()
            
            if not item_no:
                messagebox.showerror("Error", "Item number cannot be empty!")
                return
            
            if not name:
                messagebox.showerror("Error", "Service name cannot be empty!")
                return
            
            try:
                price = float(price_entry.get())
                if price < 0:
                    messagebox.showerror("Error", "Price cannot be negative!")
                    return
            except ValueError:
                messagebox.showerror("Error", "Enter a valid price!")
                return
            
            with safe_data_operation():
                services[item_no] = {
                    "name": name,
                    "price": price,
                    "item_no": item_no
                }
                safe_save_json(services, SERVICES_FILE)
            
            refresh_service_list()
            messagebox.showinfo("Success", f"Service '{name}' saved successfully!")
        
        def delete_service():
            if not current_service[0]:
                messagebox.showwarning("No Selection", "Please select a service to delete.")
                return
            
            if messagebox.askyesno("Confirm Delete", f"Delete service '{services[current_service[0]]['name']}'?"):
                with safe_data_operation():
                    del services[current_service[0]]
                    safe_save_json(services, SERVICES_FILE)
                
                refresh_service_list()
                item_no_entry.delete(0, tk.END)
                name_entry.delete(0, tk.END)
                price_entry.delete(0, tk.END)
                current_service[0] = None
                messagebox.showinfo("Success", "Service deleted successfully!")
        
        def add_new_service():
            existing_nums = [int(n) for n in services.keys()]
            next_num = max(existing_nums) + 1 if existing_nums else 11
            
            item_no_entry.delete(0, tk.END)
            item_no_entry.insert(0, str(next_num))
            name_entry.delete(0, tk.END)
            price_entry.delete(0, tk.END)
            current_service[0] = None
            service_listbox.selection_clear(0, tk.END)
            name_entry.focus()
        
        button_frame = tk.Frame(service_win, bg=ModernColors.LIGHT)
        button_frame.pack(pady=scale_value(20))
        
        create_modern_button(button_frame, "➕ Add New", add_new_service, ModernColors.SUCCESS, width=scale_value(100), height=scale_value(40)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(button_frame, "💾 Save", save_service, ModernColors.INFO, width=scale_value(100), height=scale_value(40)).pack(side=tk.LEFT, padx=scale_value(5))
        create_modern_button(button_frame, "🗑️ Delete", delete_service, ModernColors.DANGER, width=scale_value(100), height=scale_value(40)).pack(side=tk.LEFT, padx=scale_value(5))
        
        refresh_service_list()
        return service_win
    
    open_unique_window("manage_services", create_service_window)

# ---------- SALES CHART ----------
def show_sales_chart():
    if not sales:
        messagebox.showinfo("No Data", "No sales data available for chart.")
        return
    
    def create_chart_window():
        chart_win = tk.Toplevel(root)
        chart_win.title("Sales Analytics")
        make_fullscreen(chart_win)
        chart_win.configure(bg=ModernColors.LIGHT)
        
        header = tk.Frame(chart_win, bg=ModernColors.PRIMARY, height=scale_value(80))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="Sales Analytics Dashboard", font=("Arial", scale_value(24), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        main_frame = tk.Frame(chart_win, bg=ModernColors.LIGHT)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(30), pady=scale_value(20))
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=6)
        
        daily_sales = defaultdict(float)
        for sale in sales:
            sale_date = datetime.strptime(sale['date'], "%Y-%m-%d")
            if start_date <= sale_date <= end_date:
                daily_sales[sale_date.strftime("%m/%d")] += sale.get('total', 0)
        
        dates = []
        amounts = []
        for i in range(7):
            date_str = (end_date - timedelta(days=6-i)).strftime("%m/%d")
            dates.append(date_str)
            amounts.append(daily_sales.get(date_str, 0))
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
        fig.patch.set_facecolor(ModernColors.LIGHT)
        
        ax1.plot(dates, amounts, marker='o', linewidth=2, markersize=8, color=ModernColors.PRIMARY)
        ax1.set_title(f'Daily Sales (Last 7 Days) - {CURRENCY_SYMBOL}', fontsize=14, fontweight='bold')
        ax1.set_xlabel('Date')
        ax1.set_ylabel(f'Sales Amount ({CURRENCY_SYMBOL})')
        ax1.grid(True, alpha=0.3)
        ax1.set_facecolor(ModernColors.WHITE)
        
        product_sales = defaultdict(float)
        for sale in sales:
            if sale.get('type') == 'product':
                product_sales[sale['product']] += sale.get('total', 0)
        
        top_products = sorted(product_sales.items(), key=lambda x: x[1], reverse=True)[:10]
        products_names = [p[0][:25] for p in top_products]
        products_amounts = [p[1] for p in top_products]
        
        if products_amounts:
            bars = ax2.barh(products_names, products_amounts, color=ModernColors.INFO)
            ax2.set_title(f'Top 10 Products by Sales - {CURRENCY_SYMBOL}', fontsize=14, fontweight='bold')
            ax2.set_xlabel(f'Sales Amount ({CURRENCY_SYMBOL})')
            ax2.invert_yaxis()
            ax2.set_facecolor(ModernColors.WHITE)
            
            for i, (bar, val) in enumerate(zip(bars, products_amounts)):
                ax2.text(val, bar.get_y() + bar.get_height()/2, f' {CURRENCY_SYMBOL}{val:,.2f}', 
                        va='center', ha='left', fontsize=9)
        else:
            ax2.text(0.5, 0.5, 'No product sales data available', transform=ax2.transAxes, 
                    ha='center', va='center', fontsize=12)
            ax2.set_title('Top 10 Products by Sales - No Data')
        
        plt.tight_layout()
        
        canvas = FigureCanvasTkAgg(fig, master=main_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        btn_frame = tk.Frame(main_frame, bg=ModernColors.LIGHT)
        btn_frame.pack(pady=scale_value(15))
        
        def save_chart():
            filename = f"sales_chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            plt.savefig(filename, dpi=100, bbox_inches='tight', facecolor=ModernColors.LIGHT)
            messagebox.showinfo("Chart Saved", f"Chart saved as {filename}")
        
        create_modern_button(btn_frame, "💾 Save Chart as Image", save_chart, ModernColors.SUCCESS, width=scale_value(250)).pack()
        
        return chart_win
    
    open_unique_window("sales_chart", create_chart_window)

# ---------- GENERATE SALES REPORT ----------
def generate_sales_report():
    if current_user['role'] not in ['admin', 'manager']:
        messagebox.showerror("Access Denied", "Only admin and manager can generate sales reports!")
        return
    
    report_type = simpledialog.askstring("Report Type", 
                                         "Enter report type:\n\n"
                                         "day   - Today's sales\n"
                                         "week  - Current week\n"
                                         "month - Current month\n"
                                         "year  - Current year",
                                         initialvalue="day")
    if not report_type:
        return
    report_type = report_type.lower()
    now = datetime.now()

    if report_type == "day":
        filtered_sales = [s for s in sales if s['date'] == now.strftime("%Y-%m-%d")]
        title = f"Daily Sales Report ({now.strftime('%Y-%m-%d')})"
    elif report_type == "week":
        current_week = now.isocalendar()[1]
        filtered_sales = [s for s in sales if datetime.strptime(s['date'], "%Y-%m-%d").isocalendar()[1] == current_week and datetime.strptime(s['date'], "%Y-%m-%d").year == now.year]
        title = f"Weekly Sales Report (Week {current_week}, {now.year})"
    elif report_type == "month":
        filtered_sales = [s for s in sales if datetime.strptime(s['date'], "%Y-%m-%d").month == now.month and datetime.strptime(s['date'], "%Y-%m-%d").year == now.year]
        title = f"Monthly Sales Report ({now.strftime('%B %Y')})"
    elif report_type == "year":
        filtered_sales = [s for s in sales if datetime.strptime(s['date'], "%Y-%m-%d").year == now.year]
        title = f"Yearly Sales Report ({now.year})"
    else:
        messagebox.showerror("Error", "Invalid report type. Enter day, week, month, or year.")
        return

    if not filtered_sales:
        messagebox.showinfo("Sales Report", f"No sales data for the selected period ({report_type}).")
        return

    num_customers = len(filtered_sales)
    num_products_sold = sum(s.get('quantity', 0) for s in filtered_sales if s.get('type') == 'product')
    total_amount = sum(s.get('total', 0) for s in filtered_sales)
    avg_transaction = total_amount / num_customers if num_customers > 0 else 0
    
    payment_methods = defaultdict(int)
    for s in filtered_sales:
        payment_methods[s.get('payment_method', 'Cash')] += s.get('total', 0)

    product_sales = defaultdict(float)
    service_sales = defaultdict(float)
    product_quantities = defaultdict(int)
    
    for s in filtered_sales:
        if s.get('type') == 'product':
            product_sales[s['product']] += s.get('total', 0)
            product_quantities[s['product']] += s.get('quantity', 0)
        elif s.get('type') == 'services':
            for service in s.get('services', []):
                service_sales[service] += s.get('total', 0) / len(s.get('services', [1]))
    
    best_seller = max(product_sales.items(), key=lambda x: x[1]) if product_sales else ("N/A", 0)

    report_text = f"""
{'='*70}
{title:^70}
{'='*70}

📊 SUMMARY STATISTICS:
├─ Number of transactions: {num_customers}
├─ Total products sold: {num_products_sold}
├─ Total revenue: {CURRENCY_SYMBOL}{total_amount:,.2f}
├─ Average transaction: {CURRENCY_SYMBOL}{avg_transaction:,.2f}
└─ Best selling product: {best_seller[0]} ({CURRENCY_SYMBOL}{best_seller[1]:,.2f})

💳 PAYMENT METHOD BREAKDOWN:
"""
    for method, amount in payment_methods.items():
        percentage = (amount / total_amount * 100) if total_amount > 0 else 0
        report_text += f"├─ {method}: {CURRENCY_SYMBOL}{amount:,.2f} ({percentage:.1f}%)\n"

    report_text += f"""
🏆 TOP 5 PRODUCTS:
"""
    top_products = sorted(product_sales.items(), key=lambda x: x[1], reverse=True)[:5]
    for i, (product, amount) in enumerate(top_products, 1):
        qty = product_quantities[product]
        report_text += f"   {i}. {product[:35]:35} - {qty} pcs - {CURRENCY_SYMBOL}{amount:,.2f}\n"
    
    if service_sales:
        report_text += f"""
💅 TOP SERVICES:
"""
        top_services = sorted(service_sales.items(), key=lambda x: x[1], reverse=True)[:5]
        for i, (service, amount) in enumerate(top_services, 1):
            report_text += f"   {i}. {service[:35]:35} - {CURRENCY_SYMBOL}{amount:,.2f}\n"

    report_text += f"""
📅 DAILY BREAKDOWN:
"""
    daily_sales = defaultdict(float)
    for s in filtered_sales:
        daily_sales[s['date']] += s.get('total', 0)
    
    for date_str in sorted(daily_sales.keys()):
        report_text += f"   {date_str}: {CURRENCY_SYMBOL}{daily_sales[date_str]:,.2f}\n"

    report_text += f"""
{'='*70}
📋 DETAILED TRANSACTIONS:
{'-'*70}
"""

    for s in filtered_sales:
        if s.get('type') == 'product':
            report_text += f"{s['date']} {s.get('time', '')} - PRODUCT: {s['product']} x{s.get('quantity', 0)} = {CURRENCY_SYMBOL}{s.get('total', 0):.2f} ({s.get('payment_method', 'Cash')})\n"
        elif s.get('type') == 'services':
            services_str = ", ".join(s.get('services', []))
            report_text += f"{s['date']} {s.get('time', '')} - SERVICES: {services_str} = {CURRENCY_SYMBOL}{s.get('total', 0):.2f} ({s.get('payment_method', 'Cash')})\n"

    report_text += f"\n{'='*70}\nReport generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"

    def create_report_window():
        report_win = tk.Toplevel(root)
        report_win.title(title)
        make_fullscreen(report_win)
        report_win.configure(bg=ModernColors.LIGHT)
        
        header = tk.Frame(report_win, bg=ModernColors.PRIMARY, height=scale_value(80))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text=title[:50], font=("Arial", scale_value(20), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        text_frame = tk.Frame(report_win, bg=ModernColors.LIGHT)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(20), pady=scale_value(20))
        
        text_widget = tk.Text(text_frame, wrap=tk.WORD, font=("Courier", scale_value(10)), bg=ModernColors.WHITE, relief="solid", bd=1)
        scrollbar = tk.Scrollbar(text_frame, command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        text_widget.insert(tk.END, report_text)
        text_widget.config(state="disabled")
        
        export_frame = tk.Frame(report_win, bg=ModernColors.LIGHT)
        export_frame.pack(pady=scale_value(20))
        
        def export_sales_excel():
            export_to_excel("sales", filtered_sales)
        
        def export_sales_pdf():
            export_to_pdf("sales", filtered_sales)
        
        create_modern_button(export_frame, "📊 Export to Excel", export_sales_excel, ModernColors.SUCCESS, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))
        create_modern_button(export_frame, "📄 Export to PDF", export_sales_pdf, ModernColors.DANGER, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))
        
        def save_report_text():
            filename = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
                initialfile=f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )
            if filename:
                with open(filename, "w", encoding='utf-8') as f:
                    f.write(report_text)
                messagebox.showinfo("Report Saved", f"Report saved as {filename}")
        
        create_modern_button(export_frame, "💾 Save as Text", save_report_text, ModernColors.INFO, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))
        
        return report_win
    
    open_unique_window("sales_report", create_report_window)

# ---------- USER'S GUIDE ----------
def show_users_guide():
    guide_text = f"""
═══════════════════════════════════════════════════════════════════════════════
                    ✨ PAMEX BEAUTY SHOP ✨
                    PROFESSIONAL USER'S GUIDE
═══════════════════════════════════════════════════════════════════════════════

CURRENCY: {CURRENCY} ({CURRENCY_SYMBOL})

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. 🔐 LOGIN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • Admin Configuration: Instantiated securely via initial setup interface.
   • Session auto-logout after 30 minutes of inactivity
   • Passwords are secure PBKDF2 hashes with unique salting protocols.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
2. 📦 PRODUCT MANAGEMENT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • ADD/UPDATE: Add new products with:
     - Product name, price, quantity, threshold
     - Category selection (Perfumes, Skincare, Hair Care, Nails, Clothing & Accessories, Beauty Care)
     - Barcode scanning support
     - Product image upload
   • VIEW PRODUCTS: 
     - Color-coded rows: 🟡 Yellow = Low Stock
     - 🔴 Red = Out of Stock, 🟢 Green = Normal
     - Search by name, filter by category or status
     - Export to Excel or PDF
   • LOW STOCK ALERTS: Visual indicators only - no interruptions!
   • CATEGORY MANAGEMENT: Admin/Manager can add, edit, delete categories

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
3. 💅 SERVICE BOOKING
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • Available Services with item numbers for quick selection:
     1. Gel Polish - KSh 400
     2. Nail Polish - KSh 150
     3. Builder Gel - KSh 600
     4. Stick-ons - KSh 600
     5. Tips - KSh 800
     6. Overlay - KSh 700
     7. Heena Polish - KSh 150
     8. Heena Clear Gel - KSh 300
     9. Manicure - KSh 200
     10. Pedicure/Gel - KSh 700
     -Customizable to add or remove more services
   • Select multiple services at once
   • Quick select by entering item numbers (e.g., 1,3,5)
   • Option to add products to service booking
   • Separate receipts for services or combined receipts
   • SERVICE MANAGEMENT: Admin/Manager can add, edit, delete services and prices

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
4. 💰 SALES PROCESS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • BARCODE SCANNING: Quick product lookup
   • Search products by name or category
   • Real-time stock checking
   • Multiple payment methods: Cash, M-Pesa, Card, Bank Transfer, Credit
   • Professional receipt generation
   • Print directly to thermal printer or save as file

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
5. 📊 REPORTS & ANALYTICS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • Generate reports: Daily, Weekly, Monthly, Yearly
   • Sales charts with:
     - 7-day sales trend
     - Top 10 products by revenue
   • Export options: Excel, PDF, Text
   • Automatic daily report on exit
   • Separate tracking for products and services

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
6. 🛠️ SYSTEM MANAGEMENT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • Automatic backups before major operations
   • Manual backup/restore with 10-backup history
   • Dark/Light theme switching
   • User management (Admin only)
   • Category Management (Admin/Manager only)
   • Service Management (Admin/Manager only)
   • Switch User (All users) - Change accounts without logging out
   • Role-based permissions: Admin, Manager, Cashier
   • Profile picture support (upload and display)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
7. 🎨 MODERN FEATURES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • Beautiful gradient welcome screen
   • Modern button styling with hover effects
   • Professional color palette
   • Responsive layout
   • Touch-friendly interface
   • Full-screen windows for better visibility

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
8. 💡 TIPS & BEST PRACTICES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • Set appropriate stock thresholds for early alerts
   • Use barcodes for faster checkout
   • Regular backups prevent data loss
   • Check sales charts to identify trends
   • Export reports to Excel for deeper analysis
   • Use Dark Mode for evening operations
   • Organize products with categories for better reporting

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
9. 🔧 TROUBLESHOOTING
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   • Data corrupted? Use Restore Backup feature
   • Images not loading? Check file paths
   • Login issues? Contact system administrator
   • Barcode scanner issues? Type manually
   • Data is automatically backed up before major operations

═══════════════════════════════════════════════════════════════════════════════
                    Made with ❤️ by Machuniah
            For more information please contact : 0723968967
═══════════════════════════════════════════════════════════════════════════════
    """
    
    def create_guide_window():
        guide_win = tk.Toplevel(root)
        guide_win.title("User's Guide - PAMEX Beauty Shop")
        make_fullscreen(guide_win)
        guide_win.configure(bg=ModernColors.LIGHT)
        
        header = tk.Frame(guide_win, bg=ModernColors.PRIMARY, height=scale_value(80))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="📖 User's Guide", font=("Arial", scale_value(24), "bold"),
                 bg=ModernColors.PRIMARY, fg=ModernColors.WHITE).pack(expand=True)
        
        text_frame = tk.Frame(guide_win, bg=ModernColors.LIGHT)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(20), pady=scale_value(20))
        
        text_widget = tk.Text(text_frame, wrap=tk.WORD, font=("Courier", scale_value(10)), bg=ModernColors.WHITE, relief="solid", bd=1)
        scrollbar = tk.Scrollbar(text_frame, command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        text_widget.insert(tk.END, guide_text)
        text_widget.config(state="disabled")
        
        return guide_win
    
    open_unique_window("users_guide", create_guide_window)

# ---------- USER MANAGEMENT ----------
def manage_users():
    if current_user['role'] != 'admin':
        messagebox.showerror("Access Denied", "Only admin can manage users!")
        return
    
    def create_user_window():
        user_win = tk.Toplevel(root)
        user_win.title("User Management")
        user_win.geometry(f"{scale_value(600)}x{scale_value(500)}")
        user_win.configure(bg=ModernColors.LIGHT)
        
        user_win.update_idletasks()
        x = (user_win.winfo_screenwidth() // 2) - (scale_value(600) // 2)
        y = (user_win.winfo_screenheight() // 2) - (scale_value(500) // 2)
        user_win.geometry(f'{scale_value(600)}x{scale_value(500)}+{x}+{y}')
        
        create_modern_label(user_win, "👥 User Management", font_size=20, bold=True).pack(pady=scale_value(20))
        
        user_listbox = tk.Listbox(user_win, height=12, font=("Arial", scale_value(11)))
        for username, info in users.items():
            user_listbox.insert(tk.END, f"{username} - {info['role']} - {info.get('name', username)}")
        user_listbox.pack(fill=tk.BOTH, expand=True, padx=scale_value(30), pady=scale_value(10))
        
        def add_user():
            add_win = tk.Toplevel(user_win)
            add_win.title("Add User")
            add_win.geometry(f"{scale_value(400)}x{scale_value(450)}")
            add_win.configure(bg=ModernColors.LIGHT)
            
            add_win.update_idletasks()
            x = (add_win.winfo_screenwidth() // 2) - (scale_value(400) // 2)
            y = (add_win.winfo_screenheight() // 2) - (scale_value(450) // 2)
            add_win.geometry(f'{scale_value(400)}x{scale_value(450)}+{x}+{y}')
            
            create_modern_label(add_win, "Add New User", font_size=18, bold=True).pack(pady=scale_value(20))
            
            form_frame = tk.Frame(add_win, bg=ModernColors.LIGHT)
            form_frame.pack(pady=scale_value(20), padx=scale_value(30))
            
            create_modern_label(form_frame, "Username:", font_size=12).grid(row=0, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
            username_entry = create_modern_entry(form_frame, width=scale_value(200))
            username_entry.grid(row=0, column=1, padx=scale_value(10), pady=scale_value(10))
            
            create_modern_label(form_frame, "Password:", font_size=12).grid(row=1, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
            password_entry = create_modern_entry(form_frame, width=scale_value(200), show="*")
            password_entry.grid(row=1, column=1, padx=scale_value(10), pady=scale_value(10))
            
            create_modern_label(form_frame, "Name:", font_size=12).grid(row=2, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
            name_entry = create_modern_entry(form_frame, width=scale_value(200))
            name_entry.grid(row=2, column=1, padx=scale_value(10), pady=scale_value(10))
            
            create_modern_label(form_frame, "Role:", font_size=12).grid(row=3, column=0, padx=scale_value(10), pady=scale_value(10), sticky="e")
            role_var = tk.StringVar(value="cashier")
            role_menu = ttk.Combobox(form_frame, textvariable=role_var, values=["admin", "manager", "cashier"], width=scale_value(25))
            role_menu.grid(row=3, column=1, padx=scale_value(10), pady=scale_value(10))
            
            def save_user():
                username = username_entry.get().strip()
                if not username:
                    messagebox.showerror("Error", "Username cannot be empty!")
                    return
                if username in users:
                    messagebox.showerror("Error", "Username already exists!")
                    return
                
                password = password_entry.get()
                if not password:
                    messagebox.showerror("Error", "Password cannot be empty!")
                    return
                
                with safe_data_operation():
                    salt, pass_hash = secure_hash(password)
                    users[username] = {
                        "password": pass_hash,
                        "salt": salt,
                        "role": role_var.get(),
                        "name": name_entry.get().strip() or username,
                        "profile_pic": None
                    }
                
                messagebox.showinfo("Success", f"User {username} added successfully!")
                add_win.destroy()
                user_win.destroy()
                manage_users()
            
            create_modern_button(add_win, "Save User", save_user, ModernColors.SUCCESS, width=scale_value(200)).pack(pady=scale_value(20))
        
        def delete_user():
            selection = user_listbox.curselection()
            if not selection:
                messagebox.showwarning("No Selection", "Please select a user to delete.")
                return
            
            selected = user_listbox.get(selection[0])
            username = selected.split(" - ")[0]
            
            if username == "admin":
                messagebox.showerror("Error", "Cannot delete admin user!")
                return
            
            if messagebox.askyesno("Confirm", f"Are you sure you want to delete user '{username}'?"):
                with safe_data_operation():
                    del users[username]
                messagebox.showinfo("Success", f"User {username} deleted successfully!")
                user_win.destroy()
                manage_users()
        
        btn_frame = tk.Frame(user_win, bg=ModernColors.LIGHT)
        btn_frame.pack(pady=scale_value(20))
        
        create_modern_button(btn_frame, "➕ Add User", add_user, ModernColors.SUCCESS, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))
        create_modern_button(btn_frame, "🗑️ Delete User", delete_user, ModernColors.DANGER, width=scale_value(150)).pack(side=tk.LEFT, padx=scale_value(10))
        
        return user_win
    
    open_unique_window("manage_users", create_user_window)

# ---------- LOGIN SCREEN ----------
def login_screen():
    def create_login_window():
        login_win = tk.Toplevel(root)
        login_win.title("Login - PAMEX Beauty Shop")
        make_fullscreen(login_win)
        login_win.configure(bg=ModernColors.LIGHT)
        
        main_frame = tk.Frame(login_win, bg=ModernColors.LIGHT)
        main_frame.pack(expand=True)
        
        title_frame = tk.Frame(main_frame, bg=ModernColors.PRIMARY, width=scale_value(500), height=scale_value(120))
        title_frame.pack(pady=(0, scale_value(40)))
        title_frame.pack_propagate(False)
        
        title_label = create_modern_label(title_frame, "✨ PAMEX BEAUTY SHOP ✨", font_size=32, bold=True)
        title_label.pack(expand=True)
        
        form_frame = tk.Frame(main_frame, bg=ModernColors.WHITE, relief="ridge", bd=2, width=scale_value(450), height=scale_value(400))
        form_frame.pack()
        form_frame.pack_propagate(False)
        
        create_modern_label(form_frame, "🔐 LOGIN TO SYSTEM", font_size=18, bold=True).pack(pady=(scale_value(30), scale_value(20)))
        
        username_frame = tk.Frame(form_frame, bg=ModernColors.WHITE)
        username_frame.pack(fill=tk.X, padx=scale_value(40), pady=scale_value(10))
        create_modern_label(username_frame, "Username:", font_size=12, bold=True).pack(anchor="w")
        username_entry = create_modern_entry(username_frame, placeholder="Enter your username", width=scale_value(350))
        username_entry.pack(fill=tk.X, pady=(scale_value(5), 0))
        
        password_frame = tk.Frame(form_frame, bg=ModernColors.WHITE)
        password_frame.pack(fill=tk.X, padx=scale_value(40), pady=scale_value(10))
        create_modern_label(password_frame, "Password:", font_size=12, bold=True).pack(anchor="w")
        password_entry = create_modern_entry(password_frame, placeholder="Enter your password", width=scale_value(350), show="*")
        password_entry.pack(fill=tk.X, pady=(scale_value(5), 0))
        
        error_label = create_modern_label(form_frame, "", font_size=11)
        error_label.pack(pady=scale_value(10))
        
        def attempt_login():
            username = username_entry.get().strip()
            password = password_entry.get()
            
            if not username:
                error_label.configure(text="❌ Please enter username", text_color=ModernColors.DANGER)
                username_entry.focus()
                return
            
            if not password:
                error_label.configure(text="❌ Please enter password", text_color=ModernColors.DANGER)
                password_entry.focus()
                return
            
            if username in users and verify_password(users[username]["salt"], users[username]["password"], password):
                global current_user
                current_user = {"username": username, "role": users[username]["role"], "name": users[username].get("name", username), "profile_pic": users[username].get("profile_pic", None)}
                login_win.destroy()
                root.deiconify()
                launch_main_gui()
                reset_session_timer()
            else:
                error_label.configure(text="❌ Invalid username or password!", text_color=ModernColors.DANGER)
                password_entry.delete(0, tk.END)
                username_entry.focus()
        
        def on_enter_key(event):
            attempt_login()
        
        username_entry.bind('<Return>', on_enter_key)
        password_entry.bind('<Return>', on_enter_key)
        
        login_btn = create_modern_button(form_frame, "LOGIN", attempt_login, ModernColors.PRIMARY, width=scale_value(350), height=scale_value(45))
        login_btn.pack(pady=scale_value(30))
        
        username_entry.focus()
        
        return login_win
    
    open_unique_window("login", create_login_window)

# ---------- MAIN GUI ----------
def launch_main_gui():
    global root
    
    root.title(f"PAMEX Beauty Shop System - Logged in as: {current_user['name']} ({current_user['role']})")
    
    ctk.set_appearance_mode("light" if current_theme == "light" else "dark")
    ctk.set_default_color_theme("green")
    root.configure(fg_color=ModernColors.LIGHT if current_theme == "light" else ModernColors.DARK)
    
    make_fullscreen(root)
    
    root.bind('<Key>', lambda e: reset_session_timer())
    root.bind('<Button>', lambda e: reset_session_timer())
    root.bind('<Motion>', lambda e: reset_session_timer())
    
    # Header
    header_frame = tk.Frame(root, bg=ModernColors.PRIMARY, height=scale_value(70))
    header_frame.pack(fill=tk.X)
    header_frame.pack_propagate(False)
    
    title = create_modern_label(header_frame, "PAMEX BEAUTY SHOP", font_size=28, bold=True)
    title.pack(expand=True)
    
    # Welcome message
    low_stock_count = get_low_stock_count()
    welcome_text = f"Welcome, {current_user['name']}! | Role: {current_user['role'].upper()} | Currency: {CURRENCY_SYMBOL}"
    if low_stock_count > 0:
        welcome_text += f" | ⚠️ {low_stock_count} product(s) low in stock"
    
    welcome_frame = tk.Frame(root, bg=ModernColors.PRIMARY_LIGHT if current_theme == "light" else ModernColors.DARK, height=scale_value(35))
    welcome_frame.pack(fill=tk.X)
    welcome_frame.pack_propagate(False)
    
    welcome_msg = create_modern_label(welcome_frame, welcome_text, font_size=11)
    welcome_msg.pack(expand=True)
    
    use_new_layout = current_user['role'] in ['manager', 'cashier']
    
    if not use_new_layout:
        content_frame = tk.Frame(root, bg=ModernColors.LIGHT if current_theme == "light" else ModernColors.DARK)
        content_frame.pack(fill=tk.BOTH, expand=True, padx=scale_value(30), pady=scale_value(15))
        
        button_data = [
            ("➕ Add / Update Product", add_product_gui, ModernColors.SUCCESS, False),
            ("🏷️ Add Product with Barcode", add_product_with_barcode, "#8BC34A", False),
            ("📋 View Products", view_products_gui, ModernColors.WARNING, False),
            ("💅 Book Services", process_services, "#e84393", False),
            ("💰 Record Customer Purchase", record_sale_gui, ModernColors.INFO, False),
            ("📊 Generate Sales Report", generate_sales_report, "#FF5722", False),
            ("📈 Sales Analytics Chart", show_sales_chart, "#9C27B0", False),
            ("💾 Backup / Restore", restore_backup, "#795548", False),
            ("📁 Manage Categories", manage_categories, "#17a2b8", False),
            ("💅 Manage Services", manage_services, "#9b59b6", False),
            ("👥 Manage Users", manage_users, "#607D8B", False),
            ("🔄 Switch User", switch_user, "#00BCD4", False),
            ("🎨 Change Theme", change_theme, "#00BCD4", False),
            ("📖 User's Guide", show_users_guide, "#009688", False),
            ("🚪 Exit System", on_exit_system, ModernColors.DANGER, False)
        ]
        
        num_buttons = len(button_data)
        num_columns = 2
        num_rows = (num_buttons + num_columns - 1) // num_columns
        
        grid_frame = tk.Frame(content_frame, bg=ModernColors.LIGHT if current_theme == "light" else ModernColors.DARK)
        grid_frame.pack(expand=True)
        
        for i in range(num_columns):
            grid_frame.grid_columnconfigure(i, weight=1)
        
        for i in range(num_rows):
            grid_frame.grid_rowconfigure(i, weight=1)
        
        for i, (text, cmd, color, is_special) in enumerate(button_data):
            row = i // num_columns
            col = i % num_columns
            
            btn = create_modern_button(grid_frame, text, cmd, color, width=scale_value(320), height=scale_value(45))
            btn.grid(row=row, column=col, padx=scale_value(12), pady=scale_value(8), sticky="nsew")
        
        footer_frame = tk.Frame(root, bg=ModernColors.PRIMARY_LIGHT if current_theme == "light" else ModernColors.DARK, height=scale_value(35))
        footer_frame.pack(side=tk.BOTTOM, fill=tk.X)
        footer_frame.pack_propagate(False)
        
        version_label = create_modern_label(footer_frame, "Version 2.0 | Made by Machuniah", font_size=9)
        version_label.pack(side=tk.LEFT, padx=scale_value(15), pady=scale_value(8))
        
        def update_time():
            current_time = datetime.now().strftime("%H:%M:%S")
            time_label.configure(text=f"🕐 {current_time}")
            root.after(1000, update_time)
        
        time_label = create_modern_label(footer_frame, "", font_size=9)
        time_label.pack(side=tk.RIGHT, padx=scale_value(15), pady=scale_value(8))
        update_time()
    
    else:
        sidebar = tk.Frame(root, bg=ModernColors.PRIMARY_LIGHT if current_theme == "light" else ModernColors.DARK, width=scale_value(100))
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)
        
        def open_profile_menu():
            menu = tk.Menu(root, tearoff=0)
            menu.add_command(label="Switch User", command=switch_user)
            if current_user['role'] == 'admin':
                menu.add_command(label="Manage Users", command=manage_users)
            menu.add_command(label="Add Profile Picture", command=add_profile_picture)
            menu.post(profile_button.winfo_rootx(), profile_button.winfo_rooty() + profile_button.winfo_height())
        
        def get_profile_image():
            pic_path = current_user.get('profile_pic')
            if pic_path and os.path.exists(pic_path):
                try:
                    img = Image.open(pic_path)
                    img = img.resize((scale_value(70), scale_value(70)), Image.Resampling.LANCZOS)
                    return ImageTk.PhotoImage(img)
                except:
                    pass
            size = scale_value(70)
            img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.ellipse((size*0.25, size*0.1, size*0.75, size*0.5), fill='#cccccc')
            draw.ellipse((size*0.35, size*0.55, size*0.65, size*0.85), fill='#cccccc')
            return ImageTk.PhotoImage(img)
        
        profile_img = get_profile_image()
        profile_button = tk.Button(sidebar, image=profile_img, command=open_profile_menu, bg=ModernColors.PRIMARY_LIGHT if current_theme == "light" else ModernColors.DARK, bd=0, cursor="hand2")
        profile_button.image = profile_img
        profile_button.pack(pady=scale_value(20))
        
        def open_settings_menu():
            menu = tk.Menu(root, tearoff=0)
            menu.add_command(label="Backup / Restore", command=restore_backup)
            menu.add_command(label="Change Theme", command=change_theme)
            menu.post(settings_button.winfo_rootx(), settings_button.winfo_rooty() - menu.winfo_reqheight())
        
        settings_img = None
        try:
            size = scale_value(50)
            img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.ellipse((size*0.2, size*0.2, size*0.8, size*0.8), outline='#666666', width=3)
            draw.ellipse((size*0.35, size*0.35, size*0.65, size*0.65), fill='#cccccc')
            for i in range(8):
                angle = i * 45
                x1 = size/2 + size*0.4 * math.cos(math.radians(angle))
                y1 = size/2 + size*0.4 * math.sin(math.radians(angle))
                x2 = size/2 + size*0.6 * math.cos(math.radians(angle))
                y2 = size/2 + size*0.6 * math.sin(math.radians(angle))
                draw.line((x1, y1, x2, y2), fill='#666666', width=3)
            settings_img = ImageTk.PhotoImage(img)
        except:
            settings_img = None
        
        settings_button = tk.Button(sidebar, image=settings_img, command=open_settings_menu, bg=ModernColors.PRIMARY_LIGHT if current_theme == "light" else ModernColors.DARK, bd=0, cursor="hand2", text="⚙️" if not settings_img else "")
        settings_button.image = settings_img
        settings_button.pack(side=tk.BOTTOM, pady=scale_value(20))
        
        guide_button = tk.Button(sidebar, text="?", command=show_users_guide, bg=ModernColors.PRIMARY_LIGHT if current_theme == "light" else ModernColors.DARK, fg=ModernColors.PRIMARY, font=("Arial", scale_value(24), "bold"), bd=0, cursor="hand2")
        guide_button.pack(side=tk.BOTTOM, pady=scale_value(10))
        
        content_frame = tk.Frame(root, bg=ModernColors.LIGHT if current_theme == "light" else ModernColors.DARK)
        content_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=scale_value(20), pady=scale_value(15))
        
        if current_user['role'] == 'manager':
            button_data = [
                ("➕ Add / Update Product", add_product_gui, ModernColors.SUCCESS, False),
                ("🏷️ Add Product with Barcode", add_product_with_barcode, "#8BC34A", False),
                ("📋 View Products", view_products_gui, ModernColors.WARNING, False),
                ("💅 Book Services", process_services, "#e84393", False),
                ("📊 Generate Sales Report", generate_sales_report, "#FF5722", False),
                ("📈 Sales Analytics Chart", show_sales_chart, "#9C27B0", False),
                ("📁 Manage Categories", manage_categories, "#17a2b8", False),
                ("💅 Manage Services", manage_services, "#9b59b6", False),
                ("🚪 Exit System", on_exit_system, ModernColors.DANGER, False)
            ]
        else:
            button_data = [
                ("📋 View Products", view_products_gui, ModernColors.WARNING, False),
                ("💅 Book Services", process_services, "#e84393", False),
                ("💰💰 RECORD SALE 💰💰", record_sale_gui, "#FF6B6B", True),
                ("📈 Sales Analytics Chart", show_sales_chart, "#9C27B0", False),
                ("🚪 Exit System", on_exit_system, ModernColors.DANGER, False)
            ]
        
        num_buttons = len(button_data)
        num_columns = 2
        num_rows = (num_buttons + num_columns - 1) // num_columns
        
        grid_frame = tk.Frame(content_frame, bg=ModernColors.LIGHT if current_theme == "light" else ModernColors.DARK)
        grid_frame.pack(expand=True)
        
        for i in range(num_columns):
            grid_frame.grid_columnconfigure(i, weight=1)
        
        for i in range(num_rows):
            grid_frame.grid_rowconfigure(i, weight=1)
        
        for i, (text, cmd, color, is_special) in enumerate(button_data):
            row = i // num_columns
            col = i % num_columns
            
            if is_special:
                btn = ctk.CTkButton(
                    grid_frame,
                    text=text,
                    command=cmd,
                    fg_color=color,
                    hover_color="#FF4444",
                    corner_radius=scale_value(15),
                    width=scale_value(320),
                    height=scale_value(50),
                    font=("Arial", scale_value(15), "bold"),
                    border_width=2,
                    border_color=ModernColors.WHITE
                )
            else:
                btn = create_modern_button(grid_frame, text, cmd, color, width=scale_value(320), height=scale_value(45))
            
            btn.grid(row=row, column=col, padx=scale_value(12), pady=scale_value(8), sticky="nsew")
        
        footer_frame = tk.Frame(root, bg=ModernColors.PRIMARY_LIGHT if current_theme == "light" else ModernColors.DARK, height=scale_value(35))
        footer_frame.pack(side=tk.BOTTOM, fill=tk.X)
        footer_frame.pack_propagate(False)
        
        version_label = create_modern_label(footer_frame, "Version 2.0 | Made by Machuniah", font_size=9)
        version_label.pack(side=tk.LEFT, padx=scale_value(15), pady=scale_value(8))
        
        def update_time():
            current_time = datetime.now().strftime("%H:%M:%S")
            time_label.configure(text=f"🕐 {current_time}")
            root.after(1000, update_time)
        
        time_label = create_modern_label(footer_frame, "", font_size=9)
        time_label.pack(side=tk.RIGHT, padx=scale_value(15), pady=scale_value(8))
        update_time()

# ---------- EXIT HANDLER ----------
def on_exit_system():
    global root
    now = datetime.now()
    filtered_sales = [s for s in sales if s['date'] == now.strftime("%Y-%m-%d")]

    title = f"Daily Sales Report ({now.strftime('%Y-%m-%d')})"
    report_text = f"----- {title} -----\n"

    if not filtered_sales:
        report_text += "No sales recorded today.\n"
    else:
        num_customers = len(filtered_sales)
        num_products_sold = sum(s.get('quantity', 0) for s in filtered_sales if s.get('type') == 'product')
        total_amount = sum(s.get('total', 0) for s in filtered_sales)

        report_text += f"Number of customers: {num_customers}\n"
        report_text += f"Number of products sold: {num_products_sold}\n"
        report_text += f"Total amount: {CURRENCY_SYMBOL}{total_amount:.2f}\n\n"
        report_text += "Sales Details:\n"
        for s in filtered_sales:
            if s.get('type') == 'product':
                report_text += f"{s['product']} x{s.get('quantity', 0)} - {CURRENCY_SYMBOL}{s.get('total', 0):.2f} ({s.get('payment_method', 'Cash')})\n"
            elif s.get('type') == 'services':
                services_str = ", ".join(s.get('services', []))
                report_text += f"SERVICES: {services_str} - {CURRENCY_SYMBOL}{s.get('total', 0):.2f} ({s.get('payment_method', 'Cash')})\n"

    report_filename = f"report_{now.strftime('%Y%m%d_%H%M%S')}.txt"
    with open(report_filename, "w", encoding='utf-8') as f:
        f.write(report_text)
    
    backup_data_async()
    messagebox.showinfo("Goodbye", f"Thank you for using PAMEX Beauty Shop!\n\nDaily report saved as: {report_filename}")
    
    global session_timer
    if session_timer:
        try:
            session_timer.cancel()
        except:
            pass
    
    close_all_windows()
    root.destroy()

# ---------- START PROGRAM ----------
if __name__ == "__main__":
    check_and_setup_users()
    root = ctk.CTk()
    root.withdraw()
    
    def on_closing():
        if messagebox.askyesno("Exit", "Are you sure you want to exit?"):
            on_exit_system()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    show_welcome_screen(lambda: login_screen())
    root.mainloop()