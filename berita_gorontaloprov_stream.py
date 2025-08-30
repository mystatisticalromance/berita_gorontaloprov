import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import re
import os
import glob
from datetime import datetime
import numpy as np
import nltk
from nltk import word_tokenize
from nltk.corpus import stopwords
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Download NLP resources
nltk.download('punkt', quiet=True)
nltk.download('stopwords', quiet=True)

# Initialize language tools
id_stopwords = set(stopwords.words('indonesian'))

# --------------------- HEADERS ---------------------
headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}

# --------------------- SCRAPER UTILITY FUNCTIONS ---------------------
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
def scrape_articles(start_page, max_pages, progress_bar, status_text):
    base_url = "https://berita.gorontaloprov.go.id/category/berita/"
    articles_data = []
    page_number = start_page

    try:
        status_text.text(f"Starting scraping from page {start_page} to {max_pages}")
        
        while page_number <= max_pages:
            if page_number == 1:
                page_url = base_url
            else:
                page_url = f"{base_url}page/{page_number}/"

            status_text.text(f"Fetching page {page_number}: {page_url}")
            progress_bar.progress((page_number - start_page) / (max_pages - start_page + 1))

            response = requests.get(page_url, headers=headers, timeout=20)
            if response.status_code == 404:
                status_text.text("No more pages found. Stopping.")
                break

            soup = BeautifulSoup(response.text, "html.parser")
            articles = soup.select("article.post-layout")
            if not articles:
                status_text.text("No articles found on this page. Stopping.")
                break

            status_text.text(f"Found {len(articles)} articles on page {page_number}.")
            
            for i, article in enumerate(articles):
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

                    status_text.text(f"Processing article {i+1}/{len(articles)}: {title[:60]}...")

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
                    status_text.text(f"Error processing article: {e}")

            page_number += 1
            time.sleep(1)

        df = pd.DataFrame(articles_data)
        script_dir = os.getcwd()

        old_files = glob.glob(os.path.join(script_dir, "berita_gorontaloprov_scraped_*.csv"))
        for f in old_files:
            try:
                os.remove(f)
            except:
                pass

        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        csv_filename = os.path.join(script_dir, f"berita_gorontaloprov_scraped_{timestamp}.csv")
        df.to_csv(csv_filename, index=False, encoding="utf-8")

        status_text.text(f"Done! Saved to: {csv_filename}")
        progress_bar.progress(1.0)
        
        return csv_filename, df

    except Exception as e:
        status_text.text(f"Error during scraping: {str(e)}")
        return None, None

# --------------------- ANALYZER FUNCTIONS ---------------------
# Hard-coded sectoral classification data
SECTOR_DATA = [
    ("A.1.a.", "Pertanian Tanaman Pangan", ["padi", "jagung", "gabah"]),
    ("A.1.b.", "Pertanian Tanaman Hortikultura Semusim", ["bawang merah", "bawang putih", "tomat", "semangka", "melon"]),
    ("A.1.c.", "Perkebunan Semusim", ["tebu"]),
    ("A.1.d.", "Pertanian Tanaman Hortikultura Tahunan dan Lainnya", ["cabai merah", "cabe merah", "cabai besar", "cabe besar", "cabai keriting", "cabe keriting", "cabai rawit", "cabe rawit", "cabe", "cabai", "rica", "durian", "jeruk", "mangga", "pisang"]),
    ("A.1.e.", "Perkebunan Tahunan", ["karet", "kelapa sawit", "kelapa", "kopi", "cengkeh", "kakao"]),
    ("A.1.f.", "Peternakan", ["sapi potong", "kerbau", "kambing", "ayam kampung", "ayam pedaging", "ayam broiler", "ayam petelur", "telur ayam"]),
    ("A.1.g.", "Jasa Pertanian dan Perburuan", ["bajak sawah", "panjat kelapa"]),
    ("A.2.", "Kehutanan dan Penebangan Kayu", ["burung walet", "penebangan kayu", "penebangan hutan", "pembalakan liar"]),
    ("A.3.", "Perikanan", ["ikan cakalang", "pelelangan ikan", "tambak ikan", "tambak udang", "rumput laut"]),
    ("B.1.", "Pertambangan Minyak, Gas dan Panas Bumi", ["pertambangan minyak"]),
    ("B.2.", "Pertambangan Batubara dan Lignit", ["pertambangan batubara"]),
    ("B.3.", "Pertambangan Bijih Logam", ["tambang emas", "pertambangan emas", "penambang emas", "tambang rakyat", "tambang liar", "perusahaan pertambangan", "perusahaan tambang", "penambang liar"]),
    ("B.4.", "Pertambangan dan Penggalian Lainnya", ["galian c", "galian pasir", "galian kerikil", "batu kapur", "batu pondasi", "batu fondasi", "batu andesit"]),
    ("C.1.a.", "Industri Batu Bara", ["industri batubara"]),
    ("C.1.b.", "Industri Pengilangan Migas", ["industri migas"]),
    ("C.2.", "Industri Makanan dan Minuman", ["gilingan padi"]),
    ("C.3.", "Pengolahan Tembakau", ["pengolahan tembakau"]),
    ("C.4.", "Industri Tekstil dan Pakaian Jadi", ["industri tekstil"]),
    ("C.5.", "Industri Kulit, Barang dari Kulit dan Alas Kaki", ["industri kulit"]),
    ("C.6.", "Industri Kayu, Barang dari Kayu dan Gabus dan Barang Anyaman dari Bambu, Rotan dan Sejenisnya", ["industri kayu", "wood pellet", "penggergajian kayu"]),
    ("C.7.", "Industri Kertas dan Barang dari Kertas, Percetakan dan Reproduksi Media Rekaman", ["industri kertas"]),
    ("C.8.", "Industri Kimia, Farmasi dan Obat Tradisional", ["industri kimia"]),
    ("C.9.", "Industri Karet, Barang dari Karet dan Plastik", ["industri karet"]),
    ("C.10.", "Industri Barang Galian bukan Logam", ["batu bata", "batako"]),
    ("C.11.", "Industri Logam Dasar", ["industri logam"]),
    ("C.12.", "Industri Barang dari Logam, Komputer, Barang Elektronik, Optik dan Peralatan Listrik", ["industri barang dari logam"]),
    ("C.13.", "Industri Mesin dan Perlengkapan YTDL", ["industri mesin"]),
    ("C.14.", "Industri Alat Angkutan", ["kepala bentor", "perahu"]),
    ("C.15.", "Industri Furnitur", ["industri furnitur", "meubel", "mebel", "meubelair", "mebeler", "kusen"]),
    ("C.16.", "Industri pengolahan lainnya, jasa reparasi dan pemasangan mesin dan peralatan", ["industri lainnya"]),
    ("D.1.", "Ketenagalistrikan", ["pln", "tarif listrik", "sambungan listrik"]),
    ("D.2.", "Pengadaan Gas dan Produksi Es", ["es kristal", "es batu"]),
    ("E.", "Pengadaan Air, Pengelolaan Sampah, Limbah dan Daur Ulang", ["daur ulang", "pengangkutan sampah"]),
    ("F.", "Konstruksi", ["proyek pembangunan", "pekerjaan jalan", "pekerjaan konstruksi", "dinas pu"]),
    ("G.1.", "Perdagangan Mobil, Sepeda Motor dan Reparasinya", ["showroom", "penjualan mobil", "penjualan motor"]),
    ("G.2.", "Perdagangan Besar dan Eceran, Bukan Mobil dan Sepeda Motor", ["pasar rakyat", "kaki lima"]),
    ("H.1.", "Angkutan Rel", ["angkutan rel"]),
    ("H.2.", "Angkutan Darat", ["ojek online", "bentor online", "taksi gelap", "ojek bentor", "tarif bentor"]),
    ("H.3.", "Angkutan Laut", ["pelabuhan", "kapal laut"]),
    ("H.4.", "Angkutan Sungai Danau dan Penyeberangan", ["asdp", "ferry", "fery", "feri", "kapal feri", "kapal ferry", "kapal feri"]),
    ("H.5.", "Angkutan Udara", ["bandara jalaludin", "bandara jalaluddin", "penumpang pesawat"]),
    ("H.6.", "Pergudangan dan Jasa Penunjang Angkutan, Pos dan Kurir", ["kurir", "ekspedisi", "gudang", "pergudangan", "belanja online"]),
    ("I.1.", "Penyediaan Akomodasi", ["hotel", "kos kosan"]),
    ("I.2.", "Penyediaan Makan Minum", ["restoran", "rumah makan", "warung makan", "kedai makan"]),
    ("J.", "Informasi dan Komunikasi", ["telkom", "mimoza"]),
    ("K.1.", "Jasa Perantara Keuangan", ["bank", "kredit", "nasabah"]),
    ("K.2.", "Asuransi dan Dana Pensiun", ["asuransi jiwa"]),
    ("K.3.", "Jasa Keuangan Lainnya", ["pegadaian", "peminjaman uang", "koperasi", "simpan pinjam"]),
    ("K.4.", "Jasa Penunjang Keuangan", ["penukaran uang", "valuta asing", "pedagang valas"]),
    ("L.", "Real Estate", ["real estate", "perumahan", "ruko"]),
    ("MN.", "Jasa Perusahaan", ["travel", "umrah", "umroh"]),
    ("O.", "Administrasi Pemerintahan, Pertahanan dan Jaminan Sosial Wajib", ["administrasi pemerintahan"]),
    ("P.", "Jasa Pendidikan", ["sekolah negeri", "sekolah swasta", "tahun ajaran", "libur sekolah"]),
    ("Q.", "Jasa Kesehatan dan Kegiatan Sosial", ["rumah sakit", "puskesmas", "klinik"]),
    ("RSTU.", "Jasa lainnya", ["destinasi wisata", "tempat wisata", "wisatawan", "wisata"])
]

# Enhanced economic concept mapping
ECONOMIC_DIMENSIONS = {
    'business_activity': {
        'keywords': ['usaha', 'bisnis', 'perdagangan', 'pemasaran', 'produksi', 'distribusi', 
                     'pabrik', 'manufaktur', 'operasional', 'penjualan', 'niaga', 'komersil'],
        'weight': 0.9
    },
    'finance': {
        'keywords': ['modal', 'investasi', 'kredit', 'pinjaman', 'anggaran', 'apbd', 'apbn',
                     'keuangan', 'perbankan', 'bursa', 'saham', 'obligasi', 'dividen', 'dana', 'biaya'],
        'weight': 1.0
    },
    'economic_policy': {
        'keywords': ['kebijakan ekonomi', 'regulasi', 'insentif', 'subsidi', 'pajak', 'bea cukai',
                     'moneter', 'fiskal', 'perizinan', 'deregulasi', 'keputusan ekonomi'],
        'weight': 0.85
    },
    'development': {
        'keywords': ['pembangunan', 'infrastruktur', 'pariwisata', 'agrowisata', 'kawasan ekonomi',
                     'industrialisasi', 'modernisasi', 'zona ekonomi', 'kawasan khusus', 'proyek'],
        'weight': 0.8
    },
    'labor_market': {
        'keywords': ['tenaga kerja', 'pekerjaan', 'lapangan kerja', 'pengangguran', 'upah',
                     'serikat pekerja', 'pelatihan kerja', 'keterampilan', 'pekerja', 'karyawan'],
        'weight': 0.75
    },
    'sme_support': {
        'keywords': ['umkm', 'koperasi', 'usaha mikro', 'usaha kecil', 'pengusaha kecil',
                     'bantuan modal', 'inkubator bisnis', 'kewirausahaan', 'pelaku usaha'],
        'weight': 0.95
    },
    'sectors': {
        'keywords': ['pertanian', 'perkebunan', 'perikanan', 'peternakan', 'pertambangan',
                     'manufaktur', 'konstruksi', 'transportasi', 'perdagangan', 'jasa', 'industri'],
        'weight': 0.7
    },
    'market_trends': {
        'keywords': ['pasar global', 'ekspor', 'impor', 'permintaan', 'penawaran', 'harga komoditas',
                     'inflasi', 'deflasi', 'pertumbuhan ekonomi', 'resesi', 'pasar', 'ekonomi'],
        'weight': 0.9
    }
}

def preprocess_text(text):
    """Clean and prepare text for analysis"""
    if not isinstance(text, str) or len(text) < 30:
        return []
    
    # Basic cleaning
    text = re.sub(r'\s+', ' ', text)  # Remove extra whitespace
    text = re.sub(r'[^\w\s]', '', text.lower())  # Remove punctuation
    
    # Tokenization
    tokens = word_tokenize(text)
    tokens = [word for word in tokens if word not in id_stopwords and len(word) > 2]
    
    return tokens

def analyze_economic_context(tokens):
    """Analyze text for economic context using multi-dimensional approach"""
    if not tokens:
        return {'score': 0, 'dimensions': {}, 'key_phrases': []}
    
    dimension_scores = {dim: 0 for dim in ECONOMIC_DIMENSIONS}
    key_phrases = []
    
    # Create n-grams (1-3 words) for contextual analysis
    ngrams = []
    for n in range(1, 4):
        ngrams.extend([' '.join(tokens[i:i+n]) for i in range(len(tokens)-n+1)])
    
    # Analyze against economic dimensions
    for dim, config in ECONOMIC_DIMENSIONS.items():
        for keyword in config['keywords']:
            # Check for exact matches in n-grams
            if keyword in ngrams:
                count = ngrams.count(keyword)
                dimension_scores[dim] += count * config['weight']
                if count > 0:
                    key_phrases.append(keyword)
    
    # Calculate overall score (logarithmic to emphasize multiple mentions)
    total_score = np.log1p(sum(dimension_scores.values()))
    
    return {
        'score': min(10, round(total_score * 2, 1)),  # Scale to 0-10
        'dimensions': dimension_scores,
        'key_phrases': list(set(key_phrases))[:5]  # Top 5 unique phrases
    }

def classify_to_sector(content):
    """Classify content to economic sector based on keywords"""
    tokens = preprocess_text(content)
    
    # Generate n-grams for contextual matching
    ngrams = []
    for n in range(1, 4):
        ngrams.extend([' '.join(tokens[i:i+n]) for i in range(len(tokens)-n+1)])
    ngrams_set = set(ngrams)  # Use set for faster lookup
    
    best_sector = None
    best_count = 0
    best_matched = []
    
    # Check against all sectors
    for sector_code, sector_name, keywords in SECTOR_DATA:
        count = 0
        matched = []
        for kw in keywords:
            if kw in ngrams_set:
                count += 1
                matched.append(kw)
        if count > best_count:
            best_count = count
            best_sector = (sector_code, sector_name)
            best_matched = matched
    
    if best_count == 0:
        # MODIFICATION: Return 'X.' and 'Cannot be classified' for unclassified relevant news
        return {
            'sector_code': 'X.',
            'sector_name': 'Cannot be classified',
            'sector_keywords_matched': []
        }
    
    return {
        'sector_code': best_sector[0],
        'sector_name': best_sector[1],
        'sector_keywords_matched': best_matched
    }

def determine_economic_relevance(row):
    """Human-like analysis of news article for economic relevance"""
    content = row['full_content']
    tokens = preprocess_text(content)
    
    # Context analysis
    context = analyze_economic_context(tokens)
    
    # Decision factors
    primary_sector_mention = any(sector in context['key_phrases'] 
                                for sector in ['pertanian', 'perikanan', 'pariwisata', 'umkm'])
    
    policy_discussion = any(keyword in content.lower() 
                           for keyword in ['kebijakan ekonomi', 'regulasi', 'anggaran', 'apbd'])
    
    financial_impact = any(keyword in content.lower() 
                          for keyword in ['investasi', 'modal', 'pinjaman', 'perbankan', 'dana'])
    
    business_activity = any(keyword in content.lower()
                           for keyword in ['usaha', 'bisnis', 'produksi', 'penjualan'])
    
    # Human-like decision making
    relevance_status = "not relevant"
    reasoning = []
    
    # Threshold-based decision with contextual override
    if context['score'] >= 2.5:  # Lower threshold for Indonesian content
        relevance_status = "relevant"
        reasoning.append(f"Economic context detected (score: {context['score']}/10)")
        
        if context['score'] >= 5.0:
            reasoning.append("Strong economic focus with multiple dimensions")
        
        if primary_sector_mention:
            reasoning.append("Mentions key economic sectors of Gorontalo")
        
        if policy_discussion:
            reasoning.append("Discusses economic policy or government budgeting")
        
        if financial_impact:
            reasoning.append("Addresses financial impacts or business support")
    elif business_activity:
        relevance_status = "relevant"
        reasoning.append("Business activity mentioned")
    
    # Special case for SME/business news
    if relevance_status == "not relevant" and any(phrase in content.lower() for phrase in ['umkm', 'usaha kecil', 'koperasi']):
        relevance_status = "relevant"
        reasoning.append("Focuses on SME development")
    
    # Return only new analysis fields
    result = {
        'relevance': relevance_status,
        'relevance_score': context['score'],
        'key_dimensions': [k for k, v in context['dimensions'].items() if v > 0],
        'key_phrases': context['key_phrases'],
        'reasoning': '; '.join(reasoning) if reasoning else 'No significant economic focus'
    }
    
    # Add sector classification for relevant articles
    if relevance_status == "relevant":
        sector_info = classify_to_sector(content)
        result.update(sector_info)
    else:
        result.update({
            'sector_code': None,
            'sector_name': None,
            'sector_keywords_matched': []
        })
    
    return result

def analyze_data(df, progress_bar, status_text):
    """Analyze the scraped data"""
    status_text.text("Starting analysis...")
    
    # Analyze articles and collect results
    analysis_results = []
    total_articles = len(df)
    
    for idx, row in df.iterrows():
        try:
            result = determine_economic_relevance(row)
            # Convert keywords list to string for CSV output
            result['sector_keywords_matched'] = ', '.join(result['sector_keywords_matched'])
            analysis_results.append(result)
            
            # Update progress
            progress = (idx + 1) / total_articles
            progress_bar.progress(progress)
            status_text.text(f"Analyzing article {idx+1}/{total_articles}")
            
        except Exception as e:
            logging.error(f"Error processing article '{row['title']}': {e}")
            analysis_results.append({
                'relevance': "not relevant",
                'relevance_score': 0,
                'key_dimensions': [],
                'key_phrases': [],
                'reasoning': f"Error in processing: {e}",
                'sector_code': None,
                'sector_name': None,
                'sector_keywords_matched': ''
            })
    
    # Convert results to DataFrame
    analysis_df = pd.DataFrame(analysis_results)
    
    # Combine with original data
    combined_df = pd.concat([df, analysis_df], axis=1)
    
    # MODIFICATION: Add new 'sector_fullname' column
    combined_df['sector_fullname'] = combined_df.apply(
        lambda row: f"{row['sector_code']} {row['sector_name']}" 
        if pd.notnull(row['sector_code']) else None,
        axis=1
    )
    
    # Reorder columns to place sector_fullname after sector_name
    cols = combined_df.columns.tolist()
    sector_name_idx = cols.index('sector_name')
    cols.insert(sector_name_idx + 1, 'sector_fullname')
    cols.remove('sector_fullname')  # Remove duplicate from end
    combined_df = combined_df[cols]
    
    # Generate output filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    output_filename = f'berita_gorontaloprov_analyzed_{timestamp}.csv'
    
    # Save results
    combined_df.to_csv(output_filename, index=False)
    status_text.text(f"Analysis complete. Results saved to '{output_filename}'")
    
    return output_filename, combined_df

# --------------------- STREAMLIT APP ---------------------
def main():
    st.set_page_config(
        page_title="News Scraper & Analyzer",
        page_icon="📰",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    st.title("📰 News Scraper & Analyzer for Gorontalo Province")
    st.markdown("""
    This application scrapes news articles from [berita.gorontaloprov.go.id](https://berita.gorontaloprov.go.id)
    and analyzes them for economic relevance and sector classification.
    """)
    
    # Sidebar navigation
    st.sidebar.title("Navigation")
    app_mode = st.sidebar.radio("Choose a function:", 
                               ["Scrape News", "Analyze Data", "View Results"])
    
    if app_mode == "Scrape News":
        st.header("Scrape News Articles")
        
        col1, col2 = st.columns(2)
        with col1:
            start_page = st.number_input("Start Page", min_value=1, value=1)
        with col2:
            max_pages = st.number_input("Max Pages", min_value=1, value=5)
        
        if st.button("Start Scraping"):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            csv_filename, df = scrape_articles(start_page, max_pages, progress_bar, status_text)
            
            if csv_filename and df is not None:
                st.success(f"Scraping completed! Saved {len(df)} articles to {csv_filename}")
                
                # Show a sample of the data
                st.subheader("Sample of Scraped Data")
                st.dataframe(df.head())
                
                # Download button
                with open(csv_filename, "rb") as file:
                    st.download_button(
                        label="Download Scraped Data",
                        data=file,
                        file_name=os.path.basename(csv_filename),
                        mime="text/csv"
                    )
    
    elif app_mode == "Analyze Data":
        st.header("Analyze Scraped Data")
        
        # File uploader
        uploaded_file = st.file_uploader("Choose a CSV file", type="csv")
        
        if uploaded_file is not None:
            # Read the uploaded file
            df = pd.read_csv(uploaded_file)
            st.success(f"Loaded {len(df)} articles from {uploaded_file.name}")
            
            # Show a sample of the data
            st.subheader("Sample of Data to Analyze")
            st.dataframe(df.head())
            
            if st.button("Start Analysis"):
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                output_filename, analyzed_df = analyze_data(df, progress_bar, status_text)
                
                if output_filename and analyzed_df is not None:
                    st.success(f"Analysis completed! Results saved to {output_filename}")
                    
                    # Show analysis results
                    st.subheader("Analysis Results")
                    
                    # Summary statistics
                    relevant_count = analyzed_df[analyzed_df['relevance'] == "relevant"].shape[0]
                    st.metric("Relevant Articles", f"{relevant_count}/{len(analyzed_df)}")
                    
                    # Show relevant articles
                    st.subheader("Relevant Articles")
                    relevant_df = analyzed_df[analyzed_df['relevance'] == "relevant"]
                    st.dataframe(relevant_df[['title', 'relevance_score', 'sector_name']])
                    
                    # Sector distribution
                    st.subheader("Sector Distribution")
                    sector_counts = relevant_df['sector_name'].value_counts()
                    st.bar_chart(sector_counts)
                    
                    # Download button
                    with open(output_filename, "rb") as file:
                        st.download_button(
                            label="Download Analysis Results",
                            data=file,
                            file_name=os.path.basename(output_filename),
                            mime="text/csv"
                        )
    
    elif app_mode == "View Results":
        st.header("View Previous Results")
        
        # List available CSV files
        scraped_files = glob.glob("berita_gorontaloprov_scraped_*.csv")
        analyzed_files = glob.glob("berita_gorontaloprov_analyzed_*.csv")
        
        if scraped_files:
            st.subheader("Scraped Data Files")
            for file in scraped_files:
                file_time = os.path.getmtime(file)
                file_date = datetime.fromtimestamp(file_time).strftime('%Y-%m-%d %H:%M')
                st.write(f"- {file} (last modified: {file_date})")
                
                # View button for scraped files
                if st.button(f"View {file}"):
                    df = pd.read_csv(file)
                    st.dataframe(df)
                    
                    # Download button
                    with open(file, "rb") as f:
                        st.download_button(
                            label=f"Download {file}",
                            data=f,
                            file_name=file,
                            mime="text/csv"
                        )
        
        if analyzed_files:
            st.subheader("Analyzed Data Files")
            for file in analyzed_files:
                file_time = os.path.getmtime(file)
                file_date = datetime.fromtimestamp(file_time).strftime('%Y-%m-%d %H:%M')
                st.write(f"- {file} (last modified: {file_date})")
                
                # View button for analyzed files
                if st.button(f"View {file}"):
                    df = pd.read_csv(file)
                    st.dataframe(df)
                    
                    # Show summary
                    relevant_count = df[df['relevance'] == "relevant"].shape[0]
                    st.metric("Relevant Articles", f"{relevant_count}/{len(df)}")
                    
                    # Sector distribution
                    st.subheader("Sector Distribution")
                    sector_counts = df[df['relevance'] == "relevant"]['sector_name'].value_counts()
                    st.bar_chart(sector_counts)
                    
                    # Download button
                    with open(file, "rb") as f:
                        st.download_button(
                            label=f"Download {file}",
                            data=f,
                            file_name=file,
                            mime="text/csv"
                        )
        
        if not scraped_files and not analyzed_files:
            st.info("No previous results found.")

if __name__ == "__main__":
    main()