import requests
from bs4 import BeautifulSoup
import re

url = "https://www.amac.org.cn/xwfb/tzgg/"
response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
soup = BeautifulSoup(response.content, 'html.parser')

# 保存HTML以便查看
with open('/tmp/page.html', 'w', encoding='utf-8') as f:
    f.write(soup.prettify())

print("页面标题:", soup.title.string if soup.title else "无标题")

# 查找所有链接
links = soup.find_all('a')
print(f"\n找到 {len(links)} 个链接")

# 查找可能包含公告的容器
# 常见模式：包含"通知"、"公告"、"tzgg"等class或id
containers = soup.find_all(class_=re.compile(r'tzgg|notice|announce|list'))
if not containers:
    containers = soup.find_all(id=re.compile(r'tzgg|notice|announce|list'))
if not containers:
    # 查找包含日期的元素
    containers = soup.find_all(text=re.compile(r'\d{4}-\d{2}-\d{2}'))
    if containers:
        print("找到包含日期的元素")

print(f"\n找到 {len(containers)} 个可能容器")

# 查找表格
tables = soup.find_all('table')
print(f"找到 {len(tables)} 个表格")

# 查找列表
uls = soup.find_all('ul')
print(f"找到 {len(uls)} 个ul列表")

# 输出前5个ul的内容
for i, ul in enumerate(uls[:5]):
    print(f"\n--- UL {i+1} ---")
    lis = ul.find_all('li')
    print(f"包含 {len(lis)} 个li")
    for j, li in enumerate(lis[:3]):
        text = li.get_text(strip=True)
        if text:
            print(f"  LI {j+1}: {text[:100]}...")
    # 如果有链接
    links_in_ul = ul.find_all('a')
    for j, link in enumerate(links_in_ul[:3]):
        href = link.get('href', '')
        text = link.get_text(strip=True)
        if text or href:
            print(f"  链接 {j+1}: {text[:50]} -> {href}")

# 查找所有带书名号的文本
book_title_pattern = re.compile(r'《([^》]+)》')
book_titles = soup.find_all(text=book_title_pattern)
print(f"\n找到 {len(book_titles)} 个带书名号的文本")
for i, text in enumerate(book_titles[:10]):
    if len(text.strip()) > 0:
        print(f"  {i+1}: {text.strip()[:100]}")

# 查找附件链接（常见：pdf, doc, docx）
attachment_links = []
for link in links:
    href = link.get('href', '').lower()
    if any(ext in href for ext in ['.pdf', '.doc', '.docx', '.xls', '.xlsx']):
        attachment_links.append(link)

print(f"\n找到 {len(attachment_links)} 个附件链接")
for i, link in enumerate(attachment_links[:5]):
    href = link.get('href', '')
    text = link.get_text(strip=True)
    print(f"  附件 {i+1}: {text[:50]} -> {href}")