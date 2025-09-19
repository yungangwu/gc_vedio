"""
转场模块
在图片之间添加转场效果
"""

import random
import logging
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Transition:
    """转场效果"""
    type: str
    duration: float
    parameters: Dict[str, Any]


class TransitionManager:
    """转场管理器"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.default_duration = self.config.get("transition_duration", 0.7)
        self.transition_types = self.config.get("transition_types", 
                                          ["fade", "zoom", "slide", "bounce", "fade_in", "fade_out", "wipe", "wipe_out"])
    
    def create_transition(self, transition_type: str = None, duration: float = None) -> Transition:
        """
        创建转场效果
        Args:
            transition_type: 转场类型，如果为None则随机选择
            duration: 转场时长，如果为None则使用默认值
        Returns:
            转场效果对象
        """
        if transition_type is None:
            transition_type = random.choice(self.transition_types)
        
        if duration is None:
            duration = self.default_duration
        
        parameters = self._generate_transition_parameters(transition_type)
        
        transition = Transition(
            type=transition_type,
            duration=duration,
            parameters=parameters
        )
        
        logger.debug(f"创建转场: {transition_type}, 时长: {duration}s")
        return transition
    
    def _generate_transition_parameters(self, transition_type: str) -> Dict[str, Any]:
        """
        生成转场参数
        Args:
            transition_type: 转场类型
        Returns:
            转场参数字典
        """
        if transition_type == "fade":
            # 淡入淡出
            return {
                "fade_in_duration": 0.3,
                "fade_out_duration": 0.3,
                "hold_duration": 0.1,
                "ease_type": "linear"
            }
        
        elif transition_type == "zoom":
            # 增强缩放转场 - 支持多种缩放中心和类型
            zoom_type = random.choice(["center", "top_left", "top_right", "bottom_left", "bottom_right", "random"])
            zoom_center = random.choice([(0.5, 0.5), (0.3, 0.3), (0.7, 0.7)])  # 不同的缩放中心
            scale_change = random.choice([0.05, 0.1, 0.15, 0.2])  # 随机缩放幅度
            
            if random.choice([True, False]):
                # 放大
                start_scale = 1.0
                end_scale = 1.0 + scale_change
            else:
                # 缩小
                start_scale = 1.0 + scale_change
                end_scale = 1.0
            
            return {
                "start_scale": start_scale,
                "end_scale": end_scale,
                "zoom_type": zoom_type,
                "zoom_center": zoom_center,
                "ease_type": "ease_in_out"
            }
        
        elif transition_type == "slide":
            # 滑动转场 - 优化参数使转场更平滑
            direction = random.choice(["left", "right", "up", "down"])
            return {
                "direction": direction,
                "slide_distance": 0.6,  # 进一步降低滑动距离，减少抖动感
                "ease_type": "ease_out"  # 使用缓出使滑动更自然
            }
        
        elif transition_type == "bounce":
            # 弹跳转场 - 进一步优化参数解决帧间跳跃问题
            return {
                "bounce_height": 0.025,  # 进一步大幅降低弹跳高度，减少帧间位移跳跃
                "bounce_count": 1,      # 保持单次弹跳，更简洁
                "bounce_duration": 2.0,  # 增加弹跳持续时间，使动作更舒缓
                "ease_type": "bounce_smooth"  # 使用平滑弹跳缓动函数
            }
        
        elif transition_type == "fade_in":
            # 渐显转场
            fade_type = random.choice(["normal", "pulse", "exponential", "bounce_fade"])
            return {
                "fade_type": fade_type,
                "ease_type": "ease_in"
            }
        
        elif transition_type == "fade_out":
            # 渐隐转场
            fade_type = random.choice(["normal", "pulse", "exponential"])
            return {
                "fade_type": fade_type,
                "ease_type": "ease_out"
            }
        
        elif transition_type == "wipe":
            # 雨刷入转场
            wipe_direction = random.choice(["left", "right", "up", "down", "diagonal", "radial"])
            wipe_type = random.choice(["linear", "circle"])
            return {
                "wipe_direction": wipe_direction,
                "wipe_type": wipe_type,
                "ease_type": "ease_in_out"
            }
        
        elif transition_type == "wipe_out":
            # 雨刷出转场
            wipe_direction = random.choice(["left", "right", "up", "down", "diagonal"])
            return {
                "wipe_direction": wipe_direction,
                "ease_type": "ease_in_out"
            }
        
        else:
            # 默认淡入淡出
            return {
                "fade_in_duration": 0.3,
                "fade_out_duration": 0.3,
                "hold_duration": 0.1,
                "ease_type": "linear"
            }
    
    def generate_transition_sequence(self, num_images: int) -> List[Transition]:
        """
        生成转场序列
        Args:
            num_images: 图片数量
        Returns:
            转场序列列表
        """
        if num_images <= 1:
            return []
        
        transitions = []
        
        # 每两张图片之间添加一个转场
        for i in range(num_images - 1):
            transition = self.create_transition()
            transitions.append(transition)
        
        logger.info(f"生成 {len(transitions)} 个转场效果")
        for i, transition in enumerate(transitions):
            logger.info(f"  {i+1}. {transition.type} ({transition.duration}s)")
        
        return transitions
    
    def apply_transition_to_timeline(self, timeline: List[Tuple[str, float, float]], 
                                   transitions: List[Transition]) -> List[Tuple[str, float, float, Dict]]:
        """
        将转场应用到时间轴
        Args:
            timeline: 原始时间轴 [(image_path, start_time, end_time), ...]
            transitions: 转场列表
        Returns:
            带转场的时间轴 [(image_path, start_time, end_time, transition_info), ...]
        """
        if not transitions or len(timeline) <= 1:
            # 没有转场，返回原始时间轴
            return [(path, start, end, {}) for path, start, end, _ in timeline]
        
        enhanced_timeline = []
        
        for i, (image_path, start_time, end_time, _) in enumerate(timeline):
            transition_info = {}
            
            # 为每张图片（除最后一张）添加转场
            if i < len(transitions):
                transition = transitions[i]
                transition_info = {
                    "out_transition": {
                        "type": transition.type,
                        "duration": transition.duration,
                        "parameters": transition.parameters
                    }
                }
            
            # 为每张图片（除第一张）添加入转场
            if i > 0:
                prev_transition = transitions[i - 1]
                transition_info["in_transition"] = {
                    "type": prev_transition.type,
                    "duration": prev_transition.duration,
                    "parameters": prev_transition.parameters
                }
            
            enhanced_timeline.append((image_path, start_time, end_time, transition_info))
        
        # 调整时间轴以适应转场
        adjusted_timeline = self._adjust_timeline_for_transitions(enhanced_timeline)
        
        return adjusted_timeline
    
    def _adjust_timeline_for_transitions(self, timeline: List[Tuple[str, float, float, Dict]]) -> List[Tuple[str, float, float, Dict]]:
        """
        调整时间轴以适应转场
        Args:
            timeline: 带转场信息的时间轴
        Returns:
            调整后的时间轴
        """
        if len(timeline) <= 1:
            return timeline
        
        adjusted_timeline = []
        current_time = 0.0
        
        for i, (image_path, original_start, original_end, transition_info) in enumerate(timeline):
            # 计算实际时长（考虑转场重叠）
            original_duration = original_end - original_start
            
            # 计算纯展示时间（减去转场时间）
            pure_display_time = original_duration
            
            # 如果有出转场，减去转场时间
            if "out_transition" in transition_info:
                out_duration = transition_info["out_transition"]["duration"]
                pure_display_time -= out_duration
            
            # 如果有入转场，减去转场时间
            if "in_transition" in transition_info:
                in_duration = transition_info["in_transition"]["duration"]
                pure_display_time -= in_duration
            
            # 确保最小展示时间
            min_display_time = 1.0  # 最小1秒纯展示
            pure_display_time = max(pure_display_time, min_display_time)
            
            # 计算新的时间范围
            new_start = current_time
            new_end = new_start + pure_display_time
            
            # 添加出转场时间
            if "out_transition" in transition_info:
                new_end += transition_info["out_transition"]["duration"]
            
            adjusted_timeline.append((image_path, new_start, new_end, transition_info))
            current_time = new_end
        
        logger.info(f"调整时间轴以适应转场，总时长: {current_time:.2f}s")
        return adjusted_timeline
    
    def get_transition_preview_info(self, transition: Transition) -> str:
        """
        获取转场预览信息
        Args:
            transition: 转场对象
        Returns:
            预览信息字符串
        """
        info = f"{transition.type} ({transition.duration}s)"
        
        if transition.type == "fade":
            params = transition.parameters
            info += f" - 淡入{params['fade_in_duration']}s, 淡出{params['fade_out_duration']}s"
        elif transition.type == "zoom":
            params = transition.parameters
            info += f" - 缩放{params['start_scale']}x -> {params['end_scale']}x"
        elif transition.type == "slide":
            params = transition.parameters
            info += f" - {params['direction']}滑动"
        elif transition.type == "bounce":
            params = transition.parameters
            info += f" - 弹跳{params['bounce_count']}次"
        elif transition.type == "fade_in":
            params = transition.parameters
            info += f" - 渐显({params['fade_type']})"
        elif transition.type == "fade_out":
            params = transition.parameters
            info += f" - 渐隐({params['fade_type']})"
        elif transition.type == "wipe":
            params = transition.parameters
            info += f" - {params['wipe_direction']}雨刷({params['wipe_type']})"
        elif transition.type == "wipe_out":
            params = transition.parameters
            info += f" - {params['wipe_direction']}雨刷出"
        
        return info
    
    def create_custom_transition(self, transition_type: str, duration: float, 
                               parameters: Dict[str, Any]) -> Transition:
        """
        创建自定义转场
        Args:
            transition_type: 转场类型
            duration: 转场时长
            parameters: 转场参数
        Returns:
            自定义转场对象
        """
        return Transition(
            type=transition_type,
            duration=duration,
            parameters=parameters
        )
    
    def validate_transition(self, transition: Transition) -> bool:
        """
        验证转场参数
        Args:
            transition: 转场对象
        Returns:
            是否有效
        """
        if transition.duration <= 0:
            logger.warning(f"转场时长必须大于0: {transition.duration}")
            return False
        
        if transition.type not in self.transition_types:
            logger.warning(f"未知的转场类型: {transition.type}")
            return False
        
        # 验证特定转场类型的参数
        if transition.type == "fade":
            params = transition.parameters
            required_keys = ["fade_in_duration", "fade_out_duration"]
            for key in required_keys:
                if key not in params:
                    logger.warning(f"缺少必需参数: {key}")
                    return False
        
        return True
    
    def save_transitions(self, transitions: List[Transition], output_path: str) -> None:
        """
        保存转场到文件
        Args:
            transitions: 转场列表
            output_path: 输出文件路径
        """
        import json
        
        transition_data = {
            "transitions": [
                {
                    "type": t.type,
                    "duration": t.duration,
                    "parameters": t.parameters
                }
                for t in transitions
            ],
            "total_count": len(transitions)
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(transition_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"转场已保存到: {output_path}")
    
    def load_transitions(self, input_path: str) -> List[Transition]:
        """
        从文件加载转场
        Args:
            input_path: 输入文件路径
        Returns:
            转场列表
        """
        import json
        
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        transitions = []
        for item in data["transitions"]:
            transition = Transition(
                type=item["type"],
                duration=item["duration"],
                parameters=item["parameters"]
            )
            transitions.append(transition)
        
        logger.info(f"从 {input_path} 加载了 {len(transitions)} 个转场")
        return transitions