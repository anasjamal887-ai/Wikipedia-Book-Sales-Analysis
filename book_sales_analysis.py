import requests
from bs4 import BeautifulSoup
import pandas as pd
import numpy as np
from datetime import datetime
import re
import warnings
import os
import matplotlib.pyplot as plt
import json
import sys
import socket
import urllib3
from typing import List, Dict, Optional, Tuple

warnings.filterwarnings('ignore')
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

import matplotlib
matplotlib.use('Agg')
plt.style.use('seaborn-v0_8-whitegrid')

class NetworkTester:
    """Test network connectivity before scraping"""
    
    @staticmethod
    def test_connection(url: str = "https://en.wikipedia.org") -> bool:
        """Test if we can connect to Wikipedia"""
        print("Testing network connectivity...")
        
        try:
            # Test basic internet connectivity
            socket.create_connection(("8.8.8.8", 53), timeout=5)
            print(" Basic internet connectivity: OK")
        except:
            print("  No internet connection detected")
            return False
        
        try:
            socket.gethostbyname("wikipedia.org")
            print("  DNS resolution: OK")
        except:
            print("  Cannot resolve wikipedia.org")
            return False
        
        try:
            
            test_response = requests.head(url, timeout=10, verify=False)
            if test_response.status_code in [200, 301, 302]:
                print(f"  Can reach {url}: Status {test_response.status_code}")
                return True
            else:
                print(f"   Can reach {url} but got status: {test_response.status_code}")
                return True  # Still try scraping
        except requests.exceptions.SSLError:
            print("    SSL certificate error - trying without verification")
            return True
        except Exception as e:
            print(f"   Cannot connect to {url}: {e}")
            return False
        
        return True

class WikipediaBookScraper:
    """Scrape REAL book data from Wikipedia"""
    
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Cache-Control': 'max-age=0'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
    def scrape_with_retry(self, url: str, max_retries: int = 3) -> Optional[requests.Response]:
        """Scrape with retry logic"""
        for attempt in range(max_retries):
            try:
                print(f"   Attempt {attempt + 1}/{max_retries}...")
                
                # Try with verification first
                try:
                    response = self.session.get(url, timeout=15, verify=True)
                except requests.exceptions.SSLError:
                    # Try without SSL verification
                    print("   SSL error, trying without verification...")
                    response = self.session.get(url, timeout=15, verify=False)
                
                if response.status_code == 200:
                    return response
                elif response.status_code == 429:
                    print(f"    Rate limited. Waiting 5 seconds...")
                    import time
                    time.sleep(5)
                else:
                    print(f"    HTTP {response.status_code}")
                    
            except requests.exceptions.Timeout:
                print("    Timeout")
            except requests.exceptions.ConnectionError:
                print("    Connection error")
            except Exception as e:
                print(f"    Error: {e}")
        
        return None
    
    def scrape_real_books(self) -> Optional[List[Dict]]:
        """Scrape REAL book data from Wikipedia"""
        print("\n" + "="*70)
        print("STEP 1: SCRAPING REAL DATA FROM WIKIPEDIA")
        print("="*70)
        
        # Test connection first
        if not NetworkTester.test_connection():
            print("\n NETWORK DIAGNOSTICS FAILED")
            self._print_network_troubleshooting()
            return None
        
        url = "https://en.wikipedia.org/wiki/List_of_best-selling_books"
        print(f"\n Fetching: {url}")
        
        response = self.scrape_with_retry(url)
        if not response:
            print(" Failed to fetch Wikipedia page after all attempts")
            return None
        
        print(f" Successfully retrieved page ({len(response.content):,} bytes)")
        
        # Parse HTML
        soup = BeautifulSoup(response.content, 'html.parser')
        books_data = []
        
        # Find all tables that might contain book data
        tables = soup.find_all('table', {'class': 'wikitable'})
        if not tables:
            # Try alternative table detection
            tables = soup.find_all('table')
            print(f"  No 'wikitable' class found, using all tables: {len(tables)}")
        
        print(f" Found {len(tables)} potential data tables")
        
        total_books_extracted = 0
        
        for table_idx, table in enumerate(tables, 1):
            print(f"\n   Processing table {table_idx}/{len(tables)}...")
            
            # Extract table headers to understand structure
            headers = []
            header_row = table.find('tr')
            if header_row:
                headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]
                if headers:
                    print(f"   Table headers: {headers[:5]}...")
            
            rows = table.find_all('tr')[1:]  # Skip header row
            books_from_table = 0
            
            for row_idx, row in enumerate(rows, 1):
                try:
                    cells = row.find_all(['td', 'th'])
                    if len(cells) >= 2:  # At least title and some data
                        book_data = self.extract_book_data(cells, headers)
                        if book_data and book_data.get('title'):
                            books_data.append(book_data)
                            books_from_table += 1
                            
                            # Progress indicator
                            if books_from_table % 10 == 0:
                                print(f"     Extracted {books_from_table} books...")
                
                except Exception as e:
                    # Skip problematic rows but continue
                    continue
            
            print(f"    Extracted {books_from_table} books from table {table_idx}")
            total_books_extracted += books_from_table
        
        print(f"\n Total books extracted: {total_books_extracted}")
        
        if total_books_extracted == 0:
            print(" CRITICAL: No books could be extracted")
            print("   The Wikipedia page structure may have changed significantly.")
            print("   Let's try alternative scraping method...")
            
            # Try alternative method: look for book links
            alternative_books = self._scrape_alternative(soup)
            if alternative_books:
                books_data = alternative_books
                total_books_extracted = len(alternative_books)
                print(f" Alternative method found {total_books_extracted} books")
            else:
                return None
        
        # Filter out invalid entries
        valid_books = []
        for book in books_data:
            if book.get('title') and book.get('title').strip() and book.get('sales_millions'):
                valid_books.append(book)
        
        filtered_count = len(books_data) - len(valid_books)
        if filtered_count > 0:
            print(f" Filtered out {filtered_count} incomplete records")
        
        if not valid_books:
            print(" No valid books after filtering")
            return None
        
        print(f"\n FINAL: {len(valid_books)} valid book records ready for analysis")
        return valid_books
    
    def extract_book_data(self, cells: List, headers: List[str]) -> Optional[Dict]:
        """Extract book data from table cells"""
        try:
            book = {
                'title': '',
                'author': '',
                'year': None,
                'sales_millions': None,
                'language': '',
                'genre': '',
                'source': 'Wikipedia',
                'extraction_timestamp': datetime.now().isoformat()
            }
            
            # Try to identify columns based on headers
            column_mapping = {}
            for i, header in enumerate(headers[:len(cells)]):
                header_lower = header.lower()
                if 'title' in header_lower or 'book' in header_lower:
                    column_mapping['title'] = i
                elif 'author' in header_lower:
                    column_mapping['author'] = i
                elif 'year' in header_lower or 'published' in header_lower:
                    column_mapping['year'] = i
                elif 'sales' in header_lower or 'copies' in header_lower:
                    column_mapping['sales'] = i
                elif 'language' in header_lower:
                    column_mapping['language'] = i
                elif 'genre' in header_lower:
                    column_mapping['genre'] = i
            
            # Extract data using column mapping or positional guessing
            for i, cell in enumerate(cells):
                cell_text = cell.get_text(strip=True)
                
                # Title extraction (usually first column)
                if i == 0 and not book['title']:
                    title_link = cell.find('a')
                    if title_link:
                        # Try to get title from link title attribute
                        link_title = title_link.get('title', '')
                        if link_title and not 'page does not exist' in link_title.lower():
                            book['title'] = link_title
                        else:
                            book['title'] = title_link.get_text(strip=True)
                    else:
                        book['title'] = cell_text
                    
                    # Clean title
                    book['title'] = re.sub(r'\[\d+\]', '', book['title']).strip()
                
                # Author extraction (usually second column)
                elif i == 1 and not book['author']:
                    book['author'] = self._clean_author(cell_text)
                
                # Sales extraction
                if not book['sales_millions']:
                    sales = self._parse_sales(cell_text)
                    if sales:
                        book['sales_millions'] = sales
                
                # Year extraction
                if not book['year']:
                    year = self._parse_year(cell_text)
                    if year:
                        book['year'] = year
                
                # Language extraction
                if not book['language']:
                    language = self._detect_language(cell_text)
                    if language:
                        book['language'] = language
                
                # Genre extraction
                if not book['genre']:
                    genre = self._detect_genre(cell_text)
                    if genre:
                        book['genre'] = genre
            
            # Additional parsing for cells that might contain combined data
            for i, cell in enumerate(cells):
                cell_text = cell.get_text(strip=True)
                
                # Look for patterns like "Title by Author (Year)"
                if not book['author'] or not book['year']:
                    match = re.search(r'(.+?)\s+by\s+(.+?)\s*\((\d{4})\)', cell_text)
                    if match:
                        if not book['title']:
                            book['title'] = match.group(1).strip()
                        if not book['author']:
                            book['author'] = match.group(2).strip()
                        if not book['year']:
                            book['year'] = int(match.group(3))
            
            # Validate essential fields
            if not book['title'] or not book['sales_millions']:
                return None
            
            return book
            
        except Exception:
            return None
    
    def _clean_author(self, text: str) -> str:
        """Clean author name"""
        text = re.sub(r'\[\d+\]', '', text).strip()
        
        if text.lower().startswith('by '):
            return text[3:].strip()
        elif '[' in text and ']' in text:
            # Remove anything in brackets
            text = re.sub(r'\[.*?\]', '', text).strip()
        
        return text if text else 'Unknown'
    
    def _parse_sales(self, text: str) -> Optional[float]:
        """Parse sales figures"""
        try:
            # Remove citations and whitespace
            text = re.sub(r'\[\d+\]', '', text).strip()
            
            # Look for numbers with million/billion
            patterns = [
                r'([\d,]+\.?\d*)\s*million',  # 100 million
                r'([\d,]+\.?\d*)\s*billion',  # 1 billion
                r'([\d,]+\.?\d*)\s*000\s* million',  # 100,000 million
                r'\$?([\d,]+\.?\d*)',  # Just a number
            ]
            
            for pattern in patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    number_str = match.group(1).replace(',', '')
                    number = float(number_str)
                    
                    # Convert based on unit
                    if 'billion' in text.lower():
                        return number * 1000  # billion to millions
                    elif 'million' in text.lower():
                        return number
                    elif number > 1000:  # Probably already in millions
                        return number
                    else:
                        return number  # Assume millions
            
            return None
            
        except Exception:
            return None
    
    def _parse_year(self, text: str) -> Optional[int]:
        """Parse year from text"""
        try:
            # Look for 4-digit years
            match = re.search(r'\b(1[4-9]\d{2}|20[0-2]\d)\b', text)
            if match:
                year = int(match.group())
                if 1400 <= year <= datetime.now().year:
                    return year
        except Exception:
            pass
        return None
    
    def _detect_language(self, text: str) -> str:
        """Detect language from text"""
        text_lower = text.lower()
        
        languages = {
            'english': ['english', 'eng', 'en'],
            'french': ['french', 'fr', 'français'],
            'spanish': ['spanish', 'es', 'español'],
            'chinese': ['chinese', 'zh', '中文'],
            'japanese': ['japanese', 'ja', '日本語'],
            'german': ['german', 'de', 'deutsch'],
            'italian': ['italian', 'it', 'italiano'],
            'russian': ['russian', 'ru', 'русский'],
            'arabic': ['arabic', 'ar', 'العربية'],
            'portuguese': ['portuguese', 'pt', 'português'],
        }
        
        for lang, keywords in languages.items():
            for keyword in keywords:
                if keyword in text_lower:
                    return lang.capitalize()
        
        return ''
    
    def _detect_genre(self, text: str) -> str:
        """Detect genre from text"""
        text_lower = text.lower()
        
        genres = {
            'Fiction': ['fiction', 'novel'],
            'Non-fiction': ['non-fiction', 'nonfiction'],
            'Fantasy': ['fantasy'],
            'Science Fiction': ['science fiction', 'sci-fi', 'sf'],
            'Mystery': ['mystery', 'thriller', 'crime'],
            'Biography': ['biography', 'autobiography'],
            'Children': ['children', "children's", 'kids'],
            'Historical': ['historical'],
            'Romance': ['romance'],
            'Horror': ['horror'],
        }
        
        for genre, keywords in genres.items():
            for keyword in keywords:
                if keyword in text_lower:
                    return genre
        
        return ''
    
    def _scrape_alternative(self, soup: BeautifulSoup) -> List[Dict]:
        """Alternative scraping method"""
        books = []
        
        # Look for list items that might contain books
        list_items = soup.find_all(['li', 'tr'])
        
        for item in list_items:
            text = item.get_text(strip=True)
            
            # Pattern: "Book Title (Author, Year) - X million copies"
            patterns = [
                r'"(.+?)"\s+by\s+(.+?)\s*\((\d{4})\)[^.]*?([\d,]+\.?\d*)\s*million',
                r'(.+?)\s+\((.+?),\s*(\d{4})\)[^.]*?([\d,]+\.?\d*)\s*million',
                r'(.+?)\s+—\s+(.+?)\s*\((\d{4})\)[^.]*?([\d,]+\.?\d*)\s*million',
            ]
            
            for pattern in patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    try:
                        book = {
                            'title': match.group(1).strip(),
                            'author': match.group(2).strip(),
                            'year': int(match.group(3)),
                            'sales_millions': float(match.group(4).replace(',', '')),
                            'language': self._detect_language(text),
                            'genre': self._detect_genre(text),
                            'source': 'Wikipedia (alternative)',
                            'extraction_timestamp': datetime.now().isoformat()
                        }
                        books.append(book)
                        break
                    except Exception:
                        continue
        
        return books
    
    def _print_network_troubleshooting(self):
        """Print network troubleshooting tips"""
        print("\n" + "="*70)
        print("NETWORK TROUBLESHOOTING")
        print("="*70)
        print("\nIf you're seeing connection errors, try these solutions:")
        print("\n1. CHECK INTERNET CONNECTION:")
        print("   • Make sure you're connected to the internet")
        print("   • Try visiting https://en.wikipedia.org in your browser")
        
        print("\n2. FIREWALL/PROXY ISSUES:")
        print("   • If behind a firewall/proxy, you may need to configure it")
        print("   • Try running in a different network (mobile hotspot, etc.)")
        
        print("\n3. PYTHON REQUESTS CONFIGURATION:")
        print("   • Install/update requests library: pip install --upgrade requests")
        print("   • Install certifi for SSL certificates: pip install certifi")
        
        print("\n4. TRY DIFFERENT APPROACHES:")
        print("   • Run the script from a different location")
        print("   • Use a VPN if Wikipedia is blocked in your region")
        print("   • Try during off-peak hours")
        
        print("\n5. ALTERNATIVE DATA SOURCES:")
        print("   • Contact your instructor about alternative data sources")
        print("   • Use the Wikipedia API instead of web scraping")
        
        print("\n" + "="*70)

def create_data_files(books_data: List[Dict]) -> Tuple[Optional[pd.DataFrame], Optional[str], Optional[str]]:
    """Create CSV and JSON files from scraped data"""
    if not books_data:
        print(" No data to save")
        return None, None, None
    
    print("\n" + "="*70)
    print("STEP 2: CREATING DATA FILES")
    print("="*70)
    
    # Create DataFrame
    df = pd.DataFrame(books_data)
    
    # Filter invalid records
    initial_count = len(df)
    df = df.dropna(subset=['title', 'sales_millions'])
    df = df[df['title'].str.strip() != '']
    filtered_count = len(df)
    
    if filtered_count < initial_count:
        print(f" Filtered out {initial_count - filtered_count} incomplete records")
    
    if len(df) == 0:
        print(" No valid records after filtering")
        return None, None, None
    
    # Create timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Save CSV
    csv_filename = f"REAL_wikipedia_books_{timestamp}.csv"
    try:
        df.to_csv(csv_filename, index=False, encoding='utf-8')
        print(f" CSV saved: {csv_filename}")
        print(f"   Records: {len(df):,}")
    except Exception as e:
        print(f" Failed to save CSV: {e}")
        return None, None, None
    
    # Save JSON
    json_filename = f"REAL_wikipedia_books_{timestamp}.json"
    try:
        json_data = {
            "metadata": {
                "source": "Wikipedia - List of best-selling books",
                "url": "https://en.wikipedia.org/wiki/List_of_best-selling_books",
                "extraction_date": datetime.now().isoformat(),
                "total_records": len(df),
                "description": "Real book data scraped from Wikipedia"
            },
            "statistics": {
                "sales": {
                    "total_books": len(df),
                    "average_sales": float(df['sales_millions'].mean()),
                    "max_sales": float(df['sales_millions'].max()),
                    "min_sales": float(df['sales_millions'].min()),
                    "total_copies": float(df['sales_millions'].sum() * 1000000)
                }
            },
            "books": df.to_dict('records')
        }
        
        with open(json_filename, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)
        
        print(f" JSON saved: {json_filename}")
        
    except Exception as e:
        print(f" Failed to save JSON: {e}")
        json_filename = None
    
    # Display statistics
    print(f"\n DATA STATISTICS:")
    print(f"   • Total books: {len(df):,}")
    
    if 'sales_millions' in df.columns:
        sales = df['sales_millions']
        print(f"   • Sales range: {sales.min():.1f}M to {sales.max():.1f}M")
        print(f"   • Average sales: {sales.mean():.1f}M")
        print(f"   • Total copies: {sales.sum():.0f} million")
    
    if 'year' in df.columns:
        years = df['year'].dropna()
        if len(years) > 0:
            print(f"   • Year range: {int(years.min())} to {int(years.max())}")
    
    if 'language' in df.columns:
        languages = df[df['language'] != '']['language']
        if len(languages) > 0:
            print(f"   • Unique languages: {languages.nunique()}")
            print(f"   • Most common: {languages.mode().iloc[0] if not languages.mode().empty else 'N/A'}")
    
    # Preview data
    print(f"\n DATA PREVIEW (first 5 records):")
    print(df[['title', 'author', 'year', 'sales_millions', 'language']].head().to_string(index=False))
    
    return df, csv_filename, json_filename

def create_visualizations(df: pd.DataFrame):
    """Create visualization charts"""
    if df is None or len(df) == 0:
        print(" No data for visualizations")
        return
    
    print("\n" + "="*70)
    print("STEP 3: CREATING VISUALIZATIONS")
    print("="*70)
    
    # Create charts directory
    charts_dir = "REAL_Book_Charts"
    os.makedirs(charts_dir, exist_ok=True)
    
    print(f"📁 Saving charts to: {charts_dir}/")
    
    # Chart 1: Sales Distribution
    print("1. Creating Sales Distribution Chart...")
    if 'sales_millions' in df.columns:
        sales_data = df['sales_millions'].dropna()
        if len(sales_data) > 0:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
            fig.suptitle('Book Sales Analysis from Wikipedia', fontsize=16, fontweight='bold')
            
            # Histogram
            ax1.hist(sales_data, bins=15, color='steelblue', edgecolor='black', alpha=0.7)
            ax1.set_xlabel('Sales (Millions)', fontweight='bold')
            ax1.set_ylabel('Number of Books', fontweight='bold')
            ax1.set_title('Distribution of Sales', fontsize=12)
            ax1.grid(True, alpha=0.3)
            
            # Add statistics lines
            mean_val = sales_data.mean()
            median_val = sales_data.median()
            ax1.axvline(mean_val, color='red', linestyle='--', label=f'Mean: {mean_val:.1f}M')
            ax1.axvline(median_val, color='green', linestyle='--', label=f'Median: {median_val:.1f}M')
            ax1.legend()
            
            # Box plot
            ax2.boxplot(sales_data, vert=True, patch_artist=True)
            ax2.set_ylabel('Sales (Millions)', fontweight='bold')
            ax2.set_title('Sales Range', fontsize=12)
            ax2.grid(True, alpha=0.3)
            
            plt.tight_layout()
            plt.savefig(f'{charts_dir}/1_Sales_Distribution.png', dpi=150, bbox_inches='tight')
            plt.close()
            print("    Saved: 1_Sales_Distribution.png")
    
    # Chart 2: Publication Timeline
    print("2. Creating Publication Timeline Chart...")
    if 'year' in df.columns:
        years = df['year'].dropna()
        if len(years) > 0:
            plt.figure(figsize=(12, 6))
            
            # Count books by decade
            df['decade'] = (df['year'] // 10) * 10
            decade_counts = df['decade'].value_counts().sort_index()
            
            plt.bar(decade_counts.index, decade_counts.values, width=8, color='forestgreen', alpha=0.7)
            plt.xlabel('Decade', fontweight='bold')
            plt.ylabel('Number of Books', fontweight='bold')
            plt.title('Publications by Decade', fontsize=14, fontweight='bold')
            plt.grid(True, alpha=0.3, axis='y')
            
            plt.tight_layout()
            plt.savefig(f'{charts_dir}/2_Publication_Timeline.png', dpi=150, bbox_inches='tight')
            plt.close()
            print("    Saved: 2_Publication_Timeline.png")
    
    # Chart 3: Top Authors
    print("3. Creating Top Authors Chart...")
    if 'author' in df.columns:
        author_counts = df['author'].value_counts().head(15)
        if len(author_counts) > 0:
            plt.figure(figsize=(10, 8))
            
            colors = plt.cm.viridis(np.linspace(0, 1, len(author_counts)))
            bars = plt.barh(range(len(author_counts)), author_counts.values, color=colors)
            plt.yticks(range(len(author_counts)), author_counts.index)
            plt.xlabel('Number of Books', fontweight='bold')
            plt.title('Top 15 Authors', fontsize=14, fontweight='bold')
            plt.grid(True, alpha=0.3, axis='x')
            
            # Add count labels
            for i, (bar, count) in enumerate(zip(bars, author_counts.values)):
                plt.text(bar.get_width(), i, f' {count}', va='center')
            
            plt.tight_layout()
            plt.savefig(f'{charts_dir}/3_Top_Authors.png', dpi=150, bbox_inches='tight')
            plt.close()
            print("    Saved: 3_Top_Authors.png")
    
    # Chart 4: Language Distribution
    print("4. Creating Language Distribution Chart...")
    if 'language' in df.columns:
        language_data = df[df['language'] != '']['language']
        if len(language_data) > 0:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 7))
            fig.suptitle('Language Distribution of Best-Selling Books', fontsize=16, fontweight='bold')
            
            # Bar chart
            lang_counts = language_data.value_counts()
            if len(lang_counts) > 0:
                ax1.bar(range(len(lang_counts)), lang_counts.values, color='coral', alpha=0.7)
                ax1.set_xticks(range(len(lang_counts)))
                ax1.set_xticklabels(lang_counts.index, rotation=45, ha='right')
                ax1.set_ylabel('Number of Books', fontweight='bold')
                ax1.set_title('Books by Language', fontsize=12)
                ax1.grid(True, alpha=0.3, axis='y')
            
            # Pie chart
            if len(lang_counts) > 0:
                top_languages = lang_counts.head(8)
                ax2.pie(top_languages.values, labels=top_languages.index, autopct='%1.1f%%',
                       startangle=90, colors=plt.cm.Set3(np.linspace(0, 1, len(top_languages))))
                ax2.set_title('Language Distribution', fontsize=12)
                ax2.axis('equal')
            
            plt.tight_layout()
            plt.savefig(f'{charts_dir}/4_Language_Distribution.png', dpi=150, bbox_inches='tight')
            plt.close()
            print("    Saved: 4_Language_Distribution.png")
    
    # Chart 5: Sales vs Year
    print("5. Creating Sales vs Year Chart...")
    if 'year' in df.columns and 'sales_millions' in df.columns:
        valid_data = df.dropna(subset=['year', 'sales_millions'])
        if len(valid_data) > 0:
            plt.figure(figsize=(12, 7))
            
            plt.scatter(valid_data['year'], valid_data['sales_millions'],
                       s=50, alpha=0.6, c=valid_data['sales_millions'], cmap='viridis')
            
            plt.xlabel('Publication Year', fontweight='bold')
            plt.ylabel('Sales (Millions)', fontweight='bold')
            plt.title('Sales vs Publication Year', fontsize=14, fontweight='bold')
            plt.grid(True, alpha=0.3)
            
            # Add colorbar
            plt.colorbar(label='Sales (Millions)')
            
            # Add trend line
            if len(valid_data) > 5:
                x = valid_data['year']
                y = valid_data['sales_millions']
                z = np.polyfit(x, y, 1)
                p = np.poly1d(z)
                plt.plot(sorted(x), p(sorted(x)), 'r--', label='Trend')
                plt.legend()
            
            plt.tight_layout()
            plt.savefig(f'{charts_dir}/5_Sales_vs_Year.png', dpi=150, bbox_inches='tight')
            plt.close()
            print("    Saved: 5_Sales_vs_Year.png")
    
    # Chart 6: Data Dashboard
    print("6. Creating Data Dashboard...")
    plt.figure(figsize=(14, 10))
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle('Book Data Analysis Dashboard', fontsize=16, fontweight='bold')
    
    # Subplot 1: Sales categories
    axes[0, 0].axis('off')
    if 'sales_millions' in df.columns:
        sales_text = "SALES CATEGORIES:\n\n"
        categories = {
            '100M+ copies': (df['sales_millions'] >= 100).sum(),
            '50-100M copies': ((df['sales_millions'] >= 50) & (df['sales_millions'] < 100)).sum(),
            '20-50M copies': ((df['sales_millions'] >= 20) & (df['sales_millions'] < 50)).sum(),
            '10-20M copies': ((df['sales_millions'] >= 10) & (df['sales_millions'] < 20)).sum(),
            '<10M copies': (df['sales_millions'] < 10).sum()
        }
        
        for category, count in categories.items():
            percentage = (count / len(df)) * 100
            sales_text += f"{category}: {count} ({percentage:.1f}%)\n"
        
        axes[0, 0].text(0.1, 0.9, sales_text, fontsize=10, family='monospace',
                       transform=axes[0, 0].transAxes, verticalalignment='top')
    
    axes[0, 0].set_title('Sales Distribution', fontweight='bold')
    
    # Subplot 2: Top 5 books
    axes[0, 1].axis('off')
    if 'title' in df.columns and 'sales_millions' in df.columns:
        top_books = df.nlargest(5, 'sales_millions')
        books_text = "TOP 5 BEST-SELLERS:\n\n"
        for idx, row in top_books.iterrows():
            short_title = row['title'][:25] + '...' if len(row['title']) > 25 else row['title']
            books_text += f"{short_title}\n{row['sales_millions']:.1f}M\n"
        
        axes[0, 1].text(0.1, 0.9, books_text, fontsize=10, family='monospace',
                       transform=axes[0, 1].transAxes, verticalalignment='top')
    
    axes[0, 1].set_title('Top Sellers', fontweight='bold')
    
    # Subplot 3: Data completeness
    axes[1, 0].axis('off')
    completeness_text = "DATA COMPLETENESS:\n\n"
    total = len(df)
    
    fields = ['title', 'author', 'year', 'sales_millions', 'language']
    for field in fields:
        if field in df.columns:
            if field == 'language':
                complete = (df[field] != '').sum()
            else:
                complete = df[field].notna().sum()
            
            percentage = (complete / total) * 100
            completeness_text += f"{field}: {complete}/{total} ({percentage:.1f}%)\n"
    
    axes[1, 0].text(0.1, 0.9, completeness_text, fontsize=10, family='monospace',
                   transform=axes[1, 0].transAxes, verticalalignment='top')
    axes[1, 0].set_title('Data Quality', fontweight='bold')
    
    # Subplot 4: Summary statistics
    axes[1, 1].axis('off')
    summary_text = "SUMMARY:\n\n"
    summary_text += f"Total Books: {len(df):,}\n"
    summary_text += f"Data Source: Wikipedia\n"
    summary_text += f"Extraction: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
    
    if 'sales_millions' in df.columns:
        sales = df['sales_millions']
        summary_text += f"Total Copies Sold: {sales.sum():.0f}M\n"
        summary_text += f"Average Sales: {sales.mean():.1f}M\n"
        summary_text += f"Maximum Sales: {sales.max():.1f}M\n"
    
    axes[1, 1].text(0.1, 0.9, summary_text, fontsize=10, family='monospace',
                   transform=axes[1, 1].transAxes, verticalalignment='top',
                   bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.5))
    axes[1, 1].set_title('Overall Statistics', fontweight='bold')
    
    plt.tight_layout()
    plt.savefig(f'{charts_dir}/6_Data_Dashboard.png', dpi=150, bbox_inches='tight')
    plt.close()
    print("    Saved: 6_Data_Dashboard.png")
    
    print(f"\n All 6 charts created successfully!")
    print(f" Location: {os.path.abspath(charts_dir)}/")

def main():
    """Main execution function"""
    print("="*80)
    print("📚 BOOK DATA ANALYSIS SYSTEM - REAL WIKIPEDIA DATA ONLY")
    print("="*80)
    
    print("\n  IMPORTANT: This script requires internet connection to Wikipedia.")
    print("   It will NOT work with sample data - only real Wikipedia data.")
    
    # Create scraper instance
    scraper = WikipediaBookScraper()
    
    # Scrape data
    books_data = scraper.scrape_real_books()
    
    if not books_data:
        print("\n" + "="*80)
        print(" FAILED: Could not retrieve data from Wikipedia")
        print("="*80)
        
        # Ask user what they want to do
        print("\nOptions:")
        print("1. Check your internet connection and try again")
        print("2. Contact your instructor for help")
        print("3. If Wikipedia is blocked, ask about alternative data sources")
        
        return
    
    # Create data files
    df, csv_file, json_file = create_data_files(books_data)
    
    if df is None:
        print("\n Failed to create data files")
        return
    
    # Create visualizations
    create_visualizations(df)
    
    # Final summary
    print("\n" + "="*80)
    print(" SUCCESS: REAL DATA ANALYSIS COMPLETED")
    print("="*80)
    
    print(f"\n OUTPUT FILES CREATED:")
    print(f"   • CSV Data: {csv_file}")
    if json_file:
        print(f"   • JSON Data: {json_file}")
    print(f"   • Charts: REAL_Book_Charts/ directory with 6 PNG files")
    
    print(f"\n DATA SUMMARY:")
    print(f"   • Total books analyzed: {len(df):,}")
    
    if 'sales_millions' in df.columns:
        top_book = df.nlargest(1, 'sales_millions').iloc[0]
        print(f"   • Top seller: {top_book['title']} ({top_book['sales_millions']:.1f}M copies)")
    
    if 'language' in df.columns:
        languages = df[df['language'] != '']['language']
        if len(languages) > 0:
            print(f"   • Languages represented: {languages.nunique()}")
    
    print(f"\n Files saved in: {os.getcwd()}")
    print("="*80)

if __name__ == "__main__":
    # Check requirements
    print(" Checking requirements...")
    
    required = {
        'requests': 'requests',
        'pandas': 'pandas',
        'numpy': 'numpy',
        'matplotlib': 'matplotlib',
        'bs4': 'beautifulsoup4'
    }
    
    missing = []
    for module, package in required.items():
        try:
            __import__(module)
            print(f"    {package}")
        except ImportError:
            print(f"    {package}")
            missing.append(package)
    
    if missing:
        print(f"\n Missing packages: {', '.join(missing)}")
        print(f"   Install with: pip install {' '.join(missing)}")
        sys.exit(1)
    
    print("\n All requirements satisfied!")
    
    # Run main function
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Process interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)