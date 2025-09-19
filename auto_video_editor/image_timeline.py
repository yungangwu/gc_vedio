"""
图片时间轴分配模块
根据字幕时间轴为每张图片分配展示时间
"""

import logging
from typing import List, Tuple, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class ImageTimelineAllocator:
    """图片时间轴分配器"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.min_image_duration = self.config.get("min_image_duration", 5.0)
    
    def allocate_timeline(self, 
                         image_paths: List[str], 
                         subtitles: List[Tuple[float, float, str]],
                         total_duration: float) -> List[Tuple[str, float, float]]:
        """
        为图片分配时间轴
        Args:
            image_paths: 图片路径列表
            subtitles: 字幕时间轴 [(start, end, text), ...]
            total_duration: 总时长
        Returns:
            图片时间轴 [(image_path, start_time, end_time), ...]
        """
        logger.info(f"开始分配图片时间轴，图片数量: {len(image_paths)}, 字幕数量: {len(subtitles)}")
        
        if not image_paths:
            logger.warning("没有提供图片")
            return []
        
        if not subtitles:
            logger.warning("没有提供字幕，使用平均分配")
            return self._equal_allocation(image_paths, total_duration)
        
        # 计算每张图片的展示时间
        image_timeline = []
        current_time = 0.0
        
        for i, image_path in enumerate(image_paths):
            # 找到当前时间点后第一个字幕的结束时间
            end_time = self._find_next_subtitle_end(current_time, subtitles, total_duration)
            
            # 确保最小展示时长
            if end_time - current_time < self.min_image_duration:
                # 找到下一个合适的结束时间
                end_time = self._find_suitable_end_time(current_time, subtitles, total_duration)
            
            # 确保不超过总时长
            end_time = min(end_time, total_duration)
            
            image_timeline.append((image_path, current_time, end_time, {}))
            current_time = end_time
            
            # 如果已经达到总时长，停止分配
            if current_time >= total_duration:
                break
        
        # 处理剩余的图片（如果有）
        remaining_images = image_paths[len(image_timeline):]
        if remaining_images and current_time < total_duration:
            remaining_timeline = self._allocate_remaining_images(remaining_images, current_time, total_duration)
            image_timeline.extend(remaining_timeline)
        
        logger.info(f"图片时间轴分配完成，共 {len(image_timeline)} 个时间段")
        for i, (path, start, end, _) in enumerate(image_timeline[:5]):
            logger.info(f"  {i+1}. {Path(path).name}: {start:.2f}s - {end:.2f}s (时长: {end-start:.2f}s)")
        
        return image_timeline
    
    def _find_next_subtitle_end(self, current_time: float, subtitles: List[Tuple[float, float, str]], total_duration: float) -> float:
        """
        找到当前时间点后第一个字幕的结束时间
        Args:
            current_time: 当前时间
            subtitles: 字幕列表
            total_duration: 总时长
        Returns:
            字幕结束时间
        """
        # 查找当前时间点后的字幕
        for start, end, text in subtitles:
            if start >= current_time:
                return end
        
        # 如果没有找到，返回总时长
        return total_duration
    
    def _find_suitable_end_time(self, current_time: float, subtitles: List[Tuple[float, float, str]], total_duration: float) -> float:
        """
        找到合适的结束时间（满足最小展示时长）
        Args:
            current_time: 当前时间
            subtitles: 字幕列表
            total_duration: 总时长
        Returns:
            合适的结束时间
        """
        target_end = current_time + self.min_image_duration
        
        # 查找第一个在目标时间之后的字幕结束时间
        for start, end, text in subtitles:
            if end >= target_end:
                return end
        
        # 如果没有找到，返回总时长
        return total_duration
    
    
    def _allocate_remaining_images(self, remaining_images: List[str], start_time: float, total_duration: float) -> List[Tuple[str, float, float, dict]]:
        """
        分配剩余图片的时间
        Args:
            remaining_images: 剩余图片列表
            start_time: 开始时间
            total_duration: 总时长
        Returns:
            剩余图片的时间轴
        """
        remaining_duration = total_duration - start_time
        if remaining_duration <= 0:
            return []
        
        duration_per_image = remaining_duration / len(remaining_images)
        timeline = []
        
        for i, image_path in enumerate(remaining_images):
            img_start = start_time + i * duration_per_image
            img_end = img_start + duration_per_image
            timeline.append((image_path, img_start, img_end, {}))
        
        return timeline
    
    def validate_timeline(self, timeline: List[Tuple[str, float, float]], total_duration: float) -> bool:
        """
        验证时间轴的合理性
        Args:
            timeline: 图片时间轴
            total_duration: 总时长
        Returns:
            是否验证通过
        """
        if not timeline:
            logger.warning("时间轴为空")
            return False
        
        # 检查时间连续性
        for i in range(len(timeline) - 1):
            current_end = timeline[i][2]
            next_start = timeline[i + 1][1]
            
            if abs(current_end - next_start) > 0.1:  # 允许0.1秒的误差
                logger.warning(f"时间不连续: 第{i+1}个图片结束于{current_end:.2f}s，第{i+2}个开始于{next_start:.2f}s")
                return False
        
        # 检查时长合理性
        for i, (path, start, end, _) in enumerate(timeline):
            duration = end - start
            if duration < self.min_image_duration:
                logger.warning(f"第{i+1}个图片时长过短: {duration:.2f}s (最小要求: {self.min_image_duration}s)")
                return False
        
        # 检查是否覆盖总时长
        first_start = timeline[0][1]
        last_end = timeline[-1][2]
        
        if first_start > 0.1:
            logger.warning(f"开始时间过晚: {first_start:.2f}s")
        
        if last_end < total_duration - 0.1:
            logger.warning(f"结束时间过早: {last_end:.2f}s (总时长: {total_duration:.2f}s)")
        
        logger.info("时间轴验证通过")
        return True
    
    def get_timeline_stats(self, timeline: List[Tuple[str, float, float]]) -> dict:
        """
        获取时间轴统计信息
        Args:
            timeline: 图片时间轴
        Returns:
            统计信息字典
        """
        if not timeline:
            return {}
        
        durations = [end - start for _, start, end, _ in timeline]
        
        stats = {
            "total_images": len(timeline),
            "total_duration": timeline[-1][2] - timeline[0][1],
            "average_duration": sum(durations) / len(durations),
            "min_duration": min(durations),
            "max_duration": max(durations),
            "first_image_start": timeline[0][1],
            "last_image_end": timeline[-1][2]
        }
        
        return stats
    
    def save_timeline(self, timeline: List[Tuple[str, float, float]], output_path: str) -> None:
        """
        保存时间轴到文件
        Args:
            timeline: 图片时间轴
            output_path: 输出文件路径
        """
        timeline_data = {
            "timeline": [
                {
                    "image_path": path,
                    "start_time": start,
                    "end_time": end,
                    "duration": end - start
                }
                for path, start, end, _ in timeline
            ],
            "stats": self.get_timeline_stats(timeline)
        }
        
        import json
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(timeline_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"时间轴已保存到: {output_path}")
    
    def load_timeline(self, input_path: str) -> List[Tuple[str, float, float]]:
        """
        从文件加载时间轴
        Args:
            input_path: 输入文件路径
        Returns:
            图片时间轴
        """
        import json
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        timeline = [
            (item["image_path"], item["start_time"], item["end_time"], {})
            for item in data["timeline"]
        ]
        
        logger.info(f"从 {input_path} 加载了时间轴，共 {len(timeline)} 个图片")
        return timeline

    def _equal_allocation(self, image_paths: List[str], total_duration: float) -> List[Tuple[str, float, float, dict]]:
        """
        平均分配时间轴
        Args:
            image_paths: 图片路径列表
            total_duration: 总时长
        Returns:
            图片时间轴 [(image_path, start_time, end_time, transition_info), ...]
        """
        if not image_paths:
            return []
        
        image_timeline = []
        duration_per_image = total_duration / len(image_paths)
        current_time = 0.0
        
        for image_path in image_paths:
            end_time = current_time + duration_per_image
            image_timeline.append((image_path, current_time, end_time, {}))
            current_time = end_time
        
        return image_timeline