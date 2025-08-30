import subprocess
import tkinter as tk
from tkinter import messagebox
import os

def run_scraper():
    try:
        messagebox.showinfo("Scraper", "Running scraper...")
        subprocess.run(
            ["python", os.path.join(os.getcwd(), "berita_gorontaloprov_scraper.py")],
            check=True
        )
        messagebox.showinfo("Scraper", "Scraper finished successfully!")
    except subprocess.CalledProcessError as e:
        messagebox.showerror("Scraper Error", f"An error occurred:\n{e}")
    except FileNotFoundError:
        messagebox.showerror("Scraper Error", "Could not find berita_gorontaloprov_scraper.py")

def run_analyzer():
    try:
        messagebox.showinfo("Analyzer", "Running analyzer...")
        subprocess.run(
            ["python", os.path.join(os.getcwd(), "berita_gorontaloprov_analyzer.py")],
            check=True
        )
        messagebox.showinfo("Analyzer", "Analyzer finished successfully!")
    except subprocess.CalledProcessError as e:
        messagebox.showerror("Analyzer Error", f"An error occurred:\n{e}")
    except FileNotFoundError:
        messagebox.showerror("Analyzer Error", "Could not find berita_gorontaloprov_analyzer.py")

# GUI Window
root = tk.Tk()
root.title("News Scraper & Analyzer")
root.geometry("300x200")

label = tk.Label(root, text="Choose an action:", font=("Arial", 12))
label.pack(pady=10)

btn_scraper = tk.Button(root, text="Run Scraper", command=run_scraper, width=20, height=2)
btn_scraper.pack(pady=10)

btn_analyzer = tk.Button(root, text="Run Analyzer", command=run_analyzer, width=20, height=2)
btn_analyzer.pack(pady=10)

root.mainloop()
