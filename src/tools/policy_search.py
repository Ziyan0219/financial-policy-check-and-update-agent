import os
import re
from typing import List, Tuple
from rank_bm25 import BM25Okapi
from docx2python import docx2python
from langchain.tools import tool, ToolRuntime

# 全局变量，用于缓存索引
_policy_index = None
_policy_chunks = []

def load_policy_document(file_path: str) -> List[str]:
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
        # 文件路径
        docx_path = "/tmp/agent_docs/基础条款.docx"
        if not os.path.exists(docx_path):
            # 尝试从assets目录加载
            workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
            docx_path = os.path.join(workspace_path, "assets/基础条款.docx")
            if not os.path.exists(docx_path):
                raise FileNotFoundError("Policy document not found.")
        chunks = load_policy_document(docx_path)
        bm25, chunks = build_bm25_index(chunks)
        _policy_index = bm25
        _policy_chunks = chunks
    return _policy_index, _policy_chunks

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