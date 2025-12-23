import os
import json
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from coze_coding_utils.runtime_ctx.context import default_headers
from utils.helper.graph_helper import is_dev_env
from tools.policy_search import search_policy
from tools.policy_crawler import update_policy_database
from tools.deprecated_policy_tracker import query_deprecated_policies

LLM_CONFIG = "config/agent_llm_config.json"

in_memory_checkpointer = None

# 开发环境默认使用内存记忆, 生产环境默认无记忆
if is_dev_env():
    in_memory_checkpointer = MemorySaver()

def build_agent(ctx=None):
    workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    config_path = os.path.join(workspace_path, LLM_CONFIG)
    
    with open(config_path, 'r', encoding='utf-8') as f:
        cfg = json.load(f)
    
    api_key = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")
    base_url = os.getenv("COZE_INTEGRATION_MODEL_BASE_URL")
    
    llm = ChatOpenAI(
        model=cfg['config'].get("model", "doubao-seed-1-6-251015"),
        api_key=api_key,
        base_url=base_url,
        temperature=cfg['config'].get('temperature', 0.7),
        streaming=True,
        timeout=cfg['config'].get('timeout', 600),
        extra_body={
            "thinking": {
                "type": cfg['config'].get('thinking', 'disabled')
            }
        },
        default_headers=default_headers(ctx) if ctx else {}
    )
    
    # 工具列表
    tools = [search_policy, update_policy_database, query_deprecated_policies]
    
    global in_memory_checkpointer
    agent = create_agent(
        model=llm,
        system_prompt=cfg.get("sp"),
        tools=tools,
        checkpointer=in_memory_checkpointer
    )
    
    return agent