import os
import json
from datetime import datetime
from typing import List, Dict, Optional, Set
from dataclasses import dataclass, asdict
from enum import Enum
from langchain.tools import tool, ToolRuntime

class DeprecationStatus(Enum):
    """废止状态枚举"""
    FULLY_DEPRECATED = "fully_deprecated"  # 完全废止
    PARTIALLY_DEPRECATED = "partially_deprecated"  # 部分废止
    UPDATED = "updated"  # 更新（有新版）
    SUPERSEDED = "superseded"  # 被替代
    EXPIRED = "expired"  # 到期失效

@dataclass
class DeprecatedPolicy:
    """废弃政策记录"""
    policy_name: str  # 政策名称（带书名号）
    original_title: str  # 原始标题
    deprecation_date: str  # 废止日期
    deprecation_basis: str  # 废止依据（公告标题）
    deprecation_url: str  # 废止公告URL
    status: DeprecationStatus  # 废止状态
    replacement_policy: Optional[str] = None  # 替代政策
    notes: Optional[str] = None  # 备注
    created_at: str = None  # 记录创建时间
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()
    
    def to_dict(self):
        """转换为字典"""
        data = asdict(self)
        data['status'] = self.status.value
        return data
    
    @classmethod
    def from_dict(cls, data: Dict):
        """从字典创建"""
        data['status'] = DeprecationStatus(data['status'])
        return cls(**data)

class DeprecatedPolicyTracker:
    """废弃政策跟踪器"""
    
    def __init__(self, data_file: str = "assets/deprecated_policies.json"):
        workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
        self.data_file = os.path.join(workspace_path, data_file)
        self.policies: List[DeprecatedPolicy] = []
        self.load()
    
    def load(self):
        """加载数据"""
        if not os.path.exists(self.data_file):
            self.policies = []
            return
        
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.policies = [DeprecatedPolicy.from_dict(item) for item in data]
            print(f"Loaded {len(self.policies)} deprecated policy records")
        except Exception as e:
            print(f"Error loading deprecated policies: {e}")
            self.policies = []
    
    def save(self):
        """保存数据"""
        os.makedirs(os.path.dirname(self.data_file), exist_ok=True)
        
        data = [policy.to_dict() for policy in self.policies]
        
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"Saved {len(self.policies)} deprecated policy records")
    
    def add_deprecated_policy(self, 
                            policy_name: str,
                            original_title: str,
                            deprecation_date: str,
                            deprecation_basis: str,
                            deprecation_url: str,
                            status: DeprecationStatus,
                            replacement_policy: Optional[str] = None,
                            notes: Optional[str] = None) -> bool:
        """
        添加废弃政策记录
        
        Args:
            policy_name: 政策名称（如《私募投资基金监督管理暂行办法》）
            original_title: 原始公告标题
            deprecation_date: 废止日期
            deprecation_basis: 废止依据（哪个公告）
            deprecation_url: 废止公告URL
            status: 废止状态
            replacement_policy: 替代政策
            notes: 备注
        
        Returns:
            bool: 是否成功添加
        """
        # 检查是否已存在
        existing = self.find_by_policy_name(policy_name)
        if existing:
            print(f"Policy {policy_name} already exists in deprecated records")
            return False
        
        policy = DeprecatedPolicy(
            policy_name=policy_name,
            original_title=original_title,
            deprecation_date=deprecation_date,
            deprecation_basis=deprecation_basis,
            deprecation_url=deprecation_url,
            status=status,
            replacement_policy=replacement_policy,
            notes=notes
        )
        
        self.policies.append(policy)
        self.save()
        print(f"Added deprecated policy: {policy_name} ({status.value})")
        return True
    
    def find_by_policy_name(self, policy_name: str) -> Optional[DeprecatedPolicy]:
        """根据政策名称查找"""
        for policy in self.policies:
            if policy.policy_name == policy_name:
                return policy
        return None
    
    def find_by_status(self, status: DeprecationStatus) -> List[DeprecatedPolicy]:
        """根据状态查找"""
        return [p for p in self.policies if p.status == status]
    
    def get_all(self) -> List[DeprecatedPolicy]:
        """获取所有记录"""
        return self.policies.copy()
    
    def get_recent(self, limit: int = 10) -> List[DeprecatedPolicy]:
        """获取最近添加的记录"""
        sorted_policies = sorted(self.policies, 
                               key=lambda x: x.created_at, 
                               reverse=True)
        return sorted_policies[:limit]
    
    def search(self, keyword: str) -> List[DeprecatedPolicy]:
        """搜索政策"""
        keyword_lower = keyword.lower()
        results = []
        
        for policy in self.policies:
            if (keyword_lower in policy.policy_name.lower() or
                keyword_lower in policy.original_title.lower() or
                (policy.replacement_policy and keyword_lower in policy.replacement_policy.lower()) or
                (policy.notes and keyword_lower in policy.notes.lower())):
                results.append(policy)
        
        return results
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        stats = {
            'total': len(self.policies),
            'by_status': {},
            'recent_additions': len([p for p in self.policies 
                                   if (datetime.now() - datetime.fromisoformat(p.created_at)).days < 30])
        }
        
        for status in DeprecationStatus:
            count = len(self.find_by_status(status))
            stats['by_status'][status.value] = count
        
        return stats

# 全局跟踪器实例
_tracker = DeprecatedPolicyTracker()

# 工具函数
def track_deprecated_policy(policy_name: str,
                          original_title: str,
                          deprecation_date: str,
                          deprecation_basis: str,
                          deprecation_url: str,
                          status: str = "fully_deprecated",
                          replacement_policy: Optional[str] = None,
                          notes: Optional[str] = None) -> bool:
    """
    跟踪废弃政策
    
    Args:
        policy_name: 政策名称
        original_title: 原始标题
        deprecation_date: 废止日期
        deprecation_basis: 废止依据
        deprecation_url: 废止公告URL
        status: 废止状态字符串
        replacement_policy: 替代政策
        notes: 备注
    
    Returns:
        bool: 是否成功添加
    """
    try:
        status_enum = DeprecationStatus(status)
        return _tracker.add_deprecated_policy(
            policy_name=policy_name,
            original_title=original_title,
            deprecation_date=deprecation_date,
            deprecation_basis=deprecation_basis,
            deprecation_url=deprecation_url,
            status=status_enum,
            replacement_policy=replacement_policy,
            notes=notes
        )
    except ValueError:
        print(f"Invalid status: {status}")
        return False

def get_deprecated_policies(keyword: Optional[str] = None) -> List[Dict]:
    """
    获取废弃政策列表
    
    Args:
        keyword: 搜索关键词
    
    Returns:
        List[Dict]: 政策列表
    """
    if keyword:
        policies = _tracker.search(keyword)
    else:
        policies = _tracker.get_all()
    
    return [policy.to_dict() for policy in policies]

def get_deprecation_statistics() -> Dict:
    """获取废止统计"""
    return _tracker.get_statistics()

# LangChain 工具
@tool
def query_deprecated_policies(keyword: Optional[str] = None, runtime: ToolRuntime = None) -> str:
    """
    查询废弃政策历史记录。
    
    输入（可选）: 搜索关键词，例如"私募基金"或"监督管理"
    输出: 返回废弃政策列表，包含政策名称、废止日期、废止依据和状态。
    """
    try:
        policies = get_deprecated_policies(keyword)
        
        if not policies:
            if keyword:
                return f"未找到包含关键词'{keyword}'的废弃政策记录。"
            else:
                return "当前没有废弃政策记录。"
        
        # 格式化输出
        result = "📋 **废弃政策历史记录**\n\n"
        
        for i, policy in enumerate(policies, 1):
            result += f"{i}. **政策名称**: {policy['policy_name']}\n"
            result += f"   **原始标题**: {policy['original_title'][:100]}...\n"
            result += f"   **废止日期**: {policy['deprecation_date']}\n"
            result += f"   **废止状态**: {policy['status']}\n"
            
            if policy['replacement_policy']:
                result += f"   **替代政策**: {policy['replacement_policy']}\n"
            
            if policy['notes']:
                result += f"   **废止依据**: {policy['notes'][:150]}...\n"
            
            result += f"   **废止公告**: {policy['deprecation_url']}\n"
            result += "\n"
        
        # 添加统计信息
        stats = get_deprecation_statistics()
        result += f"📊 **统计信息**: 共 {stats['total']} 条记录"
        
        if stats['by_status']:
            result += "，按状态分布："
            for status, count in stats['by_status'].items():
                if count > 0:
                    result += f" {status}({count})"
        
        return result
        
    except Exception as e:
        return f"查询废弃政策时发生错误：{str(e)}"