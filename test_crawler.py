import sys
sys.path.insert(0, '/workspace/projects/src')

from langchain.tools import ToolRuntime

class MockRuntime:
    def __init__(self):
        self.context = None

# 测试导入
try:
    from tools.policy_crawler import update_policy_database
    print("✓ Successfully imported update_policy_database tool")
    
    # 创建模拟runtime
    runtime = MockRuntime()
    
    # 测试工具调用（可能会进行实际网络请求）
    print("Testing tool invocation...")
    result = update_policy_database.invoke({"runtime": runtime})
    print("Tool returned:", result[:500] if result else "Empty result")
    
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()