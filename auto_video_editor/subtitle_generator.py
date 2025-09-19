"""
字幕生成模块
根据原文文本和音频生成字幕时间轴
"""

import re
import json
import logging
from typing import List, Tuple, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class SubtitleGenerator:
    """字幕生成器"""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.min_duration = self.config.get("min_subtitle_duration", 0.3)
        self.time_offset = self.config.get("time_offset", 0.0)  # 字幕时间偏移（秒）

    def split_sentences(self, text: str) -> List[str]:
        """
        将文本拆分为句子
        Args:
            text: 原始文本
        Returns:
            句子列表
        """
        # 中文和英文的句子分割
        sentences = []

        # 按中文标点分割
        chinese_pattern = r'[^。！？；\n]*[。！？；\n]+'
        chinese_sentences = re.findall(chinese_pattern, text.strip())

        for sentence in chinese_sentences:
            sentence = sentence.strip()
            if sentence:
                # 进一步处理长句子
                if len(sentence) > 50:
                    # 按逗号分割
                    comma_parts = [p.strip() for p in sentence.split('，') if p.strip()]
                    if len(comma_parts) > 1:
                        sentences.extend(comma_parts)
                    else:
                        sentences.append(sentence)
                else:
                    sentences.append(sentence)

        # 过滤空句子
        sentences = [s for s in sentences if s and len(s.strip()) > 0]

        logger.info(f"文本拆分为 {len(sentences)} 个句子")
        for i, sentence in enumerate(sentences[:5]):  # 显示前5个
            logger.info(f"  {i+1}. {sentence}")

        return sentences

    def estimate_sentence_duration(self, sentence: str, total_duration: float, total_chars: int) -> float:
        """
        估算句子时长
        Args:
            sentence: 句子文本
            total_duration: 总时长
            total_chars: 总字符数
        Returns:
            估算的句子时长
        """
        # 基于字符数比例分配时间
        char_count = len(sentence.strip())
        if total_chars > 0:
            duration = (char_count / total_chars) * total_duration
        else:
            duration = 2.0  # 默认2秒

        # 根据句子长度调整时长，确保与音频播放速度匹配
        # 短句子稍微延长，长句子稍微缩短，使时间分配更均匀
        if char_count <= 10:
            duration *= 1.2  # 短句子延长20%
        elif char_count >= 50:
            duration *= 0.9  # 长句子缩短10%

        # 确保最小时长
        return max(duration, self.min_duration)

    def generate_subtitles(self, text: str, audio_duration: float, method: str = "proportional") -> List[Tuple[float, float, str]]:
        """
        生成字幕时间轴
        Args:
            text: 原始文本
            audio_duration: 音频总时长
            method: 时间分配方法 ("proportional" 按比例, "equal" 平均分配, "adaptive" 自适应)
        Returns:
            字幕时间轴列表 [(start_time, end_time, text), ...]
        """
        logger.info(f"开始生成字幕，音频时长: {audio_duration:.2f}秒")

        # 1. 拆分句子
        sentences = self.split_sentences(text)
        self.sentences = sentences

        if not sentences:
            logger.warning("没有找到有效句子")
            return []

        # 2. 计算时间轴
        subtitles = []

        if method == "adaptive":
            # 使用自适应算法，减少累积误差
            subtitles = self._generate_adaptive_subtitles(sentences, audio_duration)
        elif method == "proportional":
            # 按字符数比例分配时间
            total_chars = sum(len(s.strip()) for s in sentences)
            current_time = 0.0

            for sentence in sentences:
                duration = self.estimate_sentence_duration(sentence, audio_duration, total_chars)
                end_time = current_time + duration

                # 确保不超过音频总时长
                if end_time > audio_duration:
                    end_time = audio_duration
                    duration = end_time - current_time

                if duration > 0:
                    subtitles.append((current_time, end_time, sentence.strip()))
                    current_time = end_time

                if current_time >= audio_duration:
                    break
        elif method == "equal":
            # 平均分配时间
            duration_per_sentence = audio_duration / len(sentences)
            current_time = 0.0

            for sentence in sentences:
                end_time = current_time + duration_per_sentence
                subtitles.append((current_time, end_time, sentence.strip()))
                current_time = end_time

        # 3. 后处理：合并过短的字幕
        subtitles = self._merge_short_subtitles(subtitles)

        # 4. 应用智能时间偏移调整
        subtitles = self._apply_smart_timing_adjustment(subtitles, audio_duration)

        # 5. 确保覆盖整个音频时长
        if subtitles and subtitles[-1][1] < audio_duration:
            last_subtitle = subtitles[-1]
            subtitles[-1] = (last_subtitle[0], audio_duration, last_subtitle[2])

        # 6. 验证和调整时间同步
        subtitles = self._validate_and_adjust_timing(subtitles, audio_duration)

        logger.info(f"生成 {len(subtitles)} 条字幕")
        for i, (start, end, text) in enumerate(subtitles[:5]):
            logger.info(f"  {i+1}. {start:.3f}s - {end:.3f}s: {text[:30]}...")

        # 调试：检查字幕时间分布
        if subtitles:
            first_start = subtitles[0][0]
            last_end = subtitles[-1][1]
            coverage = last_end - first_start
            logger.info(f"字幕时间分布: 首个开始={first_start:.3f}s, 最后结束={last_end:.3f}s, "
                       f"覆盖时长={coverage:.3f}s, 音频总长={audio_duration:.3f}s")

        return subtitles

    def _merge_short_subtitles(self, subtitles: List[Tuple[float, float, str]]) -> List[Tuple[float, float, str]]:
        """
        合并过短的字幕
        Args:
            subtitles: 原始字幕列表
        Returns:
            合并后的字幕列表
        """
        if not subtitles:
            return subtitles

        merged = []
        current_start, current_end, current_text = subtitles[0]

        for start, end, text in subtitles[1:]:
            duration = current_end - current_start

            if duration < self.min_duration:
                # 合并到当前字幕
                current_end = end
                current_text += " " + text
            else:
                # 保存当前字幕，开始新的字幕
                merged.append((current_start, current_end, current_text))
                current_start, current_end, current_text = start, end, text

        # 添加最后一个字幕
        merged.append((current_start, current_end, current_text))

        if len(merged) < len(subtitles):
            logger.info(f"合并了 {len(subtitles) - len(merged)} 个过短字幕")

        return merged

    def _validate_and_adjust_timing(self, subtitles: List[Tuple[float, float, str]], audio_duration: float) -> List[Tuple[float, float, str]]:
        """
        验证和调整字幕时间同步
        Args:
            subtitles: 原始字幕列表
            audio_duration: 音频总时长
        Returns:
            调整后的字幕列表
        """
        if not subtitles:
            return subtitles

        # 检查时间连续性
        adjusted_subtitles = []
        for i, (start, end, text) in enumerate(subtitles):
            # 确保开始时间不小于0
            start = max(0.0, start)

            # 确保结束时间大于开始时间
            if end <= start:
                end = start + self.min_duration

            # 确保不超过音频总时长
            if start >= audio_duration:
                break
            if end > audio_duration:
                end = audio_duration

            adjusted_subtitles.append((start, end, text))

        # 检查时间间隔是否合理
        for i in range(len(adjusted_subtitles) - 1):
            current_end = adjusted_subtitles[i][1]
            next_start = adjusted_subtitles[i + 1][0]

            # 如果间隔太小（小于0.1秒），调整下一个字幕的开始时间
            if next_start - current_end < 0.1:
                adjusted_subtitles[i + 1] = (
                    current_end + 0.1,
                    adjusted_subtitles[i + 1][1],
                    adjusted_subtitles[i + 1][2]
                )

        logger.info(f"时间同步调整完成，调整了 {len(adjusted_subtitles)} 条字幕")
        return adjusted_subtitles

    def _generate_adaptive_subtitles(self, sentences: List[str], audio_duration: float) -> List[Tuple[float, float, str]]:
        """
        生成自适应字幕时间轴，减少累积误差
        Args:
            sentences: 句子列表
            audio_duration: 音频总时长
        Returns:
            字幕时间轴列表
        """
        subtitles = []
        total_chars = sum(len(s.strip()) for s in sentences)

        # 分段处理，每段独立计算时间
        segment_size = max(1, len(sentences) // 4)  # 分成4段
        current_time = 0.0

        for i in range(0, len(sentences), segment_size):
            segment_sentences = sentences[i:i + segment_size]
            segment_chars = sum(len(s.strip()) for s in segment_sentences)

            # 计算当前段的时间范围
            segment_start_time = current_time
            segment_duration = (segment_chars / total_chars) * audio_duration
            segment_end_time = min(segment_start_time + segment_duration, audio_duration)

            # 为当前段内的句子分配时间
            segment_subtitles = []
            for j, sentence in enumerate(segment_sentences):
                # 在段内按比例分配时间
                sentence_chars = len(sentence.strip())
                sentence_duration = (sentence_chars / segment_chars) * segment_duration

                # 确保最小时长
                sentence_duration = max(sentence_duration, self.min_duration)

                end_time = current_time + sentence_duration

                # 确保不超过段结束时间
                if end_time > segment_end_time:
                    end_time = segment_end_time

                if end_time > current_time:
                    segment_subtitles.append((current_time, end_time, sentence.strip()))
                    current_time = end_time

                if current_time >= audio_duration:
                    break

            subtitles.extend(segment_subtitles)

            if current_time >= audio_duration:
                break

        return subtitles

    def _apply_smart_timing_adjustment(self, subtitles: List[Tuple[float, float, str]], audio_duration: float) -> List[Tuple[float, float, str]]:
        """
        应用智能时间偏移调整，根据字幕位置动态调整偏移量
        Args:
            subtitles: 原始字幕列表
            audio_duration: 音频总时长
        Returns:
            调整后的字幕列表
        """
        if not subtitles or self.time_offset == 0.0:
            return subtitles

        adjusted_subtitles = []

        for i, (start, end, text) in enumerate(subtitles):
            # 根据字幕在音频中的位置动态调整偏移
            position_ratio = start / audio_duration if audio_duration > 0 else 0

            # 动态偏移：开始部分偏移较大，中间部分偏移较小，结束部分偏移中等
            if position_ratio < 0.3:  # 前30%
                dynamic_offset = self.time_offset * 1.2  # 开始部分偏移更大
            elif position_ratio < 0.7:  # 中间30%-70%
                dynamic_offset = self.time_offset * 0.8  # 中间部分偏移较小
            else:  # 后30%
                dynamic_offset = self.time_offset * 1.0  # 结束部分正常偏移

            # 应用动态偏移
            new_start = max(0.0, start + dynamic_offset)
            new_end = max(0.0, end + dynamic_offset)

            # 确保时间合理性
            if new_end > new_start and new_start < audio_duration:
                adjusted_subtitles.append((new_start, new_end, text))

        logger.info(f"应用智能时间偏移调整，调整了 {len(adjusted_subtitles)} 条字幕")
        return adjusted_subtitles

    def save_subtitles(self, subtitles: List[Tuple[float, float, str]], output_path: str) -> None:
        """
        保存字幕到文件
        Args:
            subtitles: 字幕列表
            output_path: 输出文件路径
        """
        subtitle_data = {
            "subtitles": [
                {
                    "start_time": start,
                    "end_time": end,
                    "text": text,
                    "duration": end - start
                }
                for start, end, text in subtitles
            ],
            "total_count": len(subtitles),
            "total_duration": subtitles[-1][1] if subtitles else 0
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(subtitle_data, f, ensure_ascii=False, indent=2)

        logger.info(f"字幕已保存到: {output_path}")

    def load_subtitles(self, input_path: str) -> List[Tuple[float, float, str]]:
        """
        从文件加载字幕
        Args:
            input_path: 输入文件路径
        Returns:
            字幕列表
        """
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        subtitles = [
            (item["start_time"], item["end_time"], item["text"])
            for item in data["subtitles"]
        ]

        logger.info(f"从 {input_path} 加载了 {len(subtitles)} 条字幕")
        return subtitles

    def save_srt_subtitles(self, subtitles: List[Tuple[float, float, str]], output_path: str):
        """
        保存SRT格式的字幕文件
        Args:
            subtitles: 字幕列表 [(start_time, end_time, text), ...]
            output_path: 输出文件路径
        """
        def format_time(seconds: float) -> str:
            """将秒数转换为SRT时间格式 HH:MM:SS,mmm"""
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            milliseconds = int((seconds % 1) * 1000)
            return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"

        with open(output_path, 'w', encoding='utf-8') as f:
            # 写入UTF-8 BOM以确保兼容性
            f.write('\ufeff')
            for i, (start_time, end_time, text) in enumerate(subtitles, 1):
                f.write(f"{i}\n")
                f.write(f"{format_time(start_time)} --> {format_time(end_time)}\n")
                f.write(f"{text}\n\n")

        logger.info(f"SRT字幕文件已保存到: {output_path}")

    def save_vtt_subtitles(self, subtitles: List[Tuple[float, float, str]], output_path: str):
        """
        保存WebVTT格式的字幕文件（更兼容的格式）
        Args:
            subtitles: 字幕列表 [(start_time, end_time, text), ...]
            output_path: 输出文件路径
        """
        def format_time(seconds: float) -> str:
            """将秒数转换为VTT时间格式 HH:MM:SS.mmm"""
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            milliseconds = int((seconds % 1) * 1000)
            if hours > 0:
                return f"{hours:02d}:{minutes:02d}:{secs:02d}.{milliseconds:03d}"
            else:
                return f"{minutes:02d}:{secs:02d}.{milliseconds:03d}"

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("WEBVTT\n\n")
            for i, (start_time, end_time, text) in enumerate(subtitles, 1):
                f.write(f"{i}\n")
                f.write(f"{format_time(start_time)} --> {format_time(end_time)}\n")
                f.write(f"{text}\n\n")

        logger.info(f"WebVTT字幕文件已保存到: {output_path}")

    def save_ass_subtitles(self, subtitles: List[Tuple[float, float, str]], output_path: str):
        """
        保存ASS格式的字幕文件
        Args:
            subtitles: 字幕列表 [(start_time, end_time, text), ...]
            output_path: 输出文件路径
        """
        def format_time(seconds: float) -> str:
            """将秒数转换为ASS时间格式 H:MM:SS.cc"""
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            centiseconds = int((seconds % 1) * 100)
            return f"{hours:01d}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"

        with open(output_path, 'w', encoding='utf-8') as f:
            # 写入ASS文件头
            f.write("[Script Info]\n")
            f.write("Title: Generated Subtitles\n")
            f.write("ScriptType: v4.00+\n")
            f.write("WrapStyle: 0\n")
            f.write("ScaledBorderAndShadow: yes\n")
            f.write("YCbCr Matrix: None\n")
            f.write("\n")
            f.write("[V4+ Styles]\n")
            f.write("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")
            f.write("Style: Default,Microsoft YaHei,20,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,1,0,2,20,20,20,1\n")
            f.write("\n")
            f.write("[Events]\n")
            f.write("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")

            # 写入字幕事件
            for i, (start_time, end_time, text) in enumerate(subtitles):
                # 转义特殊字符
                text = text.replace('\\', '\\\\').replace('{', '\\{').replace('}', '\\}')
                f.write(f"Dialogue: 0,{format_time(start_time)},{format_time(end_time)},Default,,0,0,0,,{text}\n")

        logger.info(f"ASS字幕文件已保存到: {output_path}")