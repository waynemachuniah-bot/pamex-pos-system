# PAMEX Point of Sale (POS) Management System

**PAMEX** is a complete, real-world Point of Sale (POS) and inventory system I built for a hybrid beauty business (a shop that handles both walk-in retail sales and salon service bookings). 

This project is incredibly special to me—**it is the final capstone project that officially earned me my Python development certificate!** I built it to solve actual day-to-day problems for a local beauty boutique that couldn't find a standard POS system capable of blending product sales and salon bookings smoothly (My aunt's btw).

---

## 👋 A Quick Note From Me (And an Invitation)

Hi, I'm Machuniah, a developer based in Nairobi, Kenya. I actually just started my programming journey earlier this year. 

I poured over 200 hours of coding, late-night debugging, and constant refactoring into PAMEX. While I'm incredibly proud that it’s fully functional and processing real daily transactions, I know my code isn't perfect. Because I'm still near the beginning of my software development career, I am eager to learn how to write cleaner, more professional code.

### 🔍 I would love your feedback!
If you are an experienced developer, I would be genuinely grateful if you took a look under the hood. I am specifically looking for advice on:

1. **Breaking up the Monolith:** Right now, the core logic lives in a massive script. What is the best strategy for a beginner to break this down into clean, separate modules?
2. **Moving past JSON files:** I'm currently using thread-locked JSON files to save data. How should I approach migrating this to a proper relational database like SQLite or PostgreSQL?
3. **Code Smells:** If you spot deep loops, bad exception handling (`try/except: pass`), or performance bottlenecks, please call them out!
4. **LOGIN screen** I've tried my best working on that login screen but even though it works, it is not inviting (really the whole system isn't).
5. **Decorations** I'd like to hear from you on how to make the system look...better
6. **Making it an app** I genuinely don't know how to do this...I've tried but I don't want to ruin my code in the process(The desired app icon is also included).
7. **Emojis & Icons** How do I make them proportional to the text, or more 'outstanding'.

Please feel free to open an **Issue**, start a **Discussion**, or drop a **Pull Request**. I welcome all constructive criticism—it’s how I learn (I think)!

---

## 🎯 The Real-World Problem It Solves

Most off-the-shelf POS software is built either for retail *or* for appointment booking, but rarely both. A modern beauty salon does both simultaneously. A customer might walk in for a manicure, but also buy a bottle of perfume on their way out. 

**PAMEX bridges this gap:**
* **Hybrid Checkout:** Cashiers can scan a physical item with a USB barcode scanner and bundle multiple salon services into the exact same receipt.
* **Smart Shortcuts:** Instead of clicking around, busy cashiers can just type quick codes (like `1,3,5`) to instantly bundle popular services.
* **Role Controls:** Cashiers get a simplified, lightning-fast 5-button interface to keep lines moving. Admins and managers unlock a deeper dashboard for settings and analytics.

---

## ✨ Key Features I Implemented

* **🔐 Real Security:** Passwords aren't stored in plain text—they are safely hashed using PBKDF2-HMAC-SHA256 with 100,000 iterations and unique salts. It also includes an automatic 30-minute idle timeout.(Took a painfully long time to understand how to do it.)
* **📦 Live Stock Alerts:** Color-coded tracking (`🟢 Normal`, `🟡 Low Stock`, `🔴 Out of Stock`) so staff instantly know when inventory is running low without opening a separate report.
* **📊 Reports & Visual Charts:** Built a reporting tool that generates 7-day sales trend charts using `matplotlib` and exports data to clean Excel (`.xlsx`), PDF, or text files.
* **🎨 UI Themes:** Built a modern interface using `customtkinter` that supports both Light and Dark modes, saving the user's preference for the next time they open the app.
* **🛠️ Safety Backups:** The system creates automatic, atomic backups before any critical file changes and maintains a rolling history of the last 10 backups to prevent data loss.

---

## 🏗️ How it Works (The Tech Stack)

* **Frontend:** Tkinter + CustomTkinter (For a responsive, modern desktop UI)
* **Backend:** Python 3.8+ 
* **Storage:** JSON flat files wrapped in thread-safe locks (`threading.RLock`) to prevent data clashes during simultaneous operations.
* **Libraries Used:** Matplotlib (charts), ReportLab (PDF generation), OpenPyXL (Excel sheets), Pillow (image handling).

```text
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   UI Layer  │────▶│  Controller  │────▶│ Data Layer  │
│(CustomTkinter)◀───│(Thread Loops)│◀────│ (JSON Files)│
└─────────────┘     └──────────────┘     └─────────────┘
                           │                    ▲
                    ┌──────▼──────┐             │
                    │ Mutex Locks │─────────────┘
                    │ (Threading) │
                    └─────────────┘