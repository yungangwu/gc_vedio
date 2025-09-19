"""
关键帧动画模块
为每张图片设置关键帧动画（位移、缩放）
"""

import random
import logging
from typing import Tuple, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class AnimationKeyframe:
    """动画关键帧"""
    time: float
    position: Tuple[float, float]  # (x, y) 相对位置，范围 [-1, 1]
    scale: float  # 缩放比例


class KeyframeAnimator:
    """关键帧动画器"""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.position_range = self.config.get("position_range", 0.21)  # ±21%
        self.scale_range = self.config.get("scale_range", 0.10)      # ±10%
        self.animation_type = self.config.get("animation_type", "linear")

    def generate_keyframes(self, duration: float, image_size: Tuple[int, int], reduce_motion: bool = False) -> Dict[str, Any]:
        """
        为单张图片生成关键帧动画
        Args:
            duration: 图片展示时长
            image_size: 图片尺寸 (width, height)
            reduce_motion: 是否减少动画幅度（避免与转场冲突）
        Returns:
            动画参数字典
        """
        # 生成随机动画参数
        animation_params = self._generate_animation_params(reduce_motion)

        # 创建关键帧
        start_keyframe = AnimationKeyframe(
            time=0.0,
            position=animation_params["start_pos"],
            scale=animation_params["start_scale"]
        )

        end_keyframe = AnimationKeyframe(
            time=duration,
            position=animation_params["end_pos"],
            scale=animation_params["end_scale"]
        )

        # 生成动画曲线
        animation_curve = self._generate_animation_curve(duration, start_keyframe, end_keyframe)

        result = {
            "duration": duration,
            "image_size": image_size,
            "start_keyframe": {
                "time": start_keyframe.time,
                "position": start_keyframe.position,
                "scale": start_keyframe.scale
            },
            "end_keyframe": {
                "time": end_keyframe.time,
                "position": end_keyframe.position,
                "scale": end_keyframe.scale
            },
            "animation_curve": animation_curve,
            "animation_type": self.animation_type,
            "description": animation_params["description"]
        }

        logger.debug(f"生成动画: {animation_params['description']}")
        return result

    def _generate_animation_params(self, reduce_motion: bool = False) -> Dict[str, Any]:
        """
        生成随机动画参数
        Args:
            reduce_motion: 是否减少动画幅度
        Returns:
            动画参数字典
        """
        # 根据是否减少动画调整参数
        if reduce_motion:
            position_range = self.position_range * 0.3  # 减少到30%
            scale_range = self.scale_range * 0.3         # 减少到30%
            # 更倾向于静态动画
            animation_types = ["static", "static", "pan", "zoom"]
        else:
            position_range = self.position_range
            scale_range = self.scale_range
            animation_types = ["pan", "zoom", "pan_zoom", "static"]
        
        # 随机选择动画类型
        animation_type = random.choice(animation_types)

        if animation_type == "pan":
            # 纯平移
            start_pos = (
                random.uniform(-position_range, position_range),
                random.uniform(-position_range, position_range)
            )
            end_pos = (
                random.uniform(-position_range, position_range),
                random.uniform(-position_range, position_range)
            )
            start_scale = 1.0
            end_scale = 1.0
            description = f"平移: ({start_pos[0]:.2f}, {start_pos[1]:.2f}) -> ({end_pos[0]:.2f}, {end_pos[1]:.2f})"

        elif animation_type == "zoom":
            # 纯缩放
            start_pos = (0.0, 0.0)
            end_pos = (0.0, 0.0)
            start_scale = 1.0
            end_scale = 1.0 + random.uniform(-scale_range, scale_range)
            description = f"缩放: {start_scale:.2f}x -> {end_scale:.2f}x"

        elif animation_type == "pan_zoom":
            # 平移+缩放
            start_pos = (
                random.uniform(-position_range, position_range),
                random.uniform(-position_range, position_range)
            )
            end_pos = (
                random.uniform(-position_range, position_range),
                random.uniform(-position_range, position_range)
            )
            start_scale = 1.0
            end_scale = 1.0 + random.uniform(-scale_range, scale_range)
            description = f"平移+缩放: 位置移动，缩放 {start_scale:.2f}x -> {end_scale:.2f}x"

        else:  # static
            # 静态
            start_pos = (0.0, 0.0)
            end_pos = (0.0, 0.0)
            start_scale = 1.0
            end_scale = 1.0
            description = "静态"

        return {
            "start_pos": start_pos,
            "end_pos": end_pos,
            "start_scale": start_scale,
            "end_scale": end_scale,
            "animation_type": animation_type,
            "description": description
        }

    def _generate_animation_curve(self, duration: float, start_keyframe: AnimationKeyframe, end_keyframe: AnimationKeyframe) -> Dict[str, Any]:
        """
        生成动画曲线
        Args:
            duration: 动画时长
            start_keyframe: 开始关键帧
            end_keyframe: 结束关键帧
        Returns:
            动画曲线字典
        """
        # 生成关键帧点
        keyframe_points = []

        # 根据动画类型生成不同数量的关键帧
        if self.animation_type == "linear":
            # 线性动画，只需要开始和结束关键帧
            keyframe_points = [
                {"time": 0.0, "position": start_keyframe.position, "scale": start_keyframe.scale},
                {"time": duration, "position": end_keyframe.position, "scale": end_keyframe.scale}
            ]
        else:
            # 非线性动画，添加中间关键帧
            num_points = 5  # 5个关键帧点
            for i in range(num_points):
                t = i / (num_points - 1)  # 0到1的时间进度
                time = t * duration

                # 使用缓动函数
                eased_t = self._ease_function(t, self.animation_type)

                # 插值计算位置和缩放
                position = (
                    start_keyframe.position[0] + (end_keyframe.position[0] - start_keyframe.position[0]) * eased_t,
                    start_keyframe.position[1] + (end_keyframe.position[1] - start_keyframe.position[1]) * eased_t
                )
                scale = start_keyframe.scale + (end_keyframe.scale - start_keyframe.scale) * eased_t

                keyframe_points.append({
                    "time": time,
                    "position": position,
                    "scale": scale
                })

        return {
            "type": self.animation_type,
            "keyframe_points": keyframe_points,
            "duration": duration
        }

    def _ease_function(self, t: float, ease_type: str) -> float:
        """
        缓动函数
        Args:
            t: 时间进度 (0-1)
            ease_type: 缓动类型
        Returns:
            缓动后的时间进度
        """
        if ease_type == "linear":
            return t
        elif ease_type == "ease_in":
            return t * t
        elif ease_type == "ease_out":
            return 1 - (1 - t) * (1 - t)
        elif ease_type == "ease_in_out":
            return 2 * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 2) / 2
        else:
            return t

    def get_position_at_time(self, animation: Dict[str, Any], time: float) -> Tuple[float, float]:
        """
        获取指定时间的位置
        Args:
            animation: 动画参数
            time: 时间点
        Returns:
            位置坐标 (x, y)
        """
        curve = animation["animation_curve"]
        keyframe_points = curve["keyframe_points"]

        # 找到时间点前后的关键帧
        for i in range(len(keyframe_points) - 1):
            current_point = keyframe_points[i]
            next_point = keyframe_points[i + 1]

            if current_point["time"] <= time <= next_point["time"]:
                # 线性插值
                t = (time - current_point["time"]) / (next_point["time"] - current_point["time"])
                position = (
                    current_point["position"][0] + (next_point["position"][0] - current_point["position"][0]) * t,
                    current_point["position"][1] + (next_point["position"][1] - current_point["position"][1]) * t
                )
                return position

        # 如果超出范围，返回最近的关键帧位置
        if time <= keyframe_points[0]["time"]:
            return keyframe_points[0]["position"]
        else:
            return keyframe_points[-1]["position"]

    def get_scale_at_time(self, animation: Dict[str, Any], time: float) -> float:
        """
        获取指定时间的缩放比例
        Args:
            animation: 动画参数
            time: 时间点
        Returns:
            缩放比例
        """
        curve = animation["animation_curve"]
        keyframe_points = curve["keyframe_points"]

        # 找到时间点前后的关键帧
        for i in range(len(keyframe_points) - 1):
            current_point = keyframe_points[i]
            next_point = keyframe_points[i + 1]

            if current_point["time"] <= time <= next_point["time"]:
                # 线性插值
                t = (time - current_point["time"]) / (next_point["time"] - current_point["time"])
                scale = current_point["scale"] + (next_point["scale"] - current_point["scale"]) * t
                return scale

        # 如果超出范围，返回最近的关键帧缩放
        if time <= keyframe_points[0]["time"]:
            return keyframe_points[0]["scale"]
        else:
            return keyframe_points[-1]["scale"]

    def generate_animations_for_timeline(self, timeline: list) -> list:
        """
        为时间轴中的所有图片生成动画
        Args:
            timeline: 图片时间轴 [(image_path, start_time, end_time), ...]
        Returns:
            动画列表 [(image_path, animation_params), ...]
        """
        animations = []

        for image_path, start_time, end_time, transition_info in timeline:
            duration = end_time - start_time

            # 假设图片尺寸（实际使用时应该从图片文件获取）
            image_size = (1920, 1080)  # 默认尺寸

            # 检查是否有转场，有转场时减少动画幅度
            has_transition = bool(transition_info)
            animation_params = self.generate_keyframes(duration, image_size, reduce_motion=has_transition)

            # 添加时间偏移
            animation_params["start_time"] = start_time
            animation_params["end_time"] = end_time

            animations.append((image_path, animation_params))

        logger.info(f"为 {len(animations)} 张图片生成了动画")
        return animations

    def save_animations(self, animations: list, output_path: str) -> None:
        """
        保存动画参数到文件
        Args:
            animations: 动画列表
            output_path: 输出文件路径
        """
        import json

        animation_data = {
            "animations": [
                {
                    "image_path": path,
                    "animation": anim
                }
                for path, anim in animations
            ],
            "total_count": len(animations)
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(animation_data, f, ensure_ascii=False, indent=2)

        logger.info(f"动画参数已保存到: {output_path}")

    def load_animations(self, input_path: str) -> list:
        """
        从文件加载动画参数
        Args:
            input_path: 输入文件路径
        Returns:
            动画列表
        """
        import json

        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        animations = [
            (item["image_path"], item["animation"])
            for item in data["animations"]
        ]

        logger.info(f"从 {input_path} 加载了 {len(animations)} 个动画")
        return animations