import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import re
import os
import sys
import glob
from datetime import datetime
import tkinter as tk
from tkinter import scrolledtext, messagebox

# --------------------- HEADERS ---------------------
headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}

# --------------------- UTILITY FUNCTIONS ---------------------
def clean_whitespace(text: str) -> str:
    text = re.sub(r"\r\n|\r", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def extract_text_blocks(root: BeautifulSoup) -> str:
    allowed = {"p", "h2", "h3", "h4", "li", "blockquote"}
    lines = []
    for tag in root.find_all(list(allowed)):
        txt = tag.get_text(" ", strip=True)
        if txt:
            lines.append(txt)
    return clean_whitespace("\n\n".join(lines))

def get_article_content(article_url: str, *, timeout: int = 20) -> str:
    try:
        resp = requests.get(article_url, headers=headers, timeout=timeout)
        resp.raise_for_status()
    except Exception as e:
        return f"[request-error] {e}"

    soup = BeautifulSoup(resp.text, "html.parser")

    candidates = [
        ".elementor-widget-theme-post-content .elementor-widget-container",
        ".elementor-widget-theme-post-content",
        ".elementor-widget-theme-post-content > .elementor-widget-container",
        "[class*='elementor-widget-theme-post-content']",
        "article .entry-content",
        ".entry-content",
        ".post-content",
        ".td-post-content",
    ]

    content_root = None
    for sel in candidates:
        node = soup.select_one(sel)
        if node and node.get_text(strip=True):
            content_root = node
            break

    if not content_root:
        return "[content-not-found] Could not locate article body with known selectors."

    for bad in content_root.select(
        "script, style, noscript, iframe, form, button, input, ins, "
        "figure, .wp-caption, .sharedaddy, .share, .xs_social_share_widget, "
        ".post-tags, .tagcloud, .related-posts, .adsbygoogle"
    ):
        bad.decompose()

    return extract_text_blocks(content_root)

# --------------------- LOCATION CLASSIFICATION ---------------------
def _normalize(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def classify_location(text: str) -> str:
    if not text or text.startswith("["):
        return "Lainnya"

    first_sentence = re.split(r"[.\n]", text, maxsplit=1)[0]
    first_paragraph = text.split("\n\n", 1)[0]

    search_areas = [_normalize(first_sentence), _normalize(first_paragraph)]

    patterns = [
        ("Kabupaten Gorontalo Utara", [
            r"\bkab(?:upaten)?\s+gorontalo\s+utara\b",
            r"\bnorth\s+gorontalo\s+(regency|district)\b",
            r"\bgorontalo\s+utara\s+(regency|district)\b",
        ]),
        ("Kabupaten Bone Bolango", [
            r"\bkab(?:upaten)?\s+bone\s+bolango\b",
            r"\bbone\s+bolango\s+(regency|district)\b",
        ]),
        ("Kabupaten Boalemo", [
            r"\bkab(?:upaten)?\s+boalemo\b",
            r"\bboalemo\s+(regency|district)\b",
        ]),
        ("Kabupaten Pohuwato", [
            r"\bkab(?:upaten)?\s+pohuwato\b",
            r"\bpohuwato\s+(regency|district)\b",
        ]),
        ("Kabupaten Gorontalo", [
            r"\bkab(?:upaten)?\s+gorontalo\b",
            r"\bgorontalo\s+(regency|district)\b",
        ]),
        ("Kota Gorontalo", [
            r"\bkota\s+gorontalo\b",
            r"\bgorontalo\s+city\b",
            r"\bcity\s+of\s+gorontalo\b",
        ]),
    ]

    compiled = [(label, [re.compile(p) for p in plist]) for label, plist in patterns]

    for area in search_areas:
        for label, plist in compiled:
            for rx in plist:
                if rx.search(area):
                    return label
    return "Lainnya"

# --------------------- SCRAPER FUNCTION ---------------------
def scrape_articles(start_page, max_pages, log_widget):
    base_url = "https://berita.gorontaloprov.go.id/category/berita/"
    articles_data = []
    page_number = start_page

    try:
        while page_number <= max_pages:
            if page_number == 1:
                page_url = base_url
            else:
                page_url = f"{base_url}page/{page_number}/"

            log_widget.insert(tk.END, f"\n⏳ Fetching page {page_number}: {page_url}\n")
            log_widget.update()

            response = requests.get(page_url, headers=headers, timeout=20)
            if response.status_code == 404:
                log_widget.insert(tk.END, "❌ No more pages found. Stopping.\n")
                break

            soup = BeautifulSoup(response.text, "html.parser")
            articles = soup.select("article.post-layout")
            if not articles:
                log_widget.insert(tk.END, "❌ No articles found on this page. Stopping.\n")
                break

            log_widget.insert(tk.END, f"✅ Found {len(articles)} articles.\n")
            log_widget.update()

            for article in articles:
                try:
                    title_tag = article.find("h2", class_="post-title")
                    title = title_tag.get_text(strip=True) if title_tag else "No title"
                    article_url = (
                        title_tag.find("a")["href"] if title_tag and title_tag.find("a") else "No URL"
                    )

                    date_tag = article.find("span", class_="post-meta-date")
                    date = date_tag.get_text(strip=True) if date_tag else "No date"

                    categories = [a.get_text(strip=True) for a in article.select("a.post-cat")]

                    excerpt_tag = article.find("div", class_="entry-blog-summery")
                    excerpt = ""
                    if excerpt_tag:
                        p = excerpt_tag.find("p")
                        if p:
                            excerpt = p.get_text(" ", strip=True)
                            excerpt = excerpt.split("Selengkapnya")[0].strip()

                    log_widget.insert(tk.END, f"📰 Processing: {title[:60]}...\n")
                    log_widget.update()

                    time.sleep(1)
                    full_content = get_article_content(article_url) if article_url != "No URL" else ""
                    location = classify_location(full_content)

                    articles_data.append({
                        "title": title,
                        "url": article_url,
                        "date": date,
                        "categories": ", ".join(categories),
                        "excerpt": excerpt,
                        "full_content": full_content,
                        "location": location
                    })

                except Exception as e:
                    log_widget.insert(tk.END, f"⚠️ Error: {e}\n")
                    log_widget.update()

            page_number += 1
            time.sleep(1)

        df = pd.DataFrame(articles_data)
        script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))

        old_files = glob.glob(os.path.join(script_dir, "berita_gorontaloprov_scraped_*.csv"))
        for f in old_files:
            try:
                os.remove(f)
            except:
                pass

        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        csv_filename = os.path.join(script_dir, f"berita_gorontaloprov_scraped_{timestamp}.csv")
        df.to_csv(csv_filename, index=False, encoding="utf-8")

        log_widget.insert(tk.END, f"\n✅ Done! Saved to: {csv_filename}\n")
        log_widget.update()
        messagebox.showinfo("Scraping Complete", f"Saved to:\n{csv_filename}")

    except Exception as e:
        messagebox.showerror("Error", str(e))

# --------------------- GUI ---------------------
def start_gui():
    root = tk.Tk()
    root.title("News Scraper for berita.gorontaloprov.go.id")

    tk.Label(root, text="Start Page:").pack(pady=5)
    start_page_entry = tk.Entry(root)
    start_page_entry.pack(pady=5)
    start_page_entry.insert(0, "1")

    tk.Label(root, text="Max Page:").pack(pady=5)
    max_pages_entry = tk.Entry(root)
    max_pages_entry.pack(pady=5)
    max_pages_entry.insert(0, "5")

    log_area = scrolledtext.ScrolledText(root, width=80, height=20)
    log_area.pack(padx=10, pady=10)

    def on_scrape():
        try:
            start_page = int(start_page_entry.get())
            max_pages = int(max_pages_entry.get())
            if start_page < 1 or max_pages < start_page:
                raise ValueError("Invalid page range.")
            log_area.delete(1.0, tk.END)
            scrape_articles(start_page, max_pages, log_area)
        except ValueError:
            messagebox.showerror("Invalid Input", "Please enter valid page numbers.")

    tk.Button(root, text="Scrape", command=on_scrape).pack(pady=10)

    root.mainloop()

if __name__ == "__main__":
    start_gui()
