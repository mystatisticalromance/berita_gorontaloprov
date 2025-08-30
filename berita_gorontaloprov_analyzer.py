import pandas as pd
import re
import numpy as np
from nltk import word_tokenize
from nltk.corpus import stopwords
import nltk
import logging
import os
import sys
import subprocess
import tkinter as tk
from tkinter import messagebox, filedialog

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Download NLP resources
nltk.download('punkt', quiet=True)
nltk.download('stopwords', quiet=True)

# Initialize language tools
id_stopwords = set(stopwords.words('indonesian'))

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

def show_completion_popup(output_path):
    """Show popup with output directory and open it"""
    output_dir = os.path.dirname(os.path.abspath(output_path))
    
    # Create and configure popup window
    root = tk.Tk()
    root.withdraw()  # Hide the main window
    root.attributes('-topmost', True)  # Ensure popup appears on top
    
    # Show messagebox with directory info
    messagebox.showinfo(
        "Analysis Complete", 
        f"Results saved to:\n{output_path}\n\nOpening directory: {output_dir}",
        parent=root
    )
    
    # Open the output directory
    try:
        if sys.platform == 'win32':
            os.startfile(output_dir)
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', output_dir])
        else:
            subprocess.Popen(['xdg-open', output_dir])
    except Exception as e:
        logging.error(f"Could not open directory: {e}")
    
    root.destroy()

def select_input_file():
    """Open file dialog to select input CSV file"""
    root = tk.Tk()
    root.withdraw()  # Hide the main window
    root.attributes('-topmost', True)  # Bring dialog to front
    
    # Configure file dialog
    file_path = filedialog.askopenfilename(
        title="Select Input CSV File",
        filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")]
    )
    
    root.destroy()
    return file_path

def main():
    logging.info("Starting economic relevance analysis")
    
    # Select input file via GUI
    input_filename = select_input_file()
    
    # Check if user canceled file selection
    if not input_filename:
        logging.error("File selection canceled by user")
        return
    
    logging.info(f"Selected input file: {input_filename}")
    
    # Extract timestamp from input filename (format: YYYYMMDD_HHMM)
    timestamp_match = re.search(r'(\d{8}_\d{4})\.csv$', input_filename)
    if timestamp_match:
        file_timestamp = timestamp_match.group(1)
        logging.info(f"Extracted timestamp from filename: {file_timestamp}")
    else:
        file_timestamp = "TIMESTAMP"
        logging.warning("Could not extract timestamp from input filename")
    
    # Load data
    try:
        df = pd.read_csv(input_filename)
        logging.info(f"Loaded {len(df)} articles")
    except Exception as e:
        logging.error(f"Error loading CSV file: {e}")
        return
    
    # Analyze articles and collect results
    analysis_results = []
    for _, row in df.iterrows():
        try:
            result = determine_economic_relevance(row)
            # Convert keywords list to string for CSV output
            result['sector_keywords_matched'] = ', '.join(result['sector_keywords_matched'])
            analysis_results.append(result)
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
    
    # Generate output filename with extracted timestamp
    output_filename = f'berita_gorontaloprov_analyzed_{file_timestamp}.csv'
    
    # Save results
    combined_df.to_csv(output_filename, index=False)
    logging.info(f"Analysis complete. Results saved to '{output_filename}'")
    
    # Print summary
    relevant_count = combined_df[combined_df['relevance'] == "relevant"].shape[0]
    logging.info(f"Relevant articles identified: {relevant_count}/{len(df)} ({relevant_count/len(df):.0%})")
    print("\nSample of relevant articles:")
    print(combined_df[combined_df['relevance'] == "relevant"][['title', 'relevance_score', 'sector_name']].head(3))
    
    # Print sample reasoning
    if relevant_count > 0:
        sample = combined_df[combined_df['relevance'] == "relevant"].iloc[0]
        print("\nSample reasoning for a relevant article:")
        print(f"Title: {sample['title']}")
        print(f"Score: {sample['relevance_score']}/10")
        print(f"Reasoning: {sample['reasoning']}")
        print(f"Key Phrases: {', '.join(sample['key_phrases'])}")
        print(f"Sector: {sample['sector_name']}")
        print(f"Matched Keywords: {sample['sector_keywords_matched']}")
    
    # Show completion popup and open directory
    show_completion_popup(output_filename)

if __name__ == "__main__":
    main()