"""
视频合成与导出模块
使用MoviePy合成所有元素并导出MP4文件
"""

import os
import logging
import math
import random
from typing import List, Tuple, Dict, Any, Optional
from pathlib import Path

# 尝试导入numpy和PIL
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    print("警告: numpy未安装，某些效果可能不可用")

try:
    from PIL import Image, ImageDraw
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("警告: PIL未安装，某些效果可能不可用")

# 尝试导入MoviePy
try:
    from moviepy.editor import (
        VideoFileClip, AudioFileClip, ImageClip, CompositeVideoClip,
        TextClip, concatenate_videoclips, vfx, ColorClip
    )
    MOVIEPY_AVAILABLE = True
except ImportError:
    MOVIEPY_AVAILABLE = False
    print("警告: MoviePy未安装，请运行: pip install moviepy")

logger = logging.getLogger(__name__)


class VideoComposer:
    """视频合成器"""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.fps = self.config.get("fps", 30)
        self.resolution = self.config.get("resolution", (1920, 1080))
        self.codec = self.config.get("codec", "libx264")
        self.audio_codec = self.config.get("audio_codec", "aac")
        self.bitrate = self.config.get("bitrate", "2000k")

        # 性能优化设置
        self._setup_performance_optimization()

        if not MOVIEPY_AVAILABLE:
            raise ImportError("MoviePy未安装，请运行: pip install moviepy")

    def _setup_performance_optimization(self):
        """
        设置性能优化参数
        """
        import multiprocessing
        import platform

        # 获取系统信息
        self.cpu_count = multiprocessing.cpu_count()
        self.system = platform.system().lower()

        # 性能配置
        perf_config = self.config.get('performance', {})
        self.enable_hw_accel = perf_config.get('enable_hardware_acceleration', True)
        self.quality_preset = perf_config.get('quality_preset', 'balanced')
        self.max_threads = min(perf_config.get('max_threads', 8), self.cpu_count)

        # 根据质量预设调整基本参数
        if self.quality_preset == 'fast':
            self.bitrate = '1500k'
            self.fps = min(self.fps, 24)  # 降低帧率
        elif self.quality_preset == 'quality':
            self.bitrate = '2500k'
        else:  # balanced
            pass  # 使用默认值

        logger.info(f"性能优化设置: 质量预设={self.quality_preset}, 线程数={self.max_threads}, 硬件加速={self.enable_hw_accel}")

    def _check_encoder_available(self, encoder_name: str) -> bool:
        """
        检查FFmpeg编码器是否可用
        Args:
            encoder_name: 编码器名称
        Returns:
            是否可用
        """
        try:
            import subprocess
            result = subprocess.run([
                'ffmpeg', '-encoders'
            ], capture_output=True, text=True, timeout=10)

            # 更精确的检查：确保编码器名称在输出中且不是错误信息
            if result.returncode == 0 and encoder_name in result.stdout:
                # 进一步检查：尝试使用编码器进行简单测试
                test_result = subprocess.run([
                    'ffmpeg', '-f', 'lavfi', '-i', 'testsrc=duration=1:size=320x240:rate=1',
                    '-c:v', encoder_name, '-t', '0.1', '-f', 'null', '-'
                ], capture_output=True, text=True, timeout=5)
                return test_result.returncode == 0
            return False
        except:
            return False

    def _apply_performance_settings(self):
        """应用性能优化设置"""
        if self.performance_mode == "fast":
            # 极速模式：牺牲质量换取速度
            self.codec = "libx264"
            self.bitrate = "1500k"
            self.fps = min(self.fps, 24)  # 降低帧率
        elif self.performance_mode == "quality":
            # 高质量模式：优先质量
            self.codec = "libx265"
            self.bitrate = "3000k"
            # 保持原始帧率
        # balanced模式保持默认设置

    def compose_video(self,
                     image_timeline: List[Tuple[str, float, float, Dict]],
                     animations: List[Tuple[str, Dict[str, Any]]],
                     audio_path: str,
                     subtitles: List[Tuple[float, float, str]],
                     output_path: str) -> str:
        """
        合成视频
        Args:
            image_timeline: 图片时间轴 [(image_path, start, end, transition_info), ...]
            animations: 动画列表 [(image_path, animation_params), ...]
            audio_path: 音频文件路径
            subtitles: 字幕列表 [(start, end, text), ...]
            output_path: 输出文件路径
        Returns:
            输出文件路径
        """
        logger.info("开始合成视频...")

        # 1. 加载音频
        audio_clip = AudioFileClip(audio_path)
        total_duration = audio_clip.duration

        logger.info(f"音频时长: {total_duration:.2f}秒")

        # 2. 创建视频片段列表
        video_clips = []

        # 创建动画映射
        animation_map = {path: anim for path, anim in animations}

        for i, (image_path, start_time, end_time, transition_info) in enumerate(image_timeline):
            logger.info(f"处理图片 {i+1}/{len(image_timeline)}: {Path(image_path).name}")

            # 加载图片
            try:
                image_clip = ImageClip(image_path)
                image_clip = image_clip.set_duration(end_time - start_time)
                image_clip = image_clip.set_start(start_time)

                # 设置分辨率
                image_clip = image_clip.resize(self.resolution)

                # 应用动画
                if image_path in animation_map:
                    image_clip = self._apply_animation(image_clip, animation_map[image_path])

                # 应用转场
                if transition_info:
                    image_clip = self._apply_transition(image_clip, transition_info)

                video_clips.append(image_clip)

            except Exception as e:
                logger.error(f"处理图片 {image_path} 时出错: {e}")
                # 创建占位符片段
                placeholder = self._create_placeholder_clip(start_time, end_time)
                video_clips.append(placeholder)

        # 3. 添加字幕（如果有）
        all_clips = []
        subtitle_clips = []

        if subtitles:
            logger.info(f"添加字幕... 共 {len(subtitles)} 条字幕")
            logger.info(f"字幕示例: {subtitles[0] if subtitles else '无'}")
            subtitle_clips = self._create_subtitle_clips(subtitles)
            if subtitle_clips:
                logger.info(f"成功创建 {len(subtitle_clips)} 个字幕片段")
                all_clips.extend(subtitle_clips)
            else:
                logger.warning("字幕片段创建失败，跳过字幕添加")
        else:
            logger.info("没有字幕需要添加")

        # 4. 合成视频（一次性完成，避免重复CompositeVideoClip）
        logger.info("合成视频片段...")
        all_clips = video_clips + all_clips  # 视频片段 + 字幕片段
        final_video = CompositeVideoClip(all_clips, size=self.resolution)

        # 5. 添加音频
        logger.info("添加音频...")
        final_video = final_video.set_audio(audio_clip)

        # 6. 调整视频时长以匹配音频，同时调整字幕时长
        if final_video.duration > total_duration:
            # 截断视频和字幕
            final_video = final_video.subclip(0, total_duration)
        elif final_video.duration < total_duration:
            # 如果视频较短，扩展最后一帧
            final_video = final_video.set_duration(total_duration)

        # 重新调整字幕时长以匹配最终视频时长
        if subtitle_clips:
            logger.info("调整字幕时长以匹配最终视频...")
            for i, subtitle_clip in enumerate(subtitle_clips):
                # 确保字幕不会超出视频总时长
                if subtitle_clip.start > total_duration:
                    logger.warning(f"字幕 {i} 开始时间 {subtitle_clip.start} 超出视频时长 {total_duration}，将被移除")
                    subtitle_clips[i] = None
                elif subtitle_clip.end > total_duration:
                    # 截断字幕时长
                    new_duration = total_duration - subtitle_clip.start
                    if new_duration > 0:
                        subtitle_clips[i] = subtitle_clip.set_duration(new_duration)
                        logger.debug(f"字幕 {i} 时长从 {subtitle_clip.duration} 调整为 {new_duration}")
                    else:
                        logger.warning(f"字幕 {i} 被完全截断，将被移除")
                        subtitle_clips[i] = None

            # 移除无效的字幕片段
            subtitle_clips = [clip for clip in subtitle_clips if clip is not None]

            # 重新合成视频以应用字幕时长调整
            if subtitle_clips:
                all_clips = [final_video] + subtitle_clips
                final_video = CompositeVideoClip(all_clips, size=self.resolution)
                logger.info(f"字幕时长调整完成，剩余 {len(subtitle_clips)} 个字幕片段")

        # 7. 确保输出目录存在
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        # 8. 导出视频
        logger.info(f"导出视频到: {output_path}")
        self._export_video(final_video, output_path)

        # 9. 清理资源
        final_video.close()
        audio_clip.close()
        for clip in video_clips:
            clip.close()

        logger.info("视频合成完成!")
        return output_path

    def _apply_animation(self, clip: ImageClip, animation: Dict[str, Any]) -> ImageClip:
        """
        应用动画到图片片段
        Args:
            clip: 图片片段
            animation: 动画参数
        Returns:
            带动画的图片片段
        """
        start_keyframe = animation["start_keyframe"]
        end_keyframe = animation["end_keyframe"]

        # 应用缩放动画
        if start_keyframe["scale"] != end_keyframe["scale"]:
            # 创建缩放关键帧
            clip = clip.resize(
                lambda t: start_keyframe["scale"] +
                (end_keyframe["scale"] - start_keyframe["scale"]) *
                (t / clip.duration)
            )

        # 应用位置动画
        if start_keyframe["position"] != end_keyframe["position"]:
            # 创建位置关键帧
            def position_func(t):
                progress = t / clip.duration
                x = start_keyframe["position"][0] + (end_keyframe["position"][0] - start_keyframe["position"][0]) * progress
                y = start_keyframe["position"][1] + (end_keyframe["position"][1] - start_keyframe["position"][1]) * progress
                return (x * clip.w, y * clip.h)

            clip = clip.set_position(position_func)

        return clip

    def _apply_transition(self, clip: ImageClip, transition_info: Dict[str, Any]) -> ImageClip:
        """
        应用转场效果
        Args:
            clip: 图片片段
            transition_info: 转场信息
        Returns:
            带转场的图片片段
        """
        # 入转场
        if "in_transition" in transition_info:
            in_transition = transition_info["in_transition"]

            if in_transition["type"] == "fade":
                # 淡入效果
                fade_duration = in_transition["duration"]
                clip = clip.crossfadein(fade_duration)

            elif in_transition["type"] == "zoom":
                # 增强缩放入效果
                zoom_params = in_transition["parameters"]
                start_scale = zoom_params["start_scale"]
                end_scale = zoom_params["end_scale"]
                zoom_duration = in_transition["duration"]
                zoom_type = zoom_params.get("zoom_type", "center")  # 缩放类型
                zoom_center = zoom_params.get("zoom_center", (0.5, 0.5))  # 缩放中心
                ease_type = zoom_params.get("ease_type", "ease_in_out")

                def enhanced_zoom_in_func(t):
                    if t < zoom_duration:
                        progress = t / zoom_duration
                        progress = EasingFunctions.apply_easing(progress, ease_type)
                        scale = start_scale + (end_scale - start_scale) * progress

                        # 计算缩放中心的位置
                        if zoom_type == "center":
                            center_x, center_y = zoom_center
                        elif zoom_type == "top_left":
                            center_x, center_y = 0, 0
                        elif zoom_type == "top_right":
                            center_x, center_y = 1, 0
                        elif zoom_type == "bottom_left":
                            center_x, center_y = 0, 1
                        elif zoom_type == "bottom_right":
                            center_x, center_y = 1, 1
                        elif zoom_type == "random":
                            import random
                            center_x, center_y = random.random(), random.random()
                        else:  # 默认中心
                            center_x, center_y = 0.5, 0.5

                        # 创建缩放函数，返回缩放后的位置
                        def get_scaled_pos(pos_x, pos_y):
                            # 将相对坐标转换为缩放后的坐标
                            scaled_x = center_x + (pos_x - center_x) / scale
                            scaled_y = center_y + (pos_y - center_y) / scale
                            return (scaled_x * clip.w, scaled_y * clip.h)

                        # 对于MoviePy的resize函数，我们需要返回缩放比例
                        # 同时通过set_position来调整位置以模拟不同缩放中心
                        return scale
                    return end_scale

                clip = clip.resize(enhanced_zoom_in_func)

                # 如果不是中心缩放，需要调整位置
                if zoom_type != "center":
                    def zoom_position_func(t):
                        if t < zoom_duration:
                            progress = t / zoom_duration
                            progress = EasingFunctions.apply_easing(progress, ease_type)
                            scale = start_scale + (end_scale - start_scale) * progress

                            # 计算位置偏移以模拟缩放中心
                            if zoom_type == "top_left":
                                offset_x = 0
                                offset_y = 0
                            elif zoom_type == "top_right":
                                offset_x = (1 - 1/scale) * clip.w
                                offset_y = 0
                            elif zoom_type == "bottom_left":
                                offset_x = 0
                                offset_y = (1 - 1/scale) * clip.h
                            elif zoom_type == "bottom_right":
                                offset_x = (1 - 1/scale) * clip.w
                                offset_y = (1 - 1/scale) * clip.h
                            else:
                                offset_x = 0
                                offset_y = 0

                            return (offset_x, offset_y)
                        return (0, 0)

                    clip = clip.set_position(zoom_position_func)

            elif in_transition["type"] == "slide":
                # 滑入
                slide_params = in_transition["parameters"]
                direction = slide_params["direction"]
                slide_distance = slide_params["slide_distance"]
                slide_duration = in_transition["duration"]
                ease_type = slide_params.get("ease_type", "ease_out")

                def slide_in_func(t):
                    if t < slide_duration:
                        progress = t / slide_duration
                        progress = EasingFunctions.apply_easing(progress, ease_type)
                        if direction == "left":
                            x = -slide_distance * (1 - progress)
                            y = 0
                        elif direction == "right":
                            x = slide_distance * (1 - progress)
                            y = 0
                        elif direction == "up":
                            x = 0
                            y = -slide_distance * (1 - progress)
                        else:  # down
                            x = 0
                            y = slide_distance * (1 - progress)
                        return (x, y)
                    return (0, 0)

                clip = clip.set_position(slide_in_func)

            elif in_transition["type"] == "bounce":
                # 弹跳入 - 优化版本
                bounce_params = in_transition["parameters"]
                bounce_height = bounce_params["bounce_height"]
                bounce_duration = in_transition["duration"]

                def bounce_in_func(t):
                    if t < bounce_duration:
                        progress = t / bounce_duration
                        # 使用平滑弹跳缓动函数
                        bounce_progress = EasingFunctions.bounce_smooth(progress)
                        y = -bounce_height * bounce_progress
                        return (0, y)
                    return (0, 0)

                clip = clip.set_position(bounce_in_func)

            elif in_transition["type"] == "fade_in":
                # 渐显效果 - 从透明到不透明
                fade_params = in_transition["parameters"]
                fade_duration = in_transition["duration"]
                fade_type = fade_params.get("fade_type", "normal")  # 渐显类型
                ease_type = fade_params.get("ease_type", "ease_in")

                def fade_in_alpha_func(t):
                    if t < fade_duration:
                        progress = t / fade_duration
                        progress = EasingFunctions.apply_easing(progress, ease_type)

                        if fade_type == "normal":
                            # 标准渐显
                            return progress
                        elif fade_type == "pulse":
                            # 脉冲渐显
                            return 0.5 + 0.5 * math.sin(progress * math.pi)
                        elif fade_type == "exponential":
                            # 指数渐显
                            return progress ** 2
                        elif fade_type == "bounce_fade":
                            # 弹跳渐显
                            return EasingFunctions.bounce_smooth(progress)
                        else:
                            return progress
                    return 1.0

                # 使用vfx.fadein创建渐显效果
                clip = clip.fadein(fade_duration)

            elif in_transition["type"] == "wipe":
                # 雨刷效果
                wipe_params = in_transition["parameters"]
                wipe_duration = in_transition["duration"]
                wipe_direction = wipe_params.get("wipe_direction", "left")  # 擦除方向
                wipe_type = wipe_params.get("wipe_type", "linear")  # 擦除类型
                ease_type = wipe_params.get("ease_type", "ease_in_out")

                def wipe_position_func(t):
                    """雨刷位置函数 - 简化实现"""
                    if t < wipe_duration:
                        progress = t / wipe_duration
                        progress = EasingFunctions.apply_easing(progress, ease_type)

                        if wipe_direction == "left":
                            # 从左到右擦除
                            offset_x = -clip.w * (1 - progress)
                            offset_y = 0
                        elif wipe_direction == "right":
                            # 从右到左擦除
                            offset_x = clip.w * (1 - progress)
                            offset_y = 0
                        elif wipe_direction == "up":
                            # 从上到下擦除
                            offset_x = 0
                            offset_y = -clip.h * (1 - progress)
                        elif wipe_direction == "down":
                            # 从下到上擦除
                            offset_x = 0
                            offset_y = clip.h * (1 - progress)
                        elif wipe_direction == "diagonal":
                            # 对角线擦除
                            offset_x = -clip.w * (1 - progress)
                            offset_y = -clip.h * (1 - progress)
                        elif wipe_direction == "radial":
                            # 径向擦除 - 使用缩放模拟
                            scale = 1 - (1 - progress) * 0.5  # 从50%放大到100%
                            return scale
                        else:
                            offset_x = 0
                            offset_y = 0

                        return (offset_x, offset_y)

                    return (0, 0)

                # 应用雨刷效果
                if wipe_direction == "radial":
                    # 径向擦除使用缩放
                    def wipe_scale_func(t):
                        if t < wipe_duration:
                            progress = t / wipe_duration
                            progress = EasingFunctions.apply_easing(progress, ease_type)
                            scale = 0.5 + 0.5 * progress  # 从50%到100%
                            return scale
                        return 1.0
                    clip = clip.resize(wipe_scale_func)
                else:
                    # 其他方向使用位置移动
                    clip = clip.set_position(wipe_position_func)

        # 出转场
        if "out_transition" in transition_info:
            out_transition = transition_info["out_transition"]

            if out_transition["type"] == "fade":
                # 淡出效果
                fade_duration = out_transition["duration"]
                clip = clip.crossfadeout(fade_duration)

            elif out_transition["type"] == "zoom":
                # 缩放出
                zoom_params = out_transition["parameters"]
                start_scale = zoom_params["start_scale"]
                end_scale = zoom_params["end_scale"]
                zoom_duration = out_transition["duration"]
                ease_type = zoom_params.get("ease_type", "ease_in_out")

                def zoom_out_func(t):
                    if t > clip.duration - zoom_duration:
                        progress = (t - (clip.duration - zoom_duration)) / zoom_duration
                        progress = EasingFunctions.apply_easing(progress, ease_type)
                        scale = start_scale + (end_scale - start_scale) * progress
                        return scale
                    return start_scale

                clip = clip.resize(zoom_out_func)

            elif out_transition["type"] == "slide":
                # 滑出
                slide_params = out_transition["parameters"]
                direction = slide_params["direction"]
                slide_distance = slide_params["slide_distance"]
                slide_duration = out_transition["duration"]
                ease_type = slide_params.get("ease_type", "ease_out")

                def slide_out_func(t):
                    if t > clip.duration - slide_duration:
                        progress = (t - (clip.duration - slide_duration)) / slide_duration
                        progress = EasingFunctions.apply_easing(progress, ease_type)
                        if direction == "left":
                            x = -slide_distance * progress
                            y = 0
                        elif direction == "right":
                            x = slide_distance * progress
                            y = 0
                        elif direction == "up":
                            x = 0
                            y = -slide_distance * progress
                        else:  # down
                            x = 0
                            y = slide_distance * progress
                        return (x, y)
                    return (0, 0)

                clip = clip.set_position(slide_out_func)

            elif out_transition["type"] == "bounce":
                # 弹跳出 - 优化版本
                bounce_params = out_transition["parameters"]
                bounce_height = bounce_params["bounce_height"]
                bounce_duration = out_transition["duration"]

                def bounce_out_func(t):
                    if t > clip.duration - bounce_duration:
                        progress = (t - (clip.duration - bounce_duration)) / bounce_duration
                        # 使用反转的平滑弹跳缓动函数
                        bounce_progress = 1 - EasingFunctions.bounce_smooth(1 - progress)
                        y = -bounce_height * bounce_progress
                        return (0, y)
                    return (0, 0)

                clip = clip.set_position(bounce_out_func)

        return clip

    def _create_subtitle_clips(self, subtitles: List[Tuple[float, float, str]]) -> List[ImageClip]:
        """
        创建字幕片段 - 性能优化版本
        Args:
            subtitles: 字幕列表
        Returns:
            字幕片段列表
        """
        if not subtitles:
            return []

        subtitle_clips = []
        logger.info(f"开始批量创建 {len(subtitles)} 个字幕片段")

        # 预加载字体和设置（避免重复加载）
        from PIL import Image, ImageDraw, ImageFont
        import hashlib
        import threading

        font_size = self.config.get("font_size", 60)
        font_color = self.config.get("font_color", "white")
        stroke_color = self.config.get("stroke_color", "black")
        stroke_width = self.config.get("stroke_width", 2)

        # 字体路径（只加载一次）
        font_paths = [
            '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
            '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
            '/System/Library/Fonts/Arial Unicode.ttf'
        ]

        # 尝试加载字体
        font = None
        for font_path in font_paths:
            if os.path.exists(font_path):
                try:
                    font = ImageFont.truetype(font_path, font_size)
                    logger.info(f"使用字体: {font_path}")
                    break
                except Exception as e:
                    logger.warning(f"字体 {font_path} 加载失败: {e}")

        if font is None:
            font = ImageFont.load_default()
            logger.warning("使用默认字体")

        # 创建测试绘图对象用于文本测量
        test_img = Image.new('RGB', (1, 1), color=(0, 0, 0))
        test_draw = ImageDraw.Draw(test_img)

        # 计算共享参数
        max_width = int(self.resolution[0] * 0.9)
        margin = 40
        line_height = font_size * 1.2
        position = self.config.get("position", "bottom")
        margin_pos = self.config.get("margin", 80)

        # 临时文件管理
        temp_files = []

        # 批量处理字幕
        for i, (start_time, end_time, text) in enumerate(subtitles):
            try:
                text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()[:8]
                subtitle_img_path = f"/tmp/subtitle_{i}_{text_hash}.png"
                temp_files.append(subtitle_img_path)

                # 优化的文本换行函数（使用预创建的test_draw）
                def wrap_text_optimized(text, font, max_width):
                    """优化的文本换行"""
                    lines = []
                    current_line = ""

                    for char in text:
                        test_line = current_line + char
                        bbox = test_draw.textbbox((0, 0), test_line, font=font)
                        text_width = bbox[2] - bbox[0]

                        if text_width <= max_width - margin:
                            current_line = test_line
                        else:
                            if current_line:
                                lines.append(current_line)
                                current_line = char
                            else:
                                lines.append(char)

                    if current_line:
                        lines.append(current_line)

                    return lines

                # 获取换行后的文本
                wrapped_lines = wrap_text_optimized(text, font, max_width)

                # 限制最大行数，防止字幕占用太多屏幕空间
                max_lines = 4
                if len(wrapped_lines) > max_lines:
                    # 截断过长的文本
                    wrapped_lines = wrapped_lines[:max_lines]
                    # 在最后一行添加省略号
                    if len(wrapped_lines[-1]) > 2:
                        wrapped_lines[-1] = wrapped_lines[-1][:-2] + "..."

                num_lines = len(wrapped_lines)

                # 重新计算图像高度
                height = int(num_lines * line_height + 40)
                img = Image.new('RGBA', (max_width, height), (0, 0, 0, 0))
                draw = ImageDraw.Draw(img)

                # 绘制多行文本（先绘制描边，再绘制填充）
                y_start = (height - (num_lines - 1) * line_height) // 2

                for i, line in enumerate(wrapped_lines):
                    y_pos = y_start + i * line_height

                    if stroke_width > 0:
                        # 绘制描边效果
                        for dx in [-stroke_width, 0, stroke_width]:
                            for dy in [-stroke_width, 0, stroke_width]:
                                if dx != 0 or dy != 0:
                                    draw.text((max_width//2 + dx, y_pos + dy), line,
                                            fill=stroke_color, font=font, anchor='mm')

                    # 绘制主文本
                    draw.text((max_width//2, y_pos), line, fill=font_color, font=font, anchor='mm')

                # 保存图像
                img.save(subtitle_img_path)
                logger.debug(f"字幕图片已保存: {subtitle_img_path}")

                # 创建ImageClip
                subtitle_clip = ImageClip(subtitle_img_path, transparent=True)

                # 设置字幕位置
                if position == "bottom":
                    pos = ('center', self.resolution[1] - margin_pos - height//2)
                elif position == "top":
                    pos = ('center', margin_pos + height//2)
                else:  # center
                    pos = ('center', 'center')

                subtitle_clip = subtitle_clip.set_position(pos)
                subtitle_clip = subtitle_clip.set_start(start_time)
                subtitle_clip = subtitle_clip.set_duration(end_time - start_time)

                subtitle_clips.append(subtitle_clip)

                # 每20个字幕输出一次进度
                if (i + 1) % 20 == 0:
                    logger.info(f"已处理 {i + 1}/{len(subtitles)} 个字幕")

                # 调试字幕时间信息
                if i < 3:  # 只记录前3个字幕的详细信息
                    logger.info(f"字幕 {i+1} 时间信息: 开始={start_time:.3f}s, 结束={end_time:.3f}s, "
                               f"持续时间={end_time-start_time:.3f}s, 文本='{text[:20]}...'")

            except Exception as e:
                logger.error(f"创建字幕 '{text}' 失败: {e}")
                continue

        # 异步清理临时文件（不影响主流程）
        def cleanup_temp_files():
            import time
            time.sleep(2)  # 延迟清理，确保视频写入完成
            for file_path in temp_files:
                try:
                    if os.path.exists(file_path):
                        os.remove(file_path)
                except:
                    pass

        # 启动清理线程
        cleanup_thread = threading.Thread(target=cleanup_temp_files)
        cleanup_thread.daemon = True
        cleanup_thread.start()

        logger.info(f"成功创建 {len(subtitle_clips)} 个字幕片段")
        if subtitle_clips:
            first_clip = subtitle_clips[0]
            logger.info(f"第一个字幕片段信息: 开始={first_clip.start:.2f}s, 持续时间={first_clip.duration:.2f}s")

        return subtitle_clips

    def _create_placeholder_clip(self, start_time: float, end_time: float) -> ColorClip:
        """
        创建占位符片段（用于图片加载失败的情况）
        Args:
            start_time: 开始时间
            end_time: 结束时间
        Returns:
            占位符片段
        """
        # 创建黑色背景
        placeholder = ColorClip(
            size=self.resolution,
            color=(0, 0, 0),
            duration=end_time - start_time
        )
        placeholder = placeholder.set_start(start_time)

        # 添加错误文字
        try:
            error_text = TextClip(
                "图片加载失败",
                fontsize=40,
                color="red",
                size=self.resolution
            )
            error_text = error_text.set_position('center')
            error_text = error_text.set_duration(end_time - start_time)

            return CompositeVideoClip([placeholder, error_text])
        except:
            return placeholder

    def _export_video(self, video_clip: CompositeVideoClip, output_path: str) -> None:
        """
        导出视频文件
        Args:
            video_clip: 视频片段
            output_path: 输出路径
        """
        # 确保输出目录存在
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        # 导出参数 - 高性能优化版本
        import multiprocessing
        import platform

        cpu_count = multiprocessing.cpu_count()
        system = platform.system().lower()

        # 根据性能配置调整参数
        perf_config = self.config.get('performance', {})
        enable_hw_accel = perf_config.get('enable_hardware_acceleration', True)
        use_fast_preset = perf_config.get('use_fast_preset', True)
        optimize_speed = perf_config.get('optimize_for_speed', True)
        max_threads = perf_config.get('max_threads', 8)
        quality_preset = perf_config.get('quality_preset', 'balanced')

        # 动态调整线程数
        optimal_threads = min(cpu_count, max_threads)

        # 根据质量预设调整参数
        if quality_preset == 'fast':
            preset = 'ultrafast'
            crf = '28'  # 较低质量，更快速度
            bitrate = '1500k'
        elif quality_preset == 'balanced':
            preset = 'fast'
            crf = '23'
            bitrate = self.bitrate
        else:  # quality
            preset = 'medium'
            crf = '20'
            bitrate = '2500k'

        # 构建FFmpeg参数
        ffmpeg_params = [
            '-movflags', '+faststart',  # 优化流媒体播放
            '-crf', crf,  # 质量与速度平衡
            '-preset', preset,  # 编码预设
            '-threads', str(optimal_threads),  # 线程数
        ]

        # 硬件加速支持 - 先检查编码器是否可用
        if enable_hw_accel and system == 'linux':
            # 检查NVENC是否可用
            if self._check_encoder_available('h264_nvenc'):
                ffmpeg_params.extend(['-c:v', 'h264_nvenc'])
                logger.info("使用NVIDIA硬件加速编码")
            else:
                logger.info("NVIDIA硬件加速不可用，使用软件编码")
        elif enable_hw_accel and system == 'windows':
            # 检查QuickSync是否可用
            if self._check_encoder_available('h264_qsv'):
                ffmpeg_params.extend(['-c:v', 'h264_qsv'])
                logger.info("使用Intel QuickSync硬件加速编码")
            else:
                logger.info("Intel QuickSync硬件加速不可用，使用软件编码")

        # 根据优化速度设置调整参数
        if optimize_speed:
            ffmpeg_params.extend([
                '-x264opts', 'no-scenecut',  # 禁用场景切换检测
                '-tune', 'fastdecode',  # 优化解码速度
                '-profile:v', 'baseline'  # 使用baseline profile
            ])

        write_params = {
            'fps': self.fps,
            'codec': self.codec,
            'audio_codec': self.audio_codec,
            'bitrate': bitrate,
            'threads': optimal_threads,
            'preset': preset,
            'verbose': False,
            'logger': None,
            'ffmpeg_params': ffmpeg_params
        }

        # 导出视频
        try:
            video_clip.write_videofile(
                output_path,
                **write_params
            )
        except Exception as e:
            logger.error(f"导出视频时出错: {e}")
            logger.info("尝试使用软件编码...")

            # 回退到软件编码
            fallback_params = write_params.copy()
            fallback_params['ffmpeg_params'] = [
                '-movflags', '+faststart',
                '-crf', '23',
                '-preset', 'fast',
                '-threads', str(optimal_threads)
            ]

            try:
                video_clip.write_videofile(
                    output_path,
                    **fallback_params
                )
                logger.info("软件编码成功")
            except Exception as e2:
                logger.error(f"软件编码也失败: {e2}")
                # 最后尝试最简单的参数
                simple_params = {
                    'fps': self.fps,
                    'codec': 'libx264',
                    'audio_codec': 'aac',
                    'bitrate': '1500k',
                    'threads': 1,
                    'preset': 'ultrafast',
                    'verbose': False,
                    'logger': None
                }
                video_clip.write_videofile(
                    output_path,
                    **simple_params
                )

    def preview_video_info(self, image_timeline: List[Tuple], audio_path: str) -> Dict[str, Any]:
        """
        预览视频信息
        Args:
            image_timeline: 图片时间轴
            audio_path: 音频路径
        Returns:
            视频信息字典
        """
        # 加载音频获取时长
        try:
            audio_clip = AudioFileClip(audio_path)
            total_duration = audio_clip.duration
            audio_clip.close()
        except:
            total_duration = 0

        # 计算统计信息
        image_count = len(image_timeline)
        total_image_duration = sum(end - start for _, start, end, _ in image_timeline)

        info = {
            "total_images": image_count,
            "total_duration": total_duration,
            "audio_duration": total_duration,
            "resolution": self.resolution,
            "fps": self.fps,
            "estimated_file_size": self._estimate_file_size(total_duration),
            "timeline_summary": [
                {
                    "image": Path(path).name,
                    "start": start,
                    "end": end,
                    "duration": end - start
                }
                for path, start, end, _ in image_timeline[:5]  # 只显示前5个
            ]
        }

        return info

    def _estimate_file_size(self, duration: float) -> str:
        """
        估算文件大小
        Args:
            duration: 视频时长（秒）
        Returns:
            估算的文件大小字符串
        """
        # 简单估算： bitrate * duration / 8
        bitrate_mbps = int(self.bitrate.replace('k', '')) / 1000  # 转换为Mbps
        size_mb = bitrate_mbps * duration / 8  # MB
        size_gb = size_mb / 1024  # GB

        if size_gb >= 1:
            return f"{size_gb:.1f} GB"
        else:
            return f"{size_mb:.1f} MB"

    def validate_inputs(self, image_timeline: List[Tuple], audio_path: str,
                       output_path: str) -> bool:
        """
        验证输入参数
        Args:
            image_timeline: 图片时间轴
            audio_path: 音频路径
            output_path: 输出路径
        Returns:
            是否验证通过
        """
        # 验证图片
        if not image_timeline:
            logger.error("图片时间轴为空")
            return False

        for image_path, start_time, end_time, _ in image_timeline:
            if not os.path.exists(image_path):
                logger.error(f"图片文件不存在: {image_path}")
                return False

            if start_time >= end_time:
                logger.error(f"时间范围无效: {start_time} >= {end_time}")
                return False

        # 验证音频
        if not os.path.exists(audio_path):
            logger.error(f"音频文件不存在: {audio_path}")
            return False

        # 验证输出路径
        output_dir = Path(output_path).parent
        if not output_dir.exists():
            try:
                output_dir.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                logger.error(f"无法创建输出目录: {output_dir}")
                return False

        return True


class EasingFunctions:
    """缓动函数类"""

    @staticmethod
    def linear(t: float) -> float:
        """线性缓动"""
        return t

    @staticmethod
    def ease_in_out(t: float) -> float:
        """缓入缓出"""
        if t < 0.5:
            return 2 * t * t
        return 1 - 2 * (1 - t) * (1 - t)

    @staticmethod
    def ease_out(t: float) -> float:
        """缓出"""
        return 1 - (1 - t) * (1 - t)

    @staticmethod
    def ease_in(t: float) -> float:
        """缓入"""
        return t * t

    @staticmethod
    def bounce(t: float) -> float:
        """优化的弹跳缓动 - 减少帧间跳跃"""
        if t < 1/2.75:
            return 7.5625 * t * t
        elif t < 2/2.75:
            t -= 1.5/2.75
            return 7.5625 * t * t + 0.75
        elif t < 2.5/2.75:
            t -= 2.25/2.75
            return 7.5625 * t * t + 0.9375
        else:
            t -= 2.625/2.75
            return 7.5625 * t * t + 0.984375

    @staticmethod
    def bounce_smooth(t: float) -> float:
        """平滑弹跳缓动 - 专为帧间连贯性优化"""
        if t <= 0:
            return 0
        elif t >= 1:
            return 1

        # 使用更平滑的弹跳曲线，进一步减少帧间突变
        # 预处理：非常缓慢的起始阶段
        if t < 0.15:
            # 二次函数缓慢开始
            return 0.3 * t * t / 0.0225

        # 主要上升阶段 - 使用三次贝塞尔曲线
        elif t < 0.35:
            progress = (t - 0.15) / 0.2
            # 三次贝塞尔曲线：平滑加速
            return 0.3 + 0.5 * (progress * progress * (3 - 2 * progress))

        # 顶部过渡阶段 - 平滑减速
        elif t < 0.5:
            progress = (t - 0.35) / 0.15
            # 使用sin函数创建平滑的减速
            return 0.8 + 0.15 * math.sin(progress * math.pi / 2)

        # 下降阶段 - 平滑下降
        elif t < 0.7:
            progress = (t - 0.5) / 0.2
            # 使用二次函数平滑下降
            return 0.95 - 0.15 * progress * progress

        # 小回弹阶段
        elif t < 0.85:
            progress = (t - 0.7) / 0.15
            # 非常小的回弹
            return 0.8 + 0.05 * math.sin(progress * math.pi / 2)

        # 最终稳定阶段 - 极其缓慢的接近1
        else:
            progress = (t - 0.85) / 0.15
            # 使用缓动函数平滑接近目标
            return 0.85 + 0.15 * (1 - math.cos(progress * math.pi / 2))

    @staticmethod
    def elastic(t: float) -> float:
        """弹性缓动"""
        if t == 0 or t == 1:
            return t
        return -(2 ** (10 * (t - 1))) * math.sin((t - 1.1) * 5 * math.pi)

    @staticmethod
    def apply_easing(t: float, ease_type: str) -> float:
        """应用缓动函数"""
        easing_map = {
            "linear": EasingFunctions.linear,
            "ease_in_out": EasingFunctions.ease_in_out,
            "ease_out": EasingFunctions.ease_out,
            "ease_in": EasingFunctions.ease_in,
            "bounce": EasingFunctions.bounce,
            "bounce_smooth": EasingFunctions.bounce_smooth,
            "elastic": EasingFunctions.elastic
        }
        func = easing_map.get(ease_type, EasingFunctions.linear)
        return func(t)