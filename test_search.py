import sys
sys.path.insert(0, '/workspace/projects/src')

from tools.policy_search import search_policy

# 模拟ToolRuntime
class MockRuntime:
    def __init__(self):
        self.context = None

runtime = MockRuntime()

# 测试查询
query = "合格投资者"
result = search_policy(query, runtime)
print("搜索结果:")
print(result)