import requests
from bs4 import BeautifulSoup
import re

url = "https://www.amac.org.cn/xwfb/tzgg/"
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

response = requests.get(url, headers=headers, timeout=30)
response.encoding = 'utf-8'
soup = BeautifulSoup(response.text, 'html.parser')

print("Page title:", soup.title)
print("\nLooking for announcement lists...")

# 查找所有ul
for i, ul in enumerate(soup.find_all('ul')):
    print(f"\n=== UL {i} ===")
    # 打印ul的class和id
    attrs = []
    if ul.get('class'):
        attrs.append(f"class={ul.get('class')}")
    if ul.get('id'):
        attrs.append(f"id={ul.get('id')}")
    print(f"Attributes: {', '.join(attrs)}")
    
    # 打印前5个li
    for j, li in enumerate(ul.find_all('li')[:5]):
        print(f"  LI {j}:")
        # 查找所有a标签
        for a in li.find_all('a'):
            print(f"    A href: {a.get('href', '')}")
            print(f"    A text: {a.get_text(strip=True)}")
        # 查找所有i标签
        for i_tag in li.find_all('i'):
            print(f"    I text: {i_tag.get_text(strip=True)}")
        print()

print("\n=== Searching for specific patterns ===")
# 查找包含"通知公告"或类似文本的区域
for div in soup.find_all('div'):
    if '通知' in div.get_text() or '公告' in div.get_text():
        div_class = div.get('class', [])
        div_id = div.get('id', '')
        print(f"Div class={div_class}, id={div_id}")
        # 查看内部结构
        for child in div.children:
            if child.name:
                print(f"  {child.name}: {child.get('class', '')}")

print("\n=== Looking for pagination ===")
for a in soup.find_all('a'):
    href = a.get('href', '')
    if 'index' in href or 'page' in href:
        print(f"Pagination link: {href} - text: {a.get_text(strip=True)}")