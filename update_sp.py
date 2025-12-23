import json
import os

config_path = "/workspace/projects/config/agent_llm_config.json"

with open(config_path, 'r', encoding='utf-8') as f:
    data = json.load(f)

# 获取当前sp
sp = data['sp']

# 在"能力"部分添加新项
# 找到"# 能力"的位置
lines = sp.split('\n')
new_lines = []
for i, line in enumerate(lines):
    new_lines.append(line)
    if line.strip() == '# 能力':
        # 在下一行后插入新项
        # 找到下一个非空行的位置
        j = i + 1
        while j < len(lines) and lines[j].startswith('-'):
            j += 1
        # 在j位置插入
        new_lines.insert(j, '- 政策更新：可以从AMAC官网自动抓取最新政策公告，更新政策数据库。')

# 重建sp
new_sp = '\n'.join(new_lines)
data['sp'] = new_sp

# 写回文件
with open(config_path, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print("Updated system prompt.")