#!/usr/bin/env python3
"""
自动化视频编辑工具主程序
输入：图片序列、音频、文本
输出：带动画和转场的视频
"""

import os
import sys
import argparse
import logging
import json
from pathlib import Path
from typing import List, Tuple

# 导入项目模块
from auto_video_editor.config import *
from auto_video_editor.subtitle_generator import SubtitleGenerator
from auto_video_editor.image_timeline import ImageTimelineAllocator
from auto_video_editor.keyframe_animator import KeyframeAnimator
from auto_video_editor.transition_manager import TransitionManager
from auto_video_editor.video_composer import VideoComposer

# 尝试导入DocumentReader（可选）
try:
    from auto_video_editor.document_reader import DocumentReader
    DOCUMENT_READER_AVAILABLE = True
except ImportError:
    DOCUMENT_READER_AVAILABLE = False
    DocumentReader = None

logging.basicConfig(
    level=logging.INFO,  # 可以改成 DEBUG/ERROR
    format="%(asctime)s [%(levelname)s] %(message)s"
)

logger = logging.getLogger(__name__)


class AutoVideoEditor:
    """自动化视频编辑器主类"""

    def __init__(self, config_path: str = None):
        """
        初始化视频编辑器
        Args:
            config_path: 配置文件路径
        """
        # 设置日志
        self._setup_logging()

        # 加载配置
        self.config = self._load_config(config_path)

        # 初始化各个模块
        self.subtitle_generator = SubtitleGenerator(SUBTITLE_CONFIG)
        self.timeline_allocator = ImageTimelineAllocator(TIME_CONFIG)
        self.animator = KeyframeAnimator(ANIMATION_CONFIG)
        self.transition_manager = TransitionManager(TIME_CONFIG)

        # 合并视频和性能配置
        combined_config = {**VIDEO_CONFIG, 'performance': PERFORMANCE_CONFIG}
        self.video_composer = VideoComposer(combined_config)
        self.document_reader = DocumentReader() if DOCUMENT_READER_AVAILABLE else None

        logger.info("自动化视频编辑器初始化完成")

    def _setup_logging(self):
        """设置日志"""
        logging.basicConfig(
            level=getattr(logging, LOG_CONFIG["level"]),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(LOG_CONFIG["file"]),
                logging.StreamHandler()
            ]
        )

    def _load_config(self, config_path: str) -> dict:
        """
        加载配置文件
        Args:
            config_path: 配置文件路径
        Returns:
            配置字典
        """
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"加载配置文件失败: {e}")

        # 返回默认配置
        return {
            "video": VIDEO_CONFIG,
            "time": TIME_CONFIG,
            "animation": ANIMATION_CONFIG,
            "subtitle": SUBTITLE_CONFIG,
            "output": OUTPUT_CONFIG
        }

    def create_video(self,
                    images_dir: str,
                    audio_path: str,
                    text: str,
                    output_path: str,
                    save_intermediate: bool = False,
                    disable_subtitles: bool = False) -> str:
        """
        创建视频
        Args:
            images_dir: 图片目录路径
            audio_path: 音频文件路径
            text: 原始文本
            output_path: 输出文件路径
            save_intermediate: 是否保存中间文件
        Returns:
            输出文件路径
        """
        logger.info("开始创建视频...")
        logger.info(f"图片目录: {images_dir}")
        logger.info(f"音频文件: {audio_path}")
        logger.info(f"输出路径: {output_path}")

        # 1. 准备输入文件
        image_paths = self._prepare_image_files(images_dir)

        if not image_paths:
            raise ValueError("没有找到有效的图片文件")

        logger.info(f"找到 {len(image_paths)} 张图片")

        # 2. 获取音频时长
        import subprocess
        try:
            result = subprocess.run([
                'ffprobe', '-v', 'quiet', '-show_entries', 'format=duration',
                '-of', 'csv=p=0', audio_path
            ], capture_output=True, text=True)
            audio_duration = float(result.stdout.strip())
        except:
            logger.warning("无法获取音频时长，使用默认值")
            audio_duration = 60.0

        logger.info(f"音频时长: {audio_duration:.2f}秒")

        # 3. 生成字幕
        logger.info("生成字幕...")
        subtitle_method = getattr(args, 'subtitle_method', 'adaptive')
        subtitles = self.subtitle_generator.generate_subtitles(
            text, audio_duration, method=subtitle_method
        )

        # 保存字幕文件（总是保存，不仅限于save_intermediate模式）
        output_base = Path(output_path).stem
        output_dir = Path(output_path).parent

        # 保存JSON格式字幕文件
        if save_intermediate:
            self.subtitle_generator.save_subtitles(subtitles, output_dir / f"{output_base}_subtitles.json")

        # 保存SRT格式字幕文件
        self.subtitle_generator.save_srt_subtitles(subtitles, output_dir / f"{output_base}.srt")

        # 保存ASS格式字幕文件
        self.subtitle_generator.save_ass_subtitles(subtitles, output_dir / f"{output_base}.ass")

        # 保存WebVTT格式字幕文件（更兼容）
        self.subtitle_generator.save_vtt_subtitles(subtitles, output_dir / f"{output_base}.vtt")

        logger.info(f"字幕文件已保存:")
        logger.info(f"  - SRT格式: {output_dir / f'{output_base}.srt'}")
        logger.info(f"  - ASS格式: {output_dir / f'{output_base}.ass'}")
        logger.info(f"  - WebVTT格式: {output_dir / f'{output_base}.vtt'}")

        # 4. 分配图片时间轴
        logger.info("分配图片时间轴...")
        image_timeline = self.timeline_allocator.allocate_timeline(
            image_paths, subtitles, audio_duration
        )

        # 验证时间轴
        if not self.timeline_allocator.validate_timeline(image_timeline, audio_duration):
            logger.warning("时间轴验证失败，但继续处理")

        if save_intermediate:
            self.timeline_allocator.save_timeline(image_timeline, "./timeline.json")

        # 5. 生成转场
        logger.info("生成转场效果...")
        transitions = self.transition_manager.generate_transition_sequence(len(image_timeline))

        # 应用转场到时间轴
        enhanced_timeline = self.transition_manager.apply_transition_to_timeline(
            image_timeline, transitions
        )

        if save_intermediate:
            self.transition_manager.save_transitions(transitions, "./transitions.json")

        # 6. 生成动画
        logger.info("生成动画...")
        animations = self.animator.generate_animations_for_timeline(enhanced_timeline)

        if save_intermediate:
            self.animator.save_animations(animations, "./animations.json")

        # 7. 合成视频
        logger.info("合成视频...")
        subtitles_to_use = [] if disable_subtitles else subtitles
        final_output = self.video_composer.compose_video(
            enhanced_timeline,
            animations,
            audio_path,
            subtitles_to_use,
            output_path
        )

        # 8. 显示结果信息
        self._show_result_info(final_output, enhanced_timeline, audio_duration)

        logger.info(f"视频创建完成: {final_output}")
        return final_output

    def _prepare_image_files(self, images_dir: str) -> List[str]:
        """
        准备图片文件列表
        Args:
            images_dir: 图片目录路径
        Returns:
            图片文件路径列表
        """
        image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp'}
        image_paths = []

        images_path = Path(images_dir)
        if not images_path.exists():
            raise FileNotFoundError(f"图片目录不存在: {images_dir}")

        # 按文件名排序
        for file_path in sorted(images_path.iterdir()):
            if file_path.suffix.lower() in image_extensions:
                image_paths.append(str(file_path))

        return image_paths

    def _show_result_info(self, output_path: str, timeline: List[Tuple], audio_duration: float):
        """
        显示结果信息
        Args:
            output_path: 输出文件路径
            timeline: 时间轴
            audio_duration: 音频时长
        """
        print("\n" + "="*60)
        print("视频创建完成!")
        print("="*60)
        print(f"输出文件: {output_path}")
        print(f"文件大小: {self._get_file_size(output_path)}")
        print(f"图片数量: {len(timeline)}")
        print(f"音频时长: {audio_duration:.2f}秒")

        # 显示时间轴统计
        stats = self.timeline_allocator.get_timeline_stats(timeline)
        print(f"视频时长: {stats['total_duration']:.2f}秒")
        print(f"平均每图时长: {stats['average_duration']:.2f}秒")

        print("\n前5张图片:")
        for i, (path, start, end, _) in enumerate(timeline[:5]):
            print(f"  {i+1}. {Path(path).name}: {start:.1f}s - {end:.1f}s")

        print("="*60)

    def _get_file_size(self, file_path: str) -> str:
        """
        获取文件大小
        Args:
            file_path: 文件路径
        Returns:
            文件大小字符串
        """
        if not os.path.exists(file_path):
            return "文件不存在"

        size_bytes = os.path.getsize(file_path)

        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        else:
            return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"

    def preview_settings(self):
        """预览当前设置"""
        print("\n当前设置:")
        print(f"视频分辨率: {VIDEO_CONFIG['resolution']}")
        print(f"帧率: {VIDEO_CONFIG['fps']} fps")
        print(f"最小时长: {TIME_CONFIG['min_image_duration']}秒")
        print(f"转场时长: {TIME_CONFIG['transition_duration']}秒")
        print(f"动画范围: 位置±{ANIMATION_CONFIG['position_range']*100}%, 缩放±{ANIMATION_CONFIG['scale_range']*100}%")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="自动化视频编辑工具")
    parser.add_argument("images_dir", help="图片目录路径")
    parser.add_argument("audio_path", help="音频文件路径")
    parser.add_argument("text", help="原始文本（或包含文本的文件路径）")
    parser.add_argument("-o", "--output", help="输出文件路径", default="output.mp4")
    parser.add_argument("-c", "--config", help="配置文件路径")
    parser.add_argument("-s", "--save-intermediate", action="store_true",
                       help="保存中间文件（字幕、时间轴等）")
    parser.add_argument("--preview", action="store_true", help="预览设置")
    parser.add_argument("--no-embedded-subtitles", action="store_true",
                       help="不在视频中嵌入字幕，只生成独立的字幕文件")
    parser.add_argument("--log-level", choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       default='INFO', help="日志级别")
    parser.add_argument("--fast-export", action="store_true",
                       help="启用快速导出模式（牺牲质量换取速度）")
    parser.add_argument("--quality", choices=['fast', 'balanced', 'quality'],
                       default='balanced', help="导出质量预设")
    parser.add_argument("--subtitle-method", choices=['proportional', 'equal', 'adaptive'],
                       default='adaptive', help="字幕生成方法")

    args = parser.parse_args()

    # 如果只是预览设置
    if args.preview:
        editor = AutoVideoEditor(args.config)
        editor.preview_settings()
        return

    # 检查必需参数
    if not os.path.exists(args.images_dir):
        print(f"错误: 图片目录不存在: {args.images_dir}")
        sys.exit(1)

    if not os.path.exists(args.audio_path):
        print(f"错误: 音频文件不存在: {args.audio_path}")
        sys.exit(1)

    # 创建输出目录
    output_dir = Path(args.output).parent
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        # 创建视频编辑器实例
        editor = AutoVideoEditor(args.config)

        # 应用性能设置
        if args.fast_export:
            editor.video_composer.quality_preset = 'fast'
            editor.video_composer.enable_hw_accel = True
            logger.info("启用快速导出模式")

        if args.quality != 'balanced':
            editor.video_composer.quality_preset = args.quality
            logger.info(f"设置质量预设为: {args.quality}")

        # 读取文本（可能是文件路径或直接文本）
        if os.path.exists(args.text):
            if editor.document_reader:
                try:
                    # 使用文档读取器读取文件（支持txt和docx）
                    text_content = editor.document_reader.read_document(args.text)
                    logger.info(f"从文档文件读取文本: {args.text}")
                except Exception as e:
                    logger.error(f"读取文档文件失败: {e}")
                    print(f"错误: 无法读取文档文件: {e}")
                    sys.exit(1)
            else:
                print(f"警告: DocumentReader不可用，尝试直接读取文本文件")
                try:
                    with open(args.text, 'r', encoding='utf-8') as f:
                        text_content = f.read()
                    logger.info(f"直接读取文本文件: {args.text}")
                except Exception as e:
                    logger.error(f"读取文本文件失败: {e}")
                    print(f"错误: 无法读取文本文件: {e}")
                    sys.exit(1)
        else:
            text_content = args.text

        if not text_content.strip():
            print("错误: 文本内容为空")
            sys.exit(1)

        # 显示文档信息（如果是文档文件）
        if os.path.exists(args.text) and editor.document_reader:
            doc_info = editor.document_reader.get_document_info(args.text)
            print("\n📄 文档信息:")
            for key, value in doc_info.items():
                if key != "error":
                    print(f"  {key}: {value}")

        # 清理和提取关键内容
        if os.path.exists(args.text) and editor.document_reader:
            original_length = len(text_content)
            text_content = editor.document_reader.clean_text(text_content)
            text_content = editor.document_reader.extract_key_content(text_content)
            print(f"\n📝 文本处理:")
            print(f"  原始长度: {original_length} 字符")
            print(f"  处理后长度: {len(text_content)} 字符")

        # 创建视频
        output_path = editor.create_video(
            args.images_dir,
            args.audio_path,
            text_content,
            args.output,
            args.save_intermediate,
            disable_subtitles=args.no_embedded_subtitles
        )

        print(f"\n✅ 视频创建成功: {output_path}")

        # 显示字幕文件信息
        output_base = Path(output_path).stem
        output_dir = Path(output_path).parent

        print(f"\n📄 字幕文件已生成:")
        print(f"  - SRT格式: {output_dir / f'{output_base}.srt'} (兼容大多数播放器)")
        print(f"  - ASS格式: {output_dir / f'{output_base}.ass'} (支持高级样式)")
        print(f"  - WebVTT格式: {output_dir / f'{output_base}.vtt'} (Web标准格式，最兼容)")

        if args.no_embedded_subtitles:
            print(f"\n💡 提示: 视频中未嵌入字幕，请在播放器中加载字幕文件")
            print(f"   VLC播放器: 视频菜单 -> 字幕 -> 添加字幕文件")
            print(f"   PotPlayer: 右键 -> 字幕 -> 字幕选择 -> 加载字幕")
        else:
            print(f"\n💡 提示: 视频已嵌入字幕，同时提供独立字幕文件")

    except Exception as e:
        print(f"❌ 创建视频时出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

    # 执行命令
    # python3 auto_edit.py /mnt/c/Users/Administrator/Desktop/剪辑/图片/考城皇 /mnt/c/Users/Administrator/Desktop/剪辑/音频/考城皇.mp3 /mnt/c/Users/Administrator/Desktop/剪辑/改写/考城皇.docx -o output.mp4