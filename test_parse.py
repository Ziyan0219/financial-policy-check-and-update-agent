import sys
sys.path.append('src')

from tools.policy_crawler import AMACCrawler
import requests
from bs4 import BeautifulSoup

url = "https://www.amac.org.cn/xwfb/tzgg/"
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

response = requests.get(url, headers=headers, timeout=30)
response.encoding = 'utf-8'
soup = BeautifulSoup(response.text, 'html.parser')

crawler = AMACCrawler()
announcements = crawler.parse_announcement_list(soup)

print(f"Found {len(announcements)} announcements")
for i, ann in enumerate(announcements[:10]):
    print(f"{i+1}. Title: {ann['title'][:80]}...")
    print(f"   Link: {ann['link']}")
    print(f"   Date: {ann['date']}")
    print(f"   Has book title: {ann['has_book_title']}")
    print()