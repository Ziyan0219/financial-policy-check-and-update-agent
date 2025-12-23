import os
import re
import json
from typing import List, Tuple, Optional
from rank_bm25 import BM25Okapi
from docx2python import docx2python
from langchain.tools import tool, ToolRuntime

# 全局变量，用于缓存索引
_policy_index = None
_policy_chunks = []
_CHUNKS_FILE = "assets/policy_chunks.json"

def load_policy_document(file_path: str) -> List[Tuple[str, str]]:
    """
    加载DOCX文档，并按条款分割成文本块。
    分割规则：按'第X条'分割，每个块包含条款标题和内容。
    返回块列表。
    """
    print(f"Loading policy document from {file_path}")
    doc = docx2python(file_path)
    full_text = doc.text
    doc.close()
    
    # 按行分割
    lines = full_text.split('\n')
    chunks = []
    current_chunk = []
    current_title = ""
    
    # 正则表达式匹配“第X条”或“第X条【标题】”
    pattern = re.compile(r'^第[零一二三四五六七八九十百千\d]+条')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 检查是否为新条款开始
        if pattern.match(line):
            # 保存之前的块
            if current_chunk:
                chunk_text = '\n'.join(current_chunk)
                chunks.append((current_title, chunk_text))
                current_chunk = []
            current_title = line
            current_chunk.append(line)
        else:
            current_chunk.append(line)
    
    # 添加最后一个块
    if current_chunk:
        chunk_text = '\n'.join(current_chunk)
        chunks.append((current_title, chunk_text))
    
    print(f"Loaded {len(chunks)} policy chunks")
    return chunks

def save_chunks_to_file(chunks: List[Tuple[str, str]]):
    """
    将政策块保存到JSON文件。
    """
    workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    file_path = os.path.join(workspace_path, _CHUNKS_FILE)
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    
    # 转换为可序列化的格式
    serializable_chunks = []
    for title, content in chunks:
        serializable_chunks.append({
            "title": title,
            "content": content,
            "status": "active"  # 默认状态为有效
        })
    
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(serializable_chunks, f, ensure_ascii=False, indent=2)
    
    print(f"Saved {len(chunks)} chunks to {file_path}")

def load_chunks_from_file() -> List[Tuple[str, str]]:
    """
    从JSON文件加载政策块。
    """
    workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    file_path = os.path.join(workspace_path, _CHUNKS_FILE)
    
    if not os.path.exists(file_path):
        return []
    
    with open(file_path, 'r', encoding='utf-8') as f:
        serializable_chunks = json.load(f)
    
    chunks = []
    for item in serializable_chunks:
        chunks.append((item["title"], item["content"]))
    
    print(f"Loaded {len(chunks)} chunks from {file_path}")
    return chunks

def build_bm25_index(chunks: List[Tuple[str, str]]):
    """
    构建BM25索引。
    返回BM25Okapi实例和对应的块列表。
    """
    # 将块内容分词（简单的中文分词：按字符分割）
    tokenized_chunks = []
    for title, content in chunks:
        # 简单分词：按字符分割，过滤空格
        tokens = [c for c in content if c.strip()]
        tokenized_chunks.append(tokens)
    
    bm25 = BM25Okapi(tokenized_chunks)
    return bm25, chunks

def get_policy_index():
    """
    获取政策索引，如果未加载则加载。
    返回 (bm25, chunks)
    """
    global _policy_index, _policy_chunks
    if _policy_index is None:
        # 首先尝试从文件加载
        chunks = load_chunks_from_file()
        if not chunks:
            # 如果文件不存在，从原始DOCX加载
            docx_path = "/tmp/agent_docs/基础条款.docx"
            if not os.path.exists(docx_path):
                # 尝试从assets目录加载
                workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
                docx_path = os.path.join(workspace_path, "assets/基础条款.docx")
                if not os.path.exists(docx_path):
                    raise FileNotFoundError("Policy document not found.")
            chunks = load_policy_document(docx_path)
            # 保存到文件
            save_chunks_to_file(chunks)
        
        bm25, chunks = build_bm25_index(chunks)
        _policy_index = bm25
        _policy_chunks = chunks
    return _policy_index, _policy_chunks

def add_policy_chunk(title: str, content: str):
    """
    添加新的政策条款块。
    """
    global _policy_index, _policy_chunks
    # 确保索引已加载
    get_policy_index()
    
    # 添加到块列表
    _policy_chunks.append((title, content))
    
    # 重建索引
    _policy_index, _policy_chunks = build_bm25_index(_policy_chunks)
    
    # 保存到文件
    save_chunks_to_file(_policy_chunks)
    
    print(f"Added policy chunk: {title[:50]}...")

def get_all_chunks() -> List[Tuple[str, str]]:
    """
    获取所有政策块。
    """
    _, chunks = get_policy_index()
    return chunks

def clear_index():
    """
    清空索引（用于测试）。
    """
    global _policy_index, _policy_chunks
    _policy_index = None
    _policy_chunks = []
    print("Index cleared")

@tool
def search_policy(query: str, runtime: ToolRuntime) -> str:
    """
    搜索私募基金相关政策条款。
    输入：查询字符串，例如“合格投资者的标准是什么？”
    输出：返回最相关的政策条款文本，包含出处（条款标题）。
    """
    try:
        bm25, chunks = get_policy_index()
        # 对查询进行分词
        tokenized_query = [c for c in query if c.strip()]
        # 获取相关性分数
        scores = bm25.get_scores(tokenized_query)
        # 获取前3个最相关的块
        top_n = 3
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_n]
        
        if not top_indices:
            return "未找到相关政策条款。"
        
        results = []
        for idx in top_indices:
            title, content = chunks[idx]
            # 截断内容，避免过长
            if len(content) > 500:
                content = content[:500] + "..."
            results.append(f"【{title}】\n{content}")
        
        return "\n\n".join(results)
    except Exception as e:
        return f"搜索时发生错误：{str(e)}"