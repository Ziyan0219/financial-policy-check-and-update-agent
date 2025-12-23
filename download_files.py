import requests
import os

url1 = "https://coze-coding-project.tos.coze.site/create_attachment/2025-12-23/696420613499496_4810d5a81629615c8d3bbaa5290a2aaf_%E6%99%BA%E8%83%BD%E4%BD%93%E5%B9%B3%E5%8F%B0%E8%BF%81%E7%A7%BB%E6%96%87%E6%A1%A3.md?sign=4888528003-2589c81ad0-0-27f019e5071f4829648a5aee92edd8c67fdf78adce2fb96ca5e88786d6156aae"
url2 = "https://coze-coding-project.tos.coze.site/create_attachment/2025-12-23/696420613499496_e0d6b7daee346a9279b0ff3d2967cb90_%E7%A7%81%E5%8B%9F%E8%82%A1%E6%9D%83%E5%9F%BA%E9%87%91%E6%B3%95%E5%BE%8B%E6%B3%95%E8%A7%84%E6%B1%87%E7%BC%96%EF%BC%88%E6%88%AA%E8%87%B3%E5%88%B020180503%EF%BC%89.docx?sign=4888528013-7baaecf224-0-2883f5b073c8ce063f75fd59aecb53cbd660d3df4e76e67d123a8d0be3caf499"

def download_file(url, filename):
    response = requests.get(url)
    response.raise_for_status()
    with open(filename, 'wb') as f:
        f.write(response.content)
    print(f"Downloaded {filename}")

if __name__ == "__main__":
    os.makedirs("/tmp/agent_docs", exist_ok=True)
    md_path = "/tmp/agent_docs/迁移文档.md"
    docx_path = "/tmp/agent_docs/基础条款.docx"
    download_file(url1, md_path)
    download_file(url2, docx_path)
    # 读取内容
    with open(md_path, 'r', encoding='utf-8') as f:
        md_content = f.read()
    print("MD content length:", len(md_content))
    # 打印前500字符
    print(md_content[:500])
    # docx 需要额外库，先不读