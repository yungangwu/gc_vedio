# 自动化视频编辑工具配置文件

# 视频参数
VIDEO_CONFIG = {
    "fps": 30,
    "resolution": (1920, 1080),
    "codec": "libx264",
    "audio_codec": "aac",
    "bitrate": "2000k"
}

# 性能优化配置
PERFORMANCE_CONFIG = {
    "enable_hardware_acceleration": True,  # 禁用硬件加速（避免兼容性问题）
    "use_fast_preset": True,  # 使用快速编码预设
    "optimize_for_speed": True,  # 优化速度而非质量
    "max_threads": 8,  # 最大线程数
    "memory_limit_mb": 4096,  # 内存限制（MB）
    "quality_preset": "balanced"  # 质量预设：fast, balanced, quality
}

# 时间参数
TIME_CONFIG = {
    "min_image_duration": 5.0,  # 每张图片最小展示时长（秒）
    "transition_duration": 1.5,  # 转场时长（秒）- 增加使转场更平滑
    "min_subtitle_duration": 0.3,  # 最小字幕时长（秒）
}

# 动画参数
ANIMATION_CONFIG = {
    "position_range": 0.21,  # 位移范围（±21%）
    "scale_range": 0.10,    # 缩放范围（±10%）
    "animation_type": "linear"  # 动画类型：linear, ease_in, ease_out
}

# 转场类型
TRANSITION_TYPES = ["fade", "zoom", "slide", "bounce"]

# 字幕参数
SUBTITLE_CONFIG = {
    "font_size": 60,
    "font_color": "white",
    "stroke_color": "black",
    "stroke_width": 2,
    "position": "bottom",  # top, center, bottom
    "margin": 80,
    "time_offset": 0 # 字幕时间偏移（秒）- 负值表示提前，正值表示延后
    # 调整为-0.8秒，更精确地匹配音频播放速度
}

# 输出路径
OUTPUT_CONFIG = {
    "default_output_dir": "./output_videos",
    "temp_dir": "./temp"
}

# 日志配置
LOG_CONFIG = {
    "level": "INFO",  # DEBUG, INFO, WARNING, ERROR
    "file": "video_editor.log"
}
