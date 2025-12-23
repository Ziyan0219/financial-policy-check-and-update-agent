import os
import re
import time
import json
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
from io import BytesIO
from langchain.tools import tool, ToolRuntime

from .policy_search import add_policy_chunk, get_all_chunks
from .deprecated_policy_tracker import track_deprecated_policy, DeprecationStatus

class AMACCrawler:
    """AMAC政策公告爬虫"""
    
    def __init__(self, base_url: str = "https://www.amac.org.cn/xwfb/tzgg/"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })
        
    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """获取页面并解析为BeautifulSoup"""
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            response.encoding = 'utf-8'
            return BeautifulSoup(response.text, 'html.parser')
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None
    
    def parse_announcement_list(self, soup: BeautifulSoup) -> List[Dict]:
        """
        解析公告列表页面。
        返回公告列表，每个公告包含：title, link, date, has_book_title
        """
        announcements = []
        
        # 查找公告列表区域 - 根据实际页面结构
        # 页面结构：<div class="c-box"> <ul> <li> <a href="...">标题</a> <span>日期</span> </li> </ul> </div>
        cbox = soup.find('div', class_='c-box')
        if not cbox:
            # 备用选择器
            cbox = soup.find('div', class_='content-right')
        
        if cbox:
            # 查找ul
            ul = cbox.find('ul')
            if ul:
                for li in ul.find_all('li'):
                    # 查找链接和日期
                    link_tag = li.find('a')
                    date_tag = li.find('span') or li.find('i') or li.find('em')
                    
                    if not link_tag:
                        continue
                    
                    title = link_tag.get_text(strip=True)
                    link = link_tag.get('href', '')
                    date_text = date_tag.get_text(strip=True) if date_tag else ""
                    
                    # 转换为完整URL
                    if link and not link.startswith(('http://', 'https://')):
                        link = urljoin(self.base_url, link)
                    
                    # 检查是否包含书名号
                    has_book_title = bool(re.search(r'《([^》]+)》', title))
                    
                    announcements.append({
                        'title': title,
                        'link': link,
                        'date': date_text,
                        'has_book_title': has_book_title,
                        'processed': False
                    })
        
        # 如果没找到，回退到原始方法
        if not announcements:
            for ul in soup.find_all('ul'):
                for li in ul.find_all('li'):
                    link_tag = li.find('a')
                    date_tag = li.find('i') or li.find('span')
                    
                    if not link_tag or not date_tag:
                        continue
                    
                    title = link_tag.get_text(strip=True)
                    link = link_tag.get('href', '')
                    date_text = date_tag.get_text(strip=True)
                    
                    if link and not link.startswith(('http://', 'https://')):
                        link = urljoin(self.base_url, link)
                    
                    has_book_title = bool(re.search(r'《([^》]+)》', title))
                    
                    announcements.append({
                        'title': title,
                        'link': link,
                        'date': date_text,
                        'has_book_title': has_book_title,
                        'processed': False
                    })
        
        return announcements
    
    def extract_pdf_links_from_detail(self, soup: BeautifulSoup, page_url: str = None) -> List[str]:
        """
        从公告详情页提取PDF附件链接。
        优先查找正文区域下方的PDF链接，支持多种常见网站结构。
        
        Args:
            soup: BeautifulSoup对象
            page_url: 详情页URL，用于解析相对链接
            
        Returns:
            PDF链接列表
        """
        pdf_links = []
        seen_urls = set()
        
        # 使用传入的page_url或默认base_url
        base_url = page_url if page_url else self.base_url
        
        # 首先，尝试定位正文区域
        content_selectors = [
            'div.content', 'div.article', 'div.text', 'div.detail',
            'div.news-content', 'div.news-detail', 'div.news-text',
            'div.article-content', 'div.article-body', 'div.main-content',
            'div.entry-content', 'div.post-content', 'div.story-content',
            '[class*="content"]', '[class*="article"]', '[class*="text"]',
            '[class*="detail"]', '[class*="news"]', '[class*="main"]'
        ]
        
        content_area = None
        for selector in content_selectors:
            content_area = soup.select_one(selector)
            if content_area:
                print(f"  Found content area with selector: {selector}")
                break
        
        # 如果没有找到特定内容区域，使用整个soup
        search_areas = [content_area] if content_area else [soup]
        
        for area in search_areas:
            if area is None:
                continue
                
            # 方法1：查找所有PDF链接
            for link in area.find_all('a'):
                href = link.get('href', '')
                if not href:
                    continue
                    
                href_lower = href.lower()
                if href_lower.endswith('.pdf'):
                    # 转换为完整URL
                    full_url = urljoin(base_url, href)
                    if full_url not in seen_urls:
                        seen_urls.add(full_url)
                        pdf_links.append(full_url)
                        print(f"    Found PDF link: {href}")
            
            # 方法2：查找包含特定文本的链接（如"附件"、"下载"、"PDF"）
            pdf_keywords = ['附件', '下载', 'pdf', 'PDF', '文件', '文档', '附件下载', '下载附件']
            for keyword in pdf_keywords:
                for link in area.find_all('a', string=re.compile(keyword)):
                    href = link.get('href', '')
                    if href:
                        # 检查是否可能是PDF（通过URL模式）
                        if re.search(r'\.pdf($|\?|#)', href, re.IGNORECASE):
                            full_url = urljoin(base_url, href)
                            if full_url not in seen_urls:
                                seen_urls.add(full_url)
                                pdf_links.append(full_url)
                                print(f"    Found PDF link via keyword '{keyword}': {href}")
        
        # 方法3：查找所有链接，检查href属性是否包含"pdf"（不区分大小写）
        for link in soup.find_all('a'):
            href = link.get('href', '')
            if href and 'pdf' in href.lower() and not href.lower().endswith('.pdf'):
                # 可能是指向PDF的链接但没有.pdf扩展名
                full_url = urljoin(base_url, href)
                if full_url not in seen_urls:
                    seen_urls.add(full_url)
                    pdf_links.append(full_url)
                    print(f"    Found PDF link via 'pdf' in URL: {href}")
        
        # 去重并返回
        return list(seen_urls)
    
    def download_pdf(self, pdf_url: str) -> Optional[BytesIO]:
        """下载PDF文件"""
        try:
            response = self.session.get(pdf_url, timeout=30)
            response.raise_for_status()
            return BytesIO(response.content)
        except Exception as e:
            print(f"Error downloading PDF {pdf_url}: {e}")
            return None
    
    def extract_text_from_pdf(self, pdf_content: BytesIO) -> str:
        """从PDF提取文本"""
        try:
            reader = PdfReader(pdf_content)
            text = ""
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            return text
        except Exception as e:
            print(f"Error extracting text from PDF: {e}")
            return ""
    
    def analyze_announcement_content(self, soup: BeautifulSoup) -> Dict:
        """
        分析公告正文内容，识别政策废止关系。
        返回分析结果。
        """
        # 获取正文文本
        content_div = soup.find('div', class_=re.compile(r'content|article|text'))
        if not content_div:
            # 尝试查找其他常见容器
            content_div = soup.find('div', id=re.compile(r'content|article|text'))
        
        content_text = content_div.get_text(strip=True) if content_div else ""
        
        # 查找废止关键词
        废止_keywords = ['废止', '废除', '停止执行', '失效', '不再适用', '替代', '取代', '更新']
        废止_patterns = []
        
        for keyword in 废止_keywords:
            if keyword in content_text:
                # 查找包含该关键词的句子
                sentences = re.split(r'[。！？]', content_text)
                for sentence in sentences:
                    if keyword in sentence:
                        废止_patterns.append(sentence.strip())
        
        # 提取被废止的政策名称（带书名号）
        deprecated_policies = re.findall(r'《([^》]+)》', content_text)
        
        return {
            'content_length': len(content_text),
            'deprecated_policies': deprecated_policies,
            '废止_patterns': 废止_patterns,
            'has_deprecation': len(deprecated_policies) > 0 or len(废止_patterns) > 0
        }
    
    def process_announcement(self, announcement: Dict) -> Dict:
        """
        处理单个公告。
        返回处理结果。
        """
        result = {
            'title': announcement['title'],
            'link': announcement['link'],
            'processed': False,
            'pdf_downloaded': False,
            'text_extracted': False,
            'added_to_index': False,
            'analysis': {}
        }
        
        # 只处理带书名号的公告
        if not announcement['has_book_title']:
            result['reason'] = 'No book title in title'
            return result
        
        print(f"Processing announcement: {announcement['title'][:50]}...")
        
        # 访问详情页
        soup = self.fetch_page(announcement['link'])
        if not soup:
            result['reason'] = 'Failed to fetch detail page'
            return result
        
        # 分析公告内容
        analysis = self.analyze_announcement_content(soup)
        result['analysis'] = analysis
        
        # 跟踪废弃政策
        if analysis['has_deprecation'] and analysis['deprecated_policies']:
            print(f"  Found {len(analysis['deprecated_policies'])} deprecated policies")
            
            # 从公告标题中提取日期
            date_match = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', announcement['title'])
            deprecation_date = ""
            if date_match:
                deprecation_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"
            else:
                # 使用当前日期作为备选
                deprecation_date = datetime.now().strftime("%Y-%m-%d")
            
            # 确定废止状态
            status = DeprecationStatus.FULLY_DEPRECATED
            title_lower = announcement['title'].lower()
            if '部分废止' in title_lower or '部分停止执行' in title_lower:
                status = DeprecationStatus.PARTIALLY_DEPRECATED
            elif '更新' in title_lower or '修订' in title_lower:
                status = DeprecationStatus.UPDATED
            elif '替代' in title_lower or '取代' in title_lower:
                status = DeprecationStatus.SUPERSEDED
            elif '到期' in title_lower or '失效' in title_lower:
                status = DeprecationStatus.EXPIRED
            
            # 记录每个被废止的政策
            for policy_name in analysis['deprecated_policies']:
                full_policy_name = f"《{policy_name}》"
                
                # 尝试查找替代政策
                replacement_policy = None
                # 在废止模式中查找可能的替代政策
                for pattern in analysis['废止_patterns']:
                    if '替代' in pattern or '取代' in pattern:
                        # 尝试提取替代政策名称
                        replacement_match = re.search(r'《([^》]+)》', pattern)
                        if replacement_match:
                            replacement_policy = f"《{replacement_match.group(1)}》"
                            break
                
                # 添加跟踪记录
                track_deprecated_policy(
                    policy_name=full_policy_name,
                    original_title=announcement['title'],
                    deprecation_date=deprecation_date,
                    deprecation_basis=announcement['title'],
                    deprecation_url=announcement['link'],
                    status=status.value,
                    replacement_policy=replacement_policy,
                    notes="; ".join(analysis['废止_patterns']) if analysis['废止_patterns'] else None
                )
        
        # 提取PDF链接
        pdf_links = self.extract_pdf_links_from_detail(soup, page_url=announcement['link'])
        if not pdf_links:
            result['reason'] = 'No PDF attachments found'
            # 输出详情页的部分HTML，用于调试
            print(f"  No PDF links found. Detail page HTML snippet (first 2000 chars):")
            print(f"    {str(soup)[:2000]}")
            return result
        
        # 下载并处理第一个PDF（通常只有一个）
        pdf_url = pdf_links[0]
        pdf_content = self.download_pdf(pdf_url)
        if not pdf_content:
            result['reason'] = 'Failed to download PDF'
            return result
        
        result['pdf_downloaded'] = True
        
        # 提取文本
        text = self.extract_text_from_pdf(pdf_content)
        if not text:
            result['reason'] = 'Failed to extract text from PDF'
            return result
        
        result['text_extracted'] = True
        
        # 添加到索引
        # 使用公告标题作为政策标题，PDF文本作为内容
        add_policy_chunk(announcement['title'], text)
        result['added_to_index'] = True
        result['processed'] = True
        
        return result
    
    def crawl(self, max_pages: int = 100) -> Dict:
        """
        主爬虫函数。
        返回爬取结果统计。
        """
        print(f"Starting crawl from {self.base_url} (max_pages={max_pages})")
        
        stats = {
            'total_announcements': 0,
            'with_book_title': 0,
            'processed': 0,
            'successful': 0,
            'failed': 0,
            'start_time': datetime.now().isoformat(),
            'pages_crawled': 0,
            'results': []
        }
        
        # 抓取多页
        for page in range(1, max_pages + 1):
            page_url = self.base_url
            if page == 1:
                # 第一页可能是 index_1.html 或直接是 base_url
                # 先尝试 base_url
                pass
            else:
                # AMAC网站分页模式可能是 /index_2.html 或 ?page=2
                # 尝试常见分页模式
                if self.base_url.endswith('/'):
                    page_url = f"{self.base_url}index_{page}.html"
                else:
                    page_url = f"{self.base_url}/index_{page}.html"
            
            print(f"  Crawling page {page}: {page_url}")
            
            soup = self.fetch_page(page_url)
            if not soup:
                print(f"  Failed to fetch page {page}")
                if page == 1:
                    stats['error'] = 'Failed to fetch main page'
                    return stats
                else:
                    # 如果后续页面失败，可能是没有更多页面了
                    print(f"  No more pages, stopping at page {page-1}")
                    break
            
            stats['pages_crawled'] += 1
            
            # 解析公告列表
            announcements = self.parse_announcement_list(soup)
            if not announcements:
                print(f"  No announcements found on page {page}")
                break
            
            print(f"  Found {len(announcements)} announcements on page {page}")
            
            # 处理带书名号的公告
            page_successful = 0
            page_failed = 0
            
            for announcement in announcements:
                stats['total_announcements'] += 1
                if announcement['has_book_title']:
                    stats['with_book_title'] += 1
                    
                    result = self.process_announcement(announcement)
                    stats['results'].append(result)
                    
                    if result['processed']:
                        stats['successful'] += 1
                        page_successful += 1
                        stats['processed'] += 1
                    else:
                        stats['failed'] += 1
                        page_failed += 1
                        print(f"    Failed to process: {announcement['title'][:50]}... - {result.get('reason', 'Unknown')}")
            
            print(f"  Page {page} results: {page_successful} successful, {page_failed} failed")
            
            # 如果一页都没有成功处理，可能是分页模式不对
            if page_successful == 0 and page_failed > 0:
                print(f"  Warning: No announcements processed on page {page}, checking alternative pagination...")
                # 可以在这里添加其他分页模式的尝试
        
        stats['end_time'] = datetime.now().isoformat()
        print(f"Crawl completed. Pages: {stats['pages_crawled']}, Total: {stats['total_announcements']}, With book title: {stats['with_book_title']}, Successful: {stats['successful']}, Failed: {stats['failed']}")
        
        return stats

# 全局爬虫实例
_crawler = AMACCrawler()

@tool
def update_policy_database(runtime: ToolRuntime) -> str:
    """
    更新政策数据库，从AMAC官网抓取最新政策公告。
    输入：无
    输出：返回更新结果摘要。
    """
    try:
        print("Starting policy database update...")
        
        # 执行爬取 - 全量扫描，抓取100页
        stats = _crawler.crawl(max_pages=100)
        
        # 生成摘要
        summary = f"政策数据库更新完成！\n\n"
        summary += f"📊 详细统计信息：\n"
        summary += f"• 抓取页面数：{stats['pages_crawled']}\n"
        summary += f"• 发现公告总数：{stats['total_announcements']}\n"
        summary += f"• 带书名号公告（政策类）：{stats['with_book_title']}\n"
        summary += f"• 成功处理政策文件：{stats['successful']}\n"
        summary += f"• 处理失败：{stats['failed']}\n"
        summary += f"• 开始时间：{stats['start_time']}\n"
        summary += f"• 结束时间：{stats['end_time']}\n\n"
        
        if stats['successful'] > 0:
            summary += "✅ 政策库已更新，您现在可以搜索最新的政策内容了。\n"
        else:
            summary += "ℹ️ 本次未发现新的政策更新。\n"
        
        # 如果有分析结果，添加详细信息
        deprecated_count = sum(1 for r in stats['results'] if r.get('analysis', {}).get('has_deprecation', False))
        if deprecated_count > 0:
            summary += f"\n⚠️ 发现 {deprecated_count} 个公告涉及政策废止/更新。\n"
        
        return summary
        
    except Exception as e:
        return f"更新政策数据库时发生错误：{str(e)}"