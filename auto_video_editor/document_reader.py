"""
文档读取模块
支持从docx文件中提取文本内容
"""

import os
import logging
from typing import Optional
from pathlib import Path

# 尝试导入python-docx
try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    print("警告: python-docx未安装，请运行: pip install python-docx")

logger = logging.getLogger(__name__)


class DocumentReader:
    """文档读取器"""

    def __init__(self):
        """初始化文档读取器"""
        self.docx_available = DOCX_AVAILABLE

    def read_document(self, file_path: str) -> str:
        """
        读取文档内容
        Args:
            file_path: 文档文件路径
        Returns:
            文档内容字符串
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文档文件不存在: {file_path}")

        file_extension = Path(file_path).suffix.lower()

        if file_extension == '.docx':
            return self._read_docx(file_path)
        elif file_extension == '.txt':
            return self._read_txt(file_path)
        else:
            raise ValueError(f"不支持的文档格式: {file_extension}")

    def _read_docx(self, file_path: str) -> str:
        """
        读取docx文件
        Args:
            file_path: docx文件路径
        Returns:
            文档内容字符串
        """
        try:
            doc = Document(file_path)
            paragraphs = []

            # 提取所有段落
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    paragraphs.append(paragraph.text)

            # 提取表格中的文本
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            paragraphs.append(cell.text)

            # 合并所有文本
            full_text = '\n'.join(paragraphs)

            logger.info(f"成功读取docx文件: {file_path}")
            logger.info(f"文档长度: {len(full_text)} 字符")

            return full_text

        except Exception as e:
            logger.error(f"读取docx文件时出错: {e}")
            raise

    def _read_txt(self, file_path: str) -> str:
        """
        读取txt文件
        Args:
            file_path: txt文件路径
        Returns:
            文档内容字符串
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            logger.info(f"成功读取txt文件: {file_path}")
            logger.info(f"文档长度: {len(content)} 字符")

            return content

        except UnicodeDecodeError:
            # 尝试其他编码
            try:
                with open(file_path, 'r', encoding='gbk') as f:
                    content = f.read()

                logger.info(f"成功读取txt文件(GBK编码): {file_path}")
                logger.info(f"文档长度: {len(content)} 字符")

                return content
            except Exception as e:
                logger.error(f"读取txt文件时出错: {e}")
                raise

    def clean_text(self, text: str) -> str:
        """
        清理文本内容
        Args:
            text: 原始文本
        Returns:
            清理后的文本
        """
        # 移除多余的空白字符
        text = ' '.join(text.split())

        # 移除特殊字符（保留基本标点）
        import re
        text = re.sub(r'[^\w\s\u4e00-\u9fff，。！？；：""''（）【】]', '', text)

        return text.strip()

    def extract_key_content(self, text: str, max_length: int = 5000) -> str:
        """
        提取关键内容
        Args:
            text: 原始文本
            max_length: 最大长度
        Returns:
            提取的关键内容
        """
        # 如果文本长度在限制内，直接返回
        if len(text) <= max_length:
            return text

        # 按句子分割
        import re
        sentences = re.split(r'[。！？.!?]', text)

        # 过滤空句子并计算总长度
        valid_sentences = [s.strip() for s in sentences if s.strip()]

        if not valid_sentences:
            return text[:max_length]

        # 计算平均句子长度
        avg_length = len(text) / len(valid_sentences)

        # 估算需要多少句子
        target_sentences = int(max_length / avg_length)

        # 取前面的句子
        selected_sentences = valid_sentences[:target_sentences]

        # 重新组合
        result = '。'.join(selected_sentences)

        # 确保不超过最大长度
        if len(result) > max_length:
            result = result[:max_length-3] + '...'

        return result

    def get_document_info(self, file_path: str) -> dict:
        """
        获取文档信息
        Args:
            file_path: 文档文件路径
        Returns:
            文档信息字典
        """
        if not os.path.exists(file_path):
            return {"error": "文件不存在"}

        try:
            content = self.read_document(file_path)
            file_size = os.path.getsize(file_path)

            # 计算字符数、单词数、段落数
            char_count = len(content)
            word_count = len(content.split())
            paragraph_count = len([p for p in content.split('\n') if p.strip()])

            return {
                "file_path": file_path,
                "file_size": file_size,
                "char_count": char_count,
                "word_count": word_count,
                "paragraph_count": paragraph_count,
                "file_type": Path(file_path).suffix.lower(),
                "estimated_video_duration": self._estimate_video_duration(char_count)
            }

        except Exception as e:
            return {"error": str(e)}

    def _estimate_video_duration(self, char_count: int) -> float:
        """
        估算视频时长
        Args:
            char_count: 字符数
        Returns:
            估算的视频时长（秒）
        """
        # 基于经验值：每分钟120-150个汉字
        avg_chars_per_minute = 135
        estimated_minutes = char_count / avg_chars_per_minute

        return estimated_minutes * 60


def read_text_from_file(file_path: str, clean: bool = True,
                       extract_key: bool = True, max_length: int = 5000) -> str:
    """
    从文件读取文本的便捷函数
    Args:
        file_path: 文件路径
        clean: 是否清理文本
        extract_key: 是否提取关键内容
        max_length: 最大长度
    Returns:
        文本内容
    """
    reader = DocumentReader()

    try:
        content = reader.read_document(file_path)

        if clean:
            content = reader.clean_text(content)

        if extract_key:
            content = reader.extract_key_content(content, max_length)

        return content

    except Exception as e:
        logger.error(f"读取文件失败: {e}")
        raise


if __name__ == "__main__":
    # 测试代码
    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) > 1:
        file_path = sys.argv[1]

        try:
            reader = DocumentReader()

            # 显示文档信息
            info = reader.get_document_info(file_path)
            print("\n文档信息:")
            for key, value in info.items():
                print(f"  {key}: {value}")

            # 读取文档内容
            content = reader.read_document(file_path)
            print(f"\n文档内容预览(前200字符):")
            print(content[:200] + "..." if len(content) > 200 else content)

        except Exception as e:
            print(f"错误: {e}")
    else:
        print("使用方法: python document_reader.py <文档文件路径>")