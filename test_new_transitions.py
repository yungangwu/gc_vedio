#!/usr/bin/env python3
"""
新的转场效果测试
测试增强的缩放、渐显和雨刷效果
"""

import sys
import os
import tempfile
import random
from pathlib import Path

# 添加路径
sys.path.insert(0, '/home/yg/code/AIGC/ai_for_gcvideo')

from auto_video_editor.transition_manager import TransitionManager, Transition
from auto_video_editor.video_composer import VideoComposer
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_new_transitions():
    """测试新的转场效果"""
    logger.info("=" * 60)
    logger.info("测试新的转场效果")
    logger.info("=" * 60)
    
    # 创建转场管理器
    manager = TransitionManager()
    
    # 测试所有新的转场类型
    new_transition_types = ["zoom", "fade_in", "fade_out", "wipe", "wipe_out"]
    
    logger.info("新的转场类型:")
    for transition_type in new_transition_types:
        transition = manager.create_transition(transition_type)
        preview_info = manager.get_transition_preview_info(transition)
        logger.info(f"  {preview_info}")
    
    # 详细展示每种转场的参数
    logger.info("\n转场参数详情:")
    for transition_type in new_transition_types:
        logger.info(f"\n{transition_type.upper()} 转场:")
        
        # 创建多个示例以显示随机性
        for i in range(3):
            transition = manager.create_transition(transition_type)
            params = transition.parameters
            
            logger.info(f"  示例 {i+1}:")
            for key, value in params.items():
                if isinstance(value, tuple):
                    value_str = f"({value[0]:.2f}, {value[1]:.2f})"
                else:
                    value_str = str(value)
                logger.info(f"    {key}: {value_str}")

def test_enhanced_zoom():
    """测试增强的缩放效果"""
    logger.info("\n" + "=" * 60)
    logger.info("增强缩放效果测试")
    logger.info("=" * 60)
    
    manager = TransitionManager()
    
    # 测试不同的缩放类型
    zoom_types = ["center", "top_left", "top_right", "bottom_left", "bottom_right", "random"]
    
    logger.info("缩放类型测试:")
    for zoom_type in zoom_types:
        # 创建自定义缩放转场
        params = {
            "start_scale": 0.8,
            "end_scale": 1.2,
            "zoom_type": zoom_type,
            "zoom_center": (0.5, 0.5),
            "ease_type": "ease_in_out"
        }
        
        transition = manager.create_custom_transition("zoom", 1.0, params)
        preview_info = manager.get_transition_preview_info(transition)
        logger.info(f"  {preview_info}")

def test_fade_variations():
    """测试渐变效果变体"""
    logger.info("\n" + "=" * 60)
    logger.info("渐变效果变体测试")
    logger.info("=" * 60)
    
    manager = TransitionManager()
    
    # 测试不同的渐变类型
    fade_types = ["normal", "pulse", "exponential", "bounce_fade"]
    
    logger.info("渐显效果类型:")
    for fade_type in fade_types:
        params = {
            "fade_type": fade_type,
            "ease_type": "ease_in"
        }
        
        transition = manager.create_custom_transition("fade_in", 1.0, params)
        preview_info = manager.get_transition_preview_info(transition)
        logger.info(f"  {preview_info}")
    
    logger.info("\n渐隐效果类型:")
    for fade_type in fade_types[:-1]:  # 不包含bounce_fade
        params = {
            "fade_type": fade_type,
            "ease_type": "ease_out"
        }
        
        transition = manager.create_custom_transition("fade_out", 1.0, params)
        preview_info = manager.get_transition_preview_info(transition)
        logger.info(f"  {preview_info}")

def test_wipe_directions():
    """测试雨刷方向"""
    logger.info("\n" + "=" * 60)
    logger.info("雨刷方向测试")
    logger.info("=" * 60)
    
    manager = TransitionManager()
    
    # 测试不同的雨刷方向
    wipe_directions = ["left", "right", "up", "down", "diagonal", "radial"]
    wipe_types = ["linear", "circle"]
    
    logger.info("雨刷入效果:")
    for direction in wipe_directions:
        for wipe_type in wipe_types:
            params = {
                "wipe_direction": direction,
                "wipe_type": wipe_type,
                "ease_type": "ease_in_out"
            }
            
            transition = manager.create_custom_transition("wipe", 1.0, params)
            preview_info = manager.get_transition_preview_info(transition)
            logger.info(f"  {preview_info}")
    
    logger.info("\n雨刷出效果:")
    for direction in wipe_directions:
        if direction != "radial":  # 雨刷出不支持radial
            params = {
                "wipe_direction": direction,
                "ease_type": "ease_in_out"
            }
            
            transition = manager.create_custom_transition("wipe_out", 1.0, params)
            preview_info = manager.get_transition_preview_info(transition)
            logger.info(f"  {preview_info}")

def create_transition_demo():
    """创建转场效果演示"""
    logger.info("\n" + "=" * 60)
    logger.info("创建转场效果演示")
    logger.info("=" * 60)
    
    # 创建一些测试转场序列
    manager = TransitionManager()
    
    # 创建转场序列
    transitions = []
    transition_types = ["zoom", "fade_in", "slide", "bounce", "wipe", "fade_out", "wipe_out"]
    
    for i in range(10):
        transition_type = random.choice(transition_types)
        duration = random.uniform(0.5, 1.5)
        transition = manager.create_transition(transition_type, duration)
        transitions.append(transition)
    
    logger.info("随机转场序列:")
    for i, transition in enumerate(transitions):
        preview_info = manager.get_transition_preview_info(transition)
        logger.info(f"{i+1:2d}. {preview_info}")

def main():
    """主测试函数"""
    logger.info("开始测试新的转场效果...")
    
    try:
        # 运行所有测试
        test_new_transitions()
        test_enhanced_zoom()
        test_fade_variations()
        test_wipe_directions()
        create_transition_demo()
        
        logger.info("\n" + "=" * 60)
        logger.info("新转场效果测试完成")
        logger.info("=" * 60)
        
        logger.info("\n🎉 新增转场效果总结:")
        logger.info("✅ 增强缩放效果:")
        logger.info("   - 支持多个缩放中心 (中心、四角、随机)")
        logger.info("   - 随机缩放幅度和方向")
        logger.info("   - 平滑的位置调整")
        
        logger.info("\n✅ 渐显效果:")
        logger.info("   - 标准渐显")
        logger.info("   - 脉冲渐显")
        logger.info("   - 指数渐显")
        logger.info("   - 弹跳渐显")
        
        logger.info("\n✅ 渐隐效果:")
        logger.info("   - 标准渐隐")
        logger.info("   - 脉冲渐隐")
        logger.info("   - 指数渐隐")
        
        logger.info("\n✅ 雨刷入效果:")
        logger.info("   - 四个基本方向 (左、右、上、下)")
        logger.info("   - 对角线擦除")
        logger.info("   - 径向擦除 (从中心向外)")
        logger.info("   - 线性和圆形擦除模式")
        
        logger.info("\n✅ 雨刷出效果:")
        logger.info("   - 四个基本方向 (左、右、上、下)")
        logger.info("   - 对角线擦除")
        
        logger.info("\n📝 使用方法:")
        logger.info("1. 在auto_edit.py中，新的转场类型会自动随机应用")
        logger.info("2. 可以手动指定转场类型:")
        logger.info("   - zoom: 增强缩放")
        logger.info("   - fade_in: 渐显")
        logger.info("   - fade_out: 渐隐")
        logger.info("   - wipe: 雨刷入")
        logger.info("   - wipe_out: 雨刷出")
        
    except Exception as e:
        logger.error(f"测试过程中出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()