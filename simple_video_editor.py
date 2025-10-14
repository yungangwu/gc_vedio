#!/usr/bin/env python3
"""
简化视频编辑器
专门为用户的文件路径优化
"""

import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import List, Dict, Optional
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SimpleVideoEditor:
    """简化视频编辑器"""

    def __init__(self, gpu_type: str = 'auto'):
        """
        初始化编辑器

        Args:
            gpu_type: GPU类型 ('auto', 'nvidia', 'intel', 'amd', 'none')
        """
        self.gpu_type = self._detect_best_gpu() if gpu_type == 'auto' else gpu_type
        self.video_width = 1920
        self.video_height = 1080
        self.fps = 30
        self.transition_duration = 0.7

    def _sort_files_naturally(self, file_list: List[str]) -> List[str]:
        """
        自然排序文件列表，确保数字按数值排序而不是字符串排序

        Args:
            file_list: 文件路径列表

        Returns:
            排序后的文件路径列表
        """
        import re

        def natural_key(text):
            """
            生成自然排序的键值
            将字符串中的数字提取出来作为数值，其他部分保持字符串
            """
            # 分割路径，只对文件名进行自然排序
            file_path = Path(text)
            filename = file_path.stem  # 不包含扩展名的文件名
            extension = file_path.suffix  # 扩展名

            # 使用正则表达式找到所有数字
            parts = re.split(r'(\d+)', filename)

            # 将数字部分转换为整数，非数字部分保持小写
            key = []
            for part in parts:
                if part.isdigit():
                    key.append(int(part))
                else:
                    key.append(part.lower())

            return key

        # 按自然排序键值进行排序
        return sorted(file_list, key=natural_key)

    def _detect_best_gpu(self) -> str:
        """检测最佳GPU"""
        try:
            result = subprocess.run(['ffmpeg', '-encoders'], capture_output=True, text=True, timeout=5)
            if 'h264_nvenc' in result.stdout:
                return 'nvidia'
            elif 'h264_qsv' in result.stdout:
                return 'intel'
            elif 'h264_amf' in result.stdout:
                return 'amd'
        except:
            pass
        return 'none'

    def create_video(self,
                    image_files: List[str],
                    subtitle_file: str,
                    audio_file: str,
                    output_file: str) -> bool:
        """
        创建视频的主流程

        Args:
            image_files: 图片文件路径列表
            subtitle_file: 字幕文件路径
            audio_file: 音频文件路径
            output_file: 输出文件路径

        Returns:
            是否成功创建视频
        """
        try:
            logger.info("开始创建简化视频...")
            logger.info(f"使用GPU: {self.gpu_type}")

            # 1. 转换DOCX字幕（如果需要）
            srt_file = self._convert_subtitle_if_needed(subtitle_file)

            # 2. 处理通配符路径
            resolved_image_files = []
            for img_pattern in image_files:
                if '*' in img_pattern:
                    # 处理通配符
                    from glob import glob
                    matched_files = glob(img_pattern)
                    if matched_files:
                        # 按数字顺序排序文件名
                        matched_files = self._sort_files_naturally(matched_files)
                        resolved_image_files.extend(matched_files)
                    else:
                        logger.error(f"通配符未匹配到任何文件: {img_pattern}")
                        return False
                else:
                    # 直接文件路径
                    if os.path.exists(img_pattern):
                        resolved_image_files.append(img_pattern)
                    else:
                        logger.error(f"图片文件不存在: {img_pattern}")
                        return False

            # 验证所有文件存在
            for img_file in resolved_image_files:
                if not os.path.exists(img_file):
                    logger.error(f"图片文件不存在: {img_file}")
                    return False

            if not os.path.exists(srt_file):
                logger.error(f"字幕文件不存在: {srt_file}")
                return False

            if not os.path.exists(audio_file):
                logger.error(f"音频文件不存在: {audio_file}")
                return False

            # 3. 创建临时工作目录
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)

                # 4. 计算时长和创建带转场的视频
                # 总时长基于音频长度，如果音频不可用则给一个默认值
                try:
                    import subprocess
                    result = subprocess.run([
                        'ffprobe', '-v', 'quiet', '-show_format',
                        audio_file
                    ], capture_output=True, text=True, timeout=10)

                    duration = 300  # 默认5分钟
                    if result.returncode == 0:
                        for line in result.stdout.split('\n'):
                            if line.startswith('duration='):
                                duration = float(line.split('=')[1])
                                break
                except:
                    duration = 300  # 默认5分钟

                # 计算每张图片的显示时间（包括转场时间）
                image_count = len(resolved_image_files)
                if image_count > 1:
                    # 限制每张图片的最小显示时间，避免显示时间过长
                    min_display_time = 3.0  # 最小3秒
                    max_display_time = 8.0  # 最大8秒

                    # 计算理想的显示时间
                    total_transition_time = self.transition_duration * (image_count - 1)
                    ideal_display_time = (duration - total_transition_time) / image_count

                    # 限制显示时间在合理范围内
                    display_time_per_image = max(min_display_time, min(max_display_time, ideal_display_time))

                    # 如果限制后的总时间与音频时长差距太大，调整视频总时长
                    actual_total_time = display_time_per_image * image_count + total_transition_time
                    if abs(actual_total_time - duration) > 60:  # 如果差距超过1分钟
                        logger.info(f"调整视频总时长: {duration:.1f}秒 -> {actual_total_time:.1f}秒")
                else:
                    display_time_per_image = duration

                logger.info(f"图片数量: {image_count}")
                logger.info(f"总时长: {duration:.1f}秒")
                logger.info(f"每张图片显示: {display_time_per_image:.1f}秒")
                logger.info(f"转场时长: {self.transition_duration}秒")

                # 5. 创建带转场和字幕的视频
                success = self._create_enhanced_video(
                    resolved_image_files,
                    srt_file,
                    audio_file,
                    output_file,
                    temp_path,
                    display_time_per_image,
                    duration
                )

                return success

        except Exception as e:
            logger.error(f"创建视频失败: {e}")
            return False

    def _convert_subtitle_if_needed(self, subtitle_file: str) -> str:
        """
        如果需要，转换DOCX字幕为SRT

        Args:
            subtitle_file: 字幕文件路径

        Returns:
            SRT文件路径
        """
        # 如果是音频文件，使用Whisper生成字幕
        if Path(subtitle_file).suffix.lower() in ['.mp3', '.wav', '.aac', '.flac', '.m4a', '.ogg']:
            try:
                from generate_subtitles import generate_subtitles_from_audio
                # 生成与音频同名的SRT文件
                srt_file = str(Path(subtitle_file).with_suffix('.srt'))
                print(f"检测到音频文件，正在生成字幕: {srt_file}")
                return generate_subtitles_from_audio(subtitle_file, srt_file)
            except ImportError:
                logger.warning("未找到generate_subtitles模块，无法从音频生成字幕")
            except Exception as e:
                logger.error(f"从音频生成字幕失败: {e}")

        if Path(subtitle_file).suffix.lower() == '.docx':
            try:
                from docx_converter import DocxToSrtConverter
                converter = DocxToSrtConverter()
                return converter.convert_docx_to_srt(subtitle_file)
            except ImportError:
                logger.error("需要安装python-docx: pip install python-docx")
                raise
        return subtitle_file

    def _create_enhanced_video(self,
                             image_files: List[str],
                             subtitle_file: str,
                             audio_file: str,
                             output_file: str,
                             temp_dir: Path,
                             display_time_per_image: float,
                             total_duration: float) -> bool:
        """
        创建带转场和字幕的增强视频

        Args:
            image_files: 图片文件列表
            subtitle_file: 字幕文件路径
            audio_file: 音频文件路径
            output_file: 输出文件路径
            temp_dir: 临时目录
            display_time_per_image: 每张图片显示时间
            total_duration: 总时长

        Returns:
            是否成功创建
        """
        try:
            if len(image_files) == 1:
                # 只有一张图片，直接创建视频
                return self._create_single_image_video(
                    image_files[0], subtitle_file, audio_file, output_file, temp_dir, total_duration
                )

            # 方法1: 尝试使用concat方法一次性创建视频
            if self._try_concat_method_with_external_subtitle(
                image_files, subtitle_file, audio_file, output_file, temp_dir, display_time_per_image
            ):
                return True

            # 方法2: 如果concat失败，尝试手动转场方法
            logger.info("concat方法失败，尝试手动转场...")
            return self._try_manual_transitions_with_external_subtitle(
                image_files, subtitle_file, audio_file, output_file, temp_dir, display_time_per_image
            )

        except Exception as e:
            logger.error(f"创建增强视频失败: {e}")
            return False

    def _try_concat_method_with_external_subtitle(self, image_files: List[str], subtitle_file: str,
                                                 audio_file: str, output_file: str, temp_dir: Path,
                                                 display_time_per_image: float) -> bool:
        """使用concat方法创建外挂字幕视频"""
        try:
            # 创建图片列表文件
            list_file = temp_dir / "images.txt"
            with open(list_file, 'w') as f:
                for i, img in enumerate(image_files):
                    f.write(f"file '{img}'\n")
                    if i < len(image_files) - 1:  # 不为最后一张图片添加duration
                        f.write(f"duration {display_time_per_image}\n")

            # 计算总时长
            total_duration = display_time_per_image * len(image_files) + self.transition_duration * (len(image_files) - 1)

            # 创建视频（先创建无字幕视频，再添加外挂字幕）
            temp_video = temp_dir / "temp_video.mp4"

            # 第一步：创建纯视频
            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(list_file),
                '-t', str(total_duration),
                '-filter_complex', f'[0:v]scale={self.video_width}:{self.video_height},setsar=1,format=yuv420p[v]',
                '-map', '[v]',
                '-c:v', self._get_video_codec(),
                '-preset', self._get_preset_param(),
                '-profile:v', 'high',
                '-level:v', '4.1',
                '-pix_fmt', 'yuv420p',
                '-r', str(self.fps),
            ]

            cmd.extend(self._get_additional_encoding_params())
            cmd.append(str(temp_video))

            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)

            # 第二步：添加音频和外挂字幕
            success = self._add_subtitle_and_audio(str(temp_video), subtitle_file, audio_file, output_file, total_duration)

            if success:
                logger.info("✅ concat方法成功!")
                return True
            else:
                return False

        except Exception as e:
            logger.warning(f"concat方法失败: {e}")
            return False

    def _try_manual_transitions_with_external_subtitle(self, image_files: List[str], subtitle_file: str,
                                                       audio_file: str, output_file: str, temp_dir: Path,
                                                       display_time_per_image: float) -> bool:
        """尝试手动添加转场效果（外挂字幕版本）"""
        try:
            # 构建输入参数
            input_args = []
            for img in image_files:
                input_args.extend(['-i', img])

            # 构建滤镜链 - 为每张图片创建指定时长的视频片段
            filter_parts = []

            # 为每个图片添加时长控制
            for i in range(len(image_files)):
                filter_parts.append(f'[{i}:v]scale={self.video_width}:{self.video_height},format=yuv420p[v{i}]')

            # 合并所有片段
            concat_inputs = ''.join([f'[v{i}]' for i in range(len(image_files))])
            durations = [str(display_time_per_image)] * (len(image_files) - 1)
            concat_filter = f"{concat_inputs}concat=n={len(image_files)}:v=1:a=0[outv]"
            filter_parts.append(concat_filter)

            # 计算总时长
            total_duration = display_time_per_image * len(image_files)

            # 构建完整命令
            cmd = ['ffmpeg', '-y'] + input_args + [
                '-t', str(total_duration),  # 设置总时长
                '-filter_complex', ';'.join(filter_parts),
                '-map', '[outv]',
                '-c:v', self._get_video_codec(),
                '-preset', self._get_preset_param(),
                '-profile:v', 'high',
                '-level:v', '4.1',
                '-pix_fmt', 'yuv420p',
                '-r', str(self.fps),
            ]

            cmd.extend(self._get_additional_encoding_params())

            # 创建临时视频文件
            temp_video = temp_dir / "temp_manual_video.mp4"
            cmd.append(str(temp_video))

            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)

            # 添加音频和外挂字幕
            success = self._add_subtitle_and_audio(str(temp_video), subtitle_file, audio_file, output_file, total_duration)

            if success:
                logger.info("✅ 手动转场方法成功!")
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"手动转场方法失败: {e}")
            return False

    def _add_subtitle_and_audio(self,
                               video_file: str,
                               subtitle_file: str,
                               audio_file: str,
                               output_file: str,
                               total_duration: float) -> bool:
        """为视频添加外挂字幕和音频"""
        try:
            # 创建包含外挂字幕的MP4文件
            cmd = [
                'ffmpeg', '-y',
                '-i', video_file,
                '-i', audio_file,
                '-i', subtitle_file,  # 字幕作为单独的输入流
                '-t', str(total_duration),
                '-map', '0:v',        # 映射第一个输入的视频流
                '-map', '1:a',        # 映射第二个输入的音频流
                '-map', '2:s',        # 映射第三个输入的字幕流
                '-c:v', 'copy',       # 视频流直接复制
                '-c:a', 'aac',        # 音频使用AAC编码
                '-b:a', '192k',       # 音频比特率
                '-ar', '44100',       # 音频采样率
                '-ac', '2',           # 立体声
                '-c:s', 'mov_text',   # 使用mov_text编码器
                '-movflags', '+faststart',
                output_file
            ]

            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)
            logger.info("外挂字幕和音频添加完成")
            return True

        except Exception as e:
            logger.error(f"添加外挂字幕和音频失败: {e}")
            return False

    def _get_random_transition(self) -> str:
        """获取随机转场效果"""
        import random
        transitions = [
            'fade',      # 渐显
            'zoom',      # 缩放
            'slideleft', # 左滑
            'slideright', # 右滑
            'slideup',   # 上滑
            'slidedown', # 下滑
            'smoothleft', # 平滑左移
            'smoothright', # 平滑右移
            'smoothup',   # 平滑上移
            'smoothdown', # 平滑下移
        ]

        # 由于旧版FFmpeg可能不支持某些转场，我们主要使用兼容性好的
        simple_transitions = [
            'fade',       # 渐显渐隐
            'slideleft',  # 左滑动
            'slideright', # 右滑动
            'wipeup',     # 上擦拭
            'wipedown',   # 下擦拭
            'wipeleft',   # 左擦拭
            'wiperight',  # 右擦拭
        ]

        return random.choice(simple_transitions)

    def _create_video_with_transitions(self,
                                     image_files: List[str],
                                     subtitle_file: str,
                                     audio_file: str,
                                     output_file: str,
                                     temp_dir: Path,
                                     display_time_per_image: float,
                                     total_duration: float) -> bool:
        """
        创建带转场效果的视频

        Args:
            image_files: 图片文件列表
            subtitle_file: 字幕文件路径
            audio_file: 音频文件路径
            output_file: 输出文件路径
            temp_dir: 临时目录
            display_time_per_image: 每张图片显示时间
            total_duration: 总时长

        Returns:
            是否成功创建
        """
        try:
            import random

            if len(image_files) == 1:
                # 只有一张图片，直接创建视频
                return self._create_single_image_video(
                    image_files[0], subtitle_file, audio_file, output_file, temp_dir, total_duration
                )

            # 为每张图片创建视频片段
            segment_files = []
            for i, img_file in enumerate(image_files):
                segment_file = temp_dir / f"segment_{i:04d}.mp4"

                # 添加字幕滤镜 (不在此处应用字幕，而是在最终视频中统一应用)
                subtitle_filter = ""

                # 构建单个图片视频命令 (不在此处应用字幕)
                cmd = [
                    'ffmpeg', '-y',
                    '-loop', '1',
                    '-i', img_file,
                    '-t', str(display_time_per_image + self.transition_duration),  # 包含转场时间
                    '-filter_complex', f'[0:v]scale={self.video_width}:{self.video_height},setsar=1,format=yuv420p[v]',
                    '-map', '[v]',
                    '-c:v', self._get_video_codec(),
                    '-preset', self._get_preset_param(),
                    '-profile:v', 'high',
                    '-level:v', '4.1',
                    '-pix_fmt', 'yuv420p',
                    '-r', str(self.fps),
                ]

                # 添加编码参数
                cmd.extend(self._get_additional_encoding_params())
                cmd.append(str(segment_file))

                # 执行命令
                subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60)
                segment_files.append(str(segment_file))
                logger.info(f"创建视频片段 {i+1}/{len(image_files)}: {segment_file.name}")

            # 合并视频片段并添加转场
            merged_video = self._merge_segments_with_transitions(segment_files, temp_dir, display_time_per_image)
            if not merged_video:
                return False

            # 添加音频
            final_video = temp_dir / "video_with_audio.mp4"
            success = self._add_audio_to_video(merged_video, audio_file, str(final_video), total_duration)

            if success:
                # 移动到最终位置
                output_path = Path(output_file)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                os.rename(final_video, output_path)
                logger.info(f"视频创建完成: {output_file}")
                return True

            return False

        except Exception as e:
            logger.error(f"创建带转场视频失败: {e}")
            return False

    def _create_single_image_video(self,
                                  image_file: str,
                                  subtitle_file: str,
                                  audio_file: str,
                                  output_file: str,
                                  temp_dir: Path,
                                  total_duration: float) -> bool:
        """创建单张图片的视频（外挂字幕版本）"""
        try:
            # 第一步：创建纯视频
            temp_video = temp_dir / "temp_single_video.mp4"

            cmd = [
                'ffmpeg', '-y',
                '-loop', '1',
                '-i', image_file,
                '-t', str(total_duration),
                '-filter_complex', f'[0:v]scale={self.video_width}:{self.video_height},setsar=1,format=yuv420p[v]',
                '-map', '[v]',
                '-c:v', self._get_video_codec(),
                '-preset', self._get_preset_param(),
                '-profile:v', 'high',
                '-level:v', '4.1',
                '-pix_fmt', 'yuv420p',
                '-r', str(self.fps),
            ]

            cmd.extend(self._get_additional_encoding_params())
            cmd.append(str(temp_video))

            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)

            # 第二步：添加音频和外挂字幕
            success = self._add_subtitle_and_audio(str(temp_video), subtitle_file, audio_file, output_file, total_duration)

            if success:
                logger.info("单图片视频创建完成")
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"创建单图片视频失败: {e}")
            return False

    def _merge_segments_with_transitions(self, segment_files: List[str], temp_dir: Path, display_time_per_image: float) -> str:
        """合并视频片段并添加转场效果"""
        try:
            if len(segment_files) <= 1:
                return segment_files[0] if segment_files else ""

            output_file = temp_dir / "merged_video.mp4"

            # 尝试使用xfade转场
            if self._try_xfade_merge(segment_files, output_file, display_time_per_image):
                return str(output_file)
            else:
                # 如果xfade失败，使用简单合并
                return self._simple_merge_without_transitions(segment_files, temp_dir)

        except Exception as e:
            logger.error(f"合并视频片段失败: {e}")
            return ""

    def _try_xfade_merge(self, segment_files: List[str], output_file: Path, display_time_per_image: float) -> bool:
        """尝试使用xfade转场合并"""
        try:
            import random

            # 构建输入参数
            input_args = []
            for segment in segment_files:
                input_args.extend(['-i', segment])

            # 构建转场滤镜链
            filter_parts = []

            for i in range(len(segment_files) - 1):
                transition = self._get_random_transition()
                # 计算转场开始时间
                start_time = (i + 1) * display_time_per_image - self.transition_duration

                if i == 0:
                    filter_parts.append(
                        f"[0:v][1:v]xfade=transition={transition}:duration={self.transition_duration}:offset={start_time}[v1]"
                    )
                else:
                    filter_parts.append(
                        f"[v{i}][{i+1}:v]xfade=transition={transition}:duration={self.transition_duration}:offset={start_time}[v{i+1}]"
                    )

            filter_complex = ';'.join(filter_parts)

            cmd = ['ffmpeg', '-y'] + input_args + [
                '-filter_complex', filter_complex,
                '-map', f'[v{len(segment_files)-1}]',
                '-c:v', self._get_video_codec(),
                '-preset', self._get_preset_param(),
                '-profile:v', 'high',
                '-level:v', '4.1',
                '-pix_fmt', 'yuv420p',
                '-r', str(self.fps),
            ]

            cmd.extend(self._get_additional_encoding_params())
            cmd.append(str(output_file))

            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)
            logger.info("xfade转场合并成功")
            return True

        except Exception as e:
            logger.warning(f"xfade转场失败，使用简单合并: {e}")
            return False

    def _simple_merge_without_transitions(self, segment_files: List[str], temp_dir: Path) -> str:
        """简单合并视频片段（无转场）"""
        try:
            output_file = temp_dir / "simple_merged.mp4"

            # 创建文件列表
            list_file = temp_dir / "segments.txt"
            with open(list_file, 'w') as f:
                for segment in segment_files:
                    f.write(f"file '{segment}'\n")

            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(list_file),
                '-c', 'copy',
                str(output_file)
            ]

            subprocess.run(cmd, check=True, capture_output=True, text=True)
            logger.info("简单合并完成")
            return str(output_file)

        except Exception as e:
            logger.error(f"简单合并失败: {e}")
            return ""

    def _add_audio_to_video(self, video_file: str, audio_file: str, output_file: str, total_duration: float) -> bool:
        """为视频添加音频"""
        try:
            cmd = [
                'ffmpeg', '-y',
                '-i', video_file,
                '-i', audio_file,
                '-t', str(total_duration),
                '-map', '0:v',        # 映射视频流
                '-map', '1:a',        # 映射音频流
                '-c:v', 'copy',
                '-c:a', 'aac',
                '-b:a', '192k',
                '-ar', '44100',
                '-ac', '2',
                '-movflags', '+faststart',
                output_file
            ]

            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)
            logger.info("音频添加完成")
            return True

        except Exception as e:
            logger.error(f"添加音频失败: {e}")
            return False

    def _create_final_video(self,
                            image_list_file: Path,
                            subtitle_file: str,
                            audio_file: str,
                            output_file: str,
                            temp_dir: Path,
                            total_duration: float) -> bool:
        """
        创建最终视频文件

        Args:
            image_list_file: 图片列表文件
            subtitle_file: 字幕文件路径
            audio_file: 音频文件路径
            output_file: 输出文件路径
            temp_dir: 临时目录

        Returns:
            是否成功创建
        """
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 构建FFmpeg命令
        cmd = self._build_ffmpeg_command(
            str(image_list_file),
            subtitle_file,
            audio_file,
            str(output_path),
            temp_dir,
            total_duration
        )

        logger.info(f"执行FFmpeg命令...")
        logger.info(f"输出文件: {output_file}")

        try:
            result = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)
            logger.info("视频创建成功!")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg执行失败: {e}")
            logger.error(f"错误输出: {e.stderr}")
            return False
        except subprocess.TimeoutExpired:
            logger.error("视频创建超时")
            return False

    def _build_ffmpeg_command(self,
                               image_list_file: str,
                               subtitle_file: str,
                               audio_file: str,
                               output_file: str,
                               temp_dir: Path,
                               total_duration: float) -> List[str]:
        """
        构建FFmpeg命令

        Args:
            image_list_file: 图片列表文件路径
            subtitle_file: 字幕文件路径
            audio_file: 音频文件路径
            output_file: 输出文件路径
            temp_dir: 临时目录

        Returns:
            FFmpeg命令列表
        """
        cmd = [
            'ffmpeg', '-y',
            '-f', 'concat',
            '-safe', '0',
            '-i', str(image_list_file),
            '-i', audio_file,
        ]

        # 添加视频和字幕滤镜，添加像素格式转换以提高兼容性
        if Path(subtitle_file).suffix.lower() in ['.srt', '.ass', '.ssa']:
            # 如果是字幕文件，使用字幕滤镜
            subtitle_filter = f"subtitles={subtitle_file}:force_style='FontName=SimHei,FontSize=48,PrimaryColour=&HFFFFFF,OutlineColour=&H000000,Outline=2,Bold=0,Italic=0,Underline=0,StrikeOut=0,Spacing=0,Angle=0,BorderStyle=1,Alignment=2,MarginL=0,MarginR=0,MarginV=0'"
            combined_filter = f'[0:v]scale={self.video_width}:{self.video_height},setsar=1,format=yuv420p,{subtitle_filter}[v]'
        else:
            # 如果不是字幕文件，只进行基本处理
            combined_filter = f'[0:v]scale={self.video_width}:{self.video_height},setsar=1,format=yuv420p[v]'
        cmd.extend([
            '-filter_complex', combined_filter,
            '-map', '[v]',
            '-map', '1:a',  # 确保包含音频流
            '-c:v', self._get_video_codec(),
            '-preset', self._get_preset_param(),
            '-profile:v', 'high',  # 使用兼容的高清配置文件
            '-level:v', '4.1',     # 广泛支持的级别
            '-pix_fmt', 'yuv420p', # 强制使用yuv420p像素格式
            '-movflags', '+faststart',  # 优化网络播放
            '-r', str(self.fps),
            '-c:a', 'aac',
            '-b:a', '192k',
            '-ar', '44100',        # 标准音频采样率
            '-ac', '2',            # 立体声
            '-t', str(total_duration),  # 使用音频的总时长
        ])

        # 添加额外的编码参数以提高兼容性
        cmd.extend(self._get_additional_encoding_params())

        # 添加输出文件
        cmd.append(output_file)

        return cmd

    def _get_video_codec(self) -> str:
        """获取视频编码器"""
        if self.gpu_type == 'nvidia':
            return 'h264_nvenc'
        elif self.gpu_type == 'intel':
            return 'h264_qsv'
        elif self.gpu_type == 'amd':
            return 'h264_amf'
        else:
            return 'libx264'

    def _get_preset_param(self) -> str:
        """获取预设参数"""
        if self.gpu_type == 'nvidia':
            return 'fast'
        elif self.gpu_type == 'intel':
            return 'medium'
        elif self.gpu_type == 'amd':
            return 'balanced'
        else:
            return 'fast'

    def _get_additional_encoding_params(self) -> List[str]:
        """获取额外的编码参数以提高兼容性"""
        params = []

        if self.gpu_type == 'nvidia':
            # NVIDIA NVENC兼容性参数
            params.extend([
                '-rc', 'cbr',       # 恒定比特率，更兼容
                '-b:v', '2M',       # 设置视频比特率
                '-maxrate', '2.5M', # 最大比特率
                '-bufsize', '4M',   # 缓冲区大小
                '-cq', '23',         # 质量因子
                '-g', '30',          # 关键帧间隔
                '-bf', '2',          # B帧数量
            ])
        elif self.gpu_type == 'intel':
            # Intel Quick Sync兼容性参数
            params.extend([
                '-b:v', '2M',
                '-maxrate', '2.5M',
                '-bufsize', '4M',
                '-g', '30',
                '-bf', '2',
            ])
        elif self.gpu_type == 'amd':
            # AMD AMF兼容性参数
            params.extend([
                '-b:v', '2M',
                '-maxrate', '2.5M',
                '-bufsize', '4M',
                '-g', '30',
                '-bf', '2',
            ])
        else:
            # CPU编码兼容性参数
            params.extend([
                '-b:v', '2M',
                '-maxrate', '2.5M',
                '-bufsize', '4M',
                '-g', '30',
                '-bf', '2',
            ])

        return params

def create_simple_video(image_files: List[str],
                       subtitle_file: str,
                       audio_file: str,
                       output_file: str,
                       gpu_type: str = 'auto') -> bool:
    """
    便捷函数：创建简化视频

    Args:
        image_files: 图片文件路径列表
        subtitle_file: 字幕文件路径
        audio_file: 音频文件路径
        output_file: 输出文件路径
        gpu_type: GPU类型

    Returns:
        是否成功创建视频
    """
    editor = SimpleVideoEditor(gpu_type)
    return editor.create_video(image_files, subtitle_file, audio_file, output_file)

if __name__ == "__main__":
    # 示例使用
    image_files = [
        "/mnt/c/Users/Administrator/Desktop/剪辑/图片/阿修罗/*.png"
    ]
    subtitle_file = "/mnt/c/Users/Administrator/Desktop/剪辑/改写/阿修罗.docx"
    audio_file = "/mnt/c/Users/Administrator/Desktop/剪辑/音频/阿修罗.mp3"
    output_file = "/mnt/c/Users/Administrator/Desktop/剪辑/阿修罗视频.mp4"

    print("🚀 开始创建简化视频...")
    success = create_simple_video(
        image_files=image_files,
        subtitle_file=audio_file,
        audio_file=audio_file,
        output_file=output_file,
        gpu_type='nvidia'
    )

    if success:
        print(f"🎉 视频创建成功!")
        print(f"输出文件: {output_file}")
    else:
        print("❌ 视频创建失败!")