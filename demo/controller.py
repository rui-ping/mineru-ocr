# controller.py - 批量处理 pdfs/ 下所有 PDF 文件
# 输出：每个 PDF 生成对应的 Markdown，并用 OCR 替换图片

import sys
import subprocess
import os

def run_in_conda_env(env_name, command):
    """在指定的 Conda 环境中运行命令（Windows & Linux 兼容）"""
    full_command = [
        "conda", "run", "-n", env_name,
        "--no-capture-output" # 禁止 Conda 捕获命令的输出（确保命令的打印信息能直接显示在终端，方便调试）
    ] + command

    print(f"执行命令: {' '.join(full_command)}")
    try:
        result = subprocess.run(full_command, check=True) # subprocess.run：Python 内置的执行外部命令的函数
        return True
    except subprocess.CalledProcessError as e:
        print(f"命令执行失败: {e}")
        return False
    except Exception as e:
        print(f"系统错误: {e}")
        return False


def find_markdown_file(output_dir, pdf_name):
    """查找 MinerU 实际生成的 Markdown 文件"""
    candidate = os.path.join(output_dir, pdf_name, "auto", f"{pdf_name}.md")
    if os.path.exists(candidate):
        print(f"找到 Markdown 文件: {candidate}")
        return candidate
    else:
        print(f"未找到: {candidate}")
        return None


def process_pdf(pdf_path):
    """处理单个 PDF 文件"""
    if not os.path.exists(pdf_path):
        print(f"PDF 文件不存在: {pdf_path}")
        return False

    # 提取 PDF 文件名（不含路径和扩展名）
    base_name = os.path.splitext(os.path.basename(pdf_path))[0]
    output_dir = "./output"

    # Step 1: 查找是否已有解析好的 .md 文件
    md_path = find_markdown_file(output_dir, base_name)
    if not md_path:
        print(f"Step 1: 使用 MinerU 解析 PDF -> Markdown: {base_name}")
        if not run_in_conda_env("mineru", ["python", "demo.py", pdf_path]):
            print(f"Step 1 失败：MinerU 解析出错 ({pdf_path})")
            return False
        md_path = find_markdown_file(output_dir, base_name)
        if not md_path:
            print(f"仍然未找到 Markdown 文件，请检查 demo.py 是否正常输出")
            return False
    else:
        print(f"发现已有 Markdown 文件，跳过解析: {md_path}")

    # Step 2: OCR 替换图片（_parsed.md 与原 .md 同目录）
    parsed_md = os.path.join(os.path.dirname(md_path), f"{base_name}_parsed.md")
    print(f"Step 2: 使用 PaddleOCR 替换图片为文字: {base_name}")
    if not run_in_conda_env("ocr_table", ["python", "postprocess.py", md_path]):
        print(f"Step 2 失败：OCR 处理出错 ({md_path})")
        return False

    # Step 3: 覆盖原 .md 文件
    if os.path.exists(parsed_md):
        import shutil
        shutil.move(parsed_md, md_path)  # 覆盖原文件
        print(f"已覆盖原文件: {md_path}")
    else:
        print(f"OCR 未生成 {parsed_md}，保留原始内容") # 无图片需要替换

    print(f"完成处理: {pdf_path}\n")
    return True


def main(pdfs_directory):
    """批量处理目录下所有 PDF"""
    if not os.path.exists(pdfs_directory):
        print(f"PDF 目录不存在: {pdfs_directory}")
        sys.exit(1) # 终止程序（非 0 退出码表示异常结束）

    # 获取所有 .pdf 文件
    pdf_files = [f for f in os.listdir(pdfs_directory) if f.lower().endswith('.pdf')]
    if not pdf_files:
        print(f"在 {pdfs_directory} 中未找到任何 PDF 文件")
        sys.exit(1)

    print(f"发现 {len(pdf_files)} 个 PDF 文件，开始批量处理...\n")

    success_count = 0
    for pdf_file in pdf_files:
        pdf_path = os.path.join(pdfs_directory, pdf_file)
        if process_pdf(pdf_path):
            success_count += 1

    print(f"\n批量处理完成！成功: {success_count}/{len(pdf_files)}")


if __name__ == "__main__":
    # 可以直接运行：python controller.py pdfs/
    if len(sys.argv) != 2: # 获取命令行参数列表（sys.argv[0]是脚本名本身，sys.argv[1]是第一个参数）
        print("用法: python controller.py <PDF目录路径>")
        print("示例: python controller.py pdfs/")
        sys.exit(1)

    pdf_dir = sys.argv[1]
    main(pdf_dir)