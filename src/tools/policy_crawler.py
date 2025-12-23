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
        
        # 查找公告列表的ul（根据页面分析）
        # 页面结构：<ul> <li> <span></span> <a href="...">标题</a> <i>日期</i> </li> </ul>
        for ul in soup.find_all('ul'):
            for li in ul.find_all('li'):
                # 查找链接和日期
                link_tag = li.find('a')
                date_tag = li.find('i')
                
                if not link_tag or not date_tag:
                    continue
                
                title = link_tag.get_text(strip=True)
                link = link_tag.get('href', '')
                date_text = date_tag.get_text(strip=True)
                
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
        
        return announcements
    
    def extract_pdf_links_from_detail(self, soup: BeautifulSoup) -> List[str]:
        """
        从公告详情页提取PDF附件链接。
        """
        pdf_links = []
        
        # 查找所有链接
        for link in soup.find_all('a'):
            href = link.get('href', '').lower()
            if href.endswith('.pdf'):
                # 转换为完整URL
                full_url = urljoin(self.base_url, href)
                pdf_links.append(full_url)
        
        return pdf_links
    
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
        
        # 提取PDF链接
        pdf_links = self.extract_pdf_links_from_detail(soup)
        if not pdf_links:
            result['reason'] = 'No PDF attachments found'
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
    
    def crawl(self, max_pages: int = 1) -> Dict:
        """
        主爬虫函数。
        返回爬取结果统计。
        """
        print(f"Starting crawl from {self.base_url}")
        
        stats = {
            'total_announcements': 0,
            'with_book_title': 0,
            'processed': 0,
            'successful': 0,
            'failed': 0,
            'start_time': datetime.now().isoformat(),
            'results': []
        }
        
        # 抓取第一页
        soup = self.fetch_page(self.base_url)
        if not soup:
            stats['error'] = 'Failed to fetch main page'
            return stats
        
        # 解析公告列表
        announcements = self.parse_announcement_list(soup)
        stats['total_announcements'] = len(announcements)
        stats['with_book_title'] = sum(1 for a in announcements if a['has_book_title'])
        
        print(f"Found {len(announcements)} announcements, {stats['with_book_title']} with book titles")
        
        # 处理带书名号的公告
        for announcement in announcements:
            if announcement['has_book_title']:
                result = self.process_announcement(announcement)
                stats['results'].append(result)
                
                if result['processed']:
                    stats['successful'] += 1
                    stats['processed'] += 1
                else:
                    stats['failed'] += 1
        
        stats['end_time'] = datetime.now().isoformat()
        print(f"Crawl completed. Successful: {stats['successful']}, Failed: {stats['failed']}")
        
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
        
        # 执行爬取
        stats = _crawler.crawl(max_pages=1)
        
        # 生成摘要
        summary = f"政策数据库更新完成！\n\n"
        summary += f"📊 统计信息：\n"
        summary += f"• 发现公告总数：{stats['total_announcements']}\n"
        summary += f"• 带书名号公告：{stats['with_book_title']}\n"
        summary += f"• 成功处理：{stats['successful']}\n"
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