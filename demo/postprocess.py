# postprocess.py
# 功能：将 Markdown 图片替换为 OCR 识别文字（成功则替换为纯文本，失败则保留原图）

import sys
import os
import re
from paddleocr import PaddleOCR
import cv2
import numpy as np

# 初始化 OCR 模型（增强小字识别能力）
ocr = PaddleOCR(
    use_angle_cls=True, # 启用角度检测（解决文字旋转问题）
    lang='ch',  # 支持中英文
    use_gpu=False,  # 不使用GPU（降低环境依赖）
    # 提高小文字识别能力
    det_limit_side_len=960, # 更高分辨率检测
    det_db_thresh=0.3,  # 检测阈值（降低漏检率）
    det_db_box_thresh=0.5,  # 文本框阈值（过滤低置信度框）
    rec_batch_num=6,  # 识别批次大小（平衡速度与内存）
)

# 正确匹配 Markdown 图片语法：![...](images/xxx.jpg)
IMAGE_PATTERN = re.compile(r'!\[.*?\]\((images/[^)]+)\)')

def preprocess_image(image_path):
    """
    对图像进行预处理，增强 OCR 效果
    """
    try:
        # 使用 OpenCV 读取图像文件，返回一个 NumPy 数组（BGR 格式，OpenCV 默认格式）
        img = cv2.imread(image_path)
        if img is None:
            print(f"无法读取图像: {image_path}")
            return None

        # 将彩色图像（BGR 格式）转换为灰度图（单通道）
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 对比度增强（CLAHE）  提升图像中暗部文字的清晰度，同时避免亮部过曝，使文字与背景的区分更明显
        #clipLimit=2.0：限制对比度的阈值（值越大，对比度增强越强，可能引入噪声；值越小，增强越温和）
        #tileGridSize=(8, 8)：将图像分成 8×8 的小块，对每块单独进行直方图均衡化，适应局部亮度差异（如阴影区域的文字）
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)

        # 锐化
        #强化文字的边缘轮廓，使模糊的小字或笔画更清晰，便于 OCR 检测文字边界
        kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
        sharpened = cv2.filter2D(enhanced, -1, kernel) # 对增强对比度后的图像应用卷积操作，实现锐化

        return sharpened
    except Exception as e:
        print(f"图像预处理失败 {image_path}: {str(e)}")
        return None

def recognize_image(image_path):
    """
    对图片进行 OCR 识别，返回纯文本
    失败或无文字 → 返回 None（保留原图）
    """
    try:
        if not os.path.exists(image_path):
            print(f"图片不存在: {image_path}")
            return None

        # 预处理图像
        processed_img = preprocess_image(image_path)
        if processed_img is None:
            return None

        # 执行 OCR
        result = ocr.ocr(processed_img, cls=True) # cls=True：启用文字方向分类（与模型初始化时的use_angle_cls=True配合），进一步校正旋转文字的方向，提升识别准确率

        if result is None or len(result) == 0 or result[0] is None:
            print(f"OCR 未检测到文字: {image_path}")
            return None

        text_lines = []
        for line in result[0]:
            if line and len(line) > 1 and len(line[1]) > 0:
                text = line[1][0].strip() # 从line[1]中提取文字内容
                conf = line[1][1] # 置信度（line[1][1]）
                if conf > 0.1 and text: # 通过阈值conf > 0.1过滤可信度极低的结果，同时排除空文本，减少噪声
                    text_lines.append(text)

        recognized_text = "\n".join(text_lines).strip() # 将过滤后的文字列表用换行符拼接为完整文本，并去除首尾空白

        if not recognized_text:
            print(f"OCR 识别为空: {image_path}")
            return None

        print(f"识别成功: {image_path} -> {len(text_lines)} 行文本")
        return recognized_text

    except Exception as e:
        print(f"OCR 识别异常 {image_path}: {str(e)}")
        return None

def postprocess_md(md_file_path):
    """
    处理 Markdown 文件：
    - 成功识别：替换为纯文本（不加任何提示）
    - 失败/无文字：保留原始图片语法（可预览）
    """
    if not os.path.exists(md_file_path):
        print(f"Markdown 文件不存在: {md_file_path}")
        return

    with open(md_file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 找出所有图片路径
    image_matches = IMAGE_PATTERN.findall(content)
    print(f"共找到 {len(image_matches)} 张图片需要处理...")

    total = len(image_matches)
    for idx, img_path in enumerate(image_matches, 1):
        full_img_path = os.path.join(os.path.dirname(md_file_path), img_path)
        print(f"[{idx}/{total}] 正在解析: {img_path}")

        # OCR 识别
        ocr_text = recognize_image(full_img_path)

        if ocr_text is not None:
            # 成功：替换为纯文本，前后加空行
            replacement = f"\n\n{ocr_text}\n\n"
            # 安全替换：只替换当前匹配项
            content = re.sub(
                r'!\[.*?\]\(' + re.escape(img_path) + r'\)',
                replacement,
                content,
                count=1 # 保证每次只替换当前遍历的图片（避免重复替换同名图片）
            )
        else:
            # 失败：保留原图（不做任何替换）
            print(f"保留原图: {img_path}")

    # 生成输出文件
    dir_name = os.path.dirname(md_file_path) #获取原Markdown文件所在的目录路径
    base_name = os.path.basename(md_file_path) #获取原Markdown文件的文件名（带后缀）
    name, ext = os.path.splitext(base_name) #分离文件名和后缀
    output_path = os.path.join(dir_name, f"{name}_parsed{ext}") #拼接生成新的输出文件路径

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f"\n处理完成！输出文件: {output_path}")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("用法: python postprocess.py <markdown文件路径>")
        sys.exit(1)

    md_file = sys.argv[1]
    postprocess_md(md_file)