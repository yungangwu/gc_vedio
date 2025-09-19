# Auto Edit GPU加速启动器使用说明

## 功能特性

- 基于Docker容器化运行auto_edit.py
- 支持NVIDIA GPU硬件加速
- 可配置图片、音频、文本路径
- 支持单次运行和配置文件模式
- 交互式命令行界面

## 环境要求

- Docker
- NVIDIA Docker runtime
- Python 3.6+
- NVIDIA GPU驱动
- python-docx (用于读取.docx文件)

## 配置说明

### 主要配置文件: `auto_edit_config.json`

```json
{
  "ffmpeg": {
    "docker_image": "ffmpeg-nvidia",           // Docker镜像名称
    "cuda_docker_image": "cuda-runtime",       // CUDA基础镜像
    "container_name": "auto-edit-ffmpeg",      // 容器名称
    "gpu_ids": "all",                         // GPU设备ID
    "cuda_version": "12.2"                    // CUDA版本
  },
  "paths": {
    "images_dir": "/mnt/c/Users/Administrator/Desktop/剪辑/图片/考城皇",  // 图片目录
    "audio_path": "/mnt/c/Users/Administrator/Desktop/剪辑/音频/考城皇.mp3", // 音频文件
    "text_path": "/mnt/c/Users/Administrator/Desktop/剪辑/改写/考城皇.docx",   // 文本文件
    "output_path": "./output.mp4",             // 输出文件
    "temp_dir": "./temp",                      // 临时目录
    "logs_dir": "./logs"                       // 日志目录
  },
  "auto_edit_settings": {
    "save_intermediate": false,               // 保存中间文件
    "disable_subtitles": false,               // 禁用字幕
    "fast_export": false,                     // 快速导出
    "quality": "balanced",                    // 质量预设
    "subtitle_method": "adaptive",           // 字幕生成方法
    "log_level": "INFO"                       // 日志级别
  },
  "ffmpeg_settings": {
    "video_codec": "h264_nvenc",              // 视频编码器
    "preset": "medium",                       // 编码预设
    "crf": 23,                                // 质量参数
    "audio_codec": "aac",                     // 音频编码器
    "bitrate": "2000k",                       // 视频码率
    "threads": 0                              // 线程数
  }
}
```

## 使用方法

### 1. 设置环境

首次使用前需要设置环境：

```bash
# 使用启动脚本
./start_auto_edit.sh --setup

# 或直接使用Python
python3 auto_edit_launcher.py --setup
```

### 2. 更新路径配置

```bash
# 交互式更新
./start_auto_edit.sh --interactive

# 或直接更新配置
./start_auto_edit.sh --update-config \\
    --images-dir "/path/to/images" \\
    --audio-path "/path/to/audio.mp3" \\
    --text-path "/path/to/text.docx" \\
    --output "/path/to/output.mp4"
```

### 3. 使用配置文件中的路径运行

```bash
# 使用配置文件中的路径
./start_auto_edit.sh

# 或直接使用Python
python3 auto_edit_launcher.py
```

### 4. 直接指定路径运行

```bash
# 命令行模式
./start_auto_edit.sh \\
    --images-dir "/mnt/c/Users/Administrator/Desktop/剪辑/图片/考城皇" \\
    --audio-path "/mnt/c/Users/Administrator/Desktop/剪辑/音频/考城皇.mp3" \\
    --text-path "/mnt/c/Users/Administrator/Desktop/剪辑/改写/考城皇.docx" \\
    --output "output.mp4"
```

### 5. 直接使用文本内容（而不是文件）

```bash
# 直接输入文本内容
./start_auto_edit.sh \\
    --images-dir "/path/to/images" \\
    --audio-path "/path/to/audio.mp3" \\
    --text "这是视频的文案内容..." \\
    --output "output.mp4"
```

### 6. 交互模式

```bash
./start_auto_edit.sh --interactive
```

交互模式提供以下选项：
1. 设置环境
2. 更新路径配置
3. 使用配置文件中的路径运行
4. 指定新的路径运行
5. 显示当前配置
6. 退出

## 高级选项

### 质量设置
```bash
# 快速导出（牺牲质量）
./start_auto_edit.sh --fast-export

# 高质量导出
./start_auto_edit.sh --quality quality

# 平衡模式（默认）
./start_auto_edit.sh --quality balanced
```

### 字幕设置
```bash
# 保存中间文件（字幕、时间轴等）
./start_auto_edit.sh --save-intermediate

# 不在视频中嵌入字幕
./start_auto_edit.sh --no-embedded-subtitles

# 选择字幕生成方法
./start_auto_edit.sh --subtitle-method proportional  # 按比例
./start_auto_edit.sh --subtitle-method equal        # 均等
./start_auto_edit.sh --subtitle-method adaptive     # 自适应（默认）
```

### Docker选项
```bash
# 不使用Docker（直接运行）
./start_auto_edit.sh --no-docker

# 使用自定义配置文件
./start_auto_edit.sh --config custom_config.json
```

## 路径配置说明

### 在配置文件中配置路径

编辑 `auto_edit_config.json` 文件：

```json
{
  "paths": {
    "images_dir": "/mnt/c/Users/Administrator/Desktop/剪辑/图片/考城皇",
    "audio_path": "/mnt/c/Users/Administrator/Desktop/剪辑/音频/考城皇.mp3",
    "text_path": "/mnt/c/Users/Administrator/Desktop/剪辑/改写/考城皇.docx",
    "output_path": "./output.mp4"
  }
}
```

### 路径格式说明

- **Windows路径（WSL）**: `/mnt/c/Users/...`
- **Linux路径**: `/home/user/...`
- **相对路径**: `./images`, `./audio.mp3`

### 支持的文件格式

- **图片**: jpg, png, bmp, tiff等
- **音频**: mp3, wav, aac, flac等
- **文本**: .txt, .docx
- **输出**: .mp4, .mkv, .mov等

## 常见问题

### 1. Docker相关错误
```bash
# 检查Docker是否运行
docker --version

# 检查NVIDIA Docker是否可用
nvidia-docker --version
```

### 2. GPU相关错误
```bash
# 检查GPU状态
nvidia-smi

# 测试Docker GPU支持
docker run --gpus all nvidia/cuda:12.2-base nvidia-smi
```

### 3. 权限问题
确保脚本有执行权限：
```bash
chmod +x start_auto_edit.sh
```

### 4. 文件路径问题
- 确保路径存在且可访问
- 检查文件权限
- 在WSL中使用正确的路径格式（/mnt/c/...）

### 5. DOCX文件读取问题
安装python-docx库：
```bash
pip install python-docx
```

## 目录结构
```
ai_for_gcvideo/
├── auto_edit_launcher.py      # 主启动程序
├── start_auto_edit.sh         # 启动脚本
├── auto_edit_config.json      # 配置文件
├── AUTO_EDIT_USAGE.md         # 使用说明
├── auto_edit.py               # 原始auto_edit程序
├── auto_video_editor/         # 视频编辑模块
├── temp/                      # 临时文件目录
└── logs/                      # 日志文件目录
```

## 与原命令的对比

### 原命令：
```bash
python3 auto_edit.py \\
    /mnt/c/Users/Administrator/Desktop/剪辑/图片/考城皇 \\
    /mnt/c/Users/Administrator/Desktop/剪辑/音频/考城皇.mp3 \\
    /mnt/c/Users/Administrator/Desktop/剪辑/改写/考城皇.docx \\
    -o output.mp4
```

### 新方式（配置文件）：
```bash
# 1. 先配置路径
./start_auto_edit.sh --update-config \\
    --images-dir "/mnt/c/Users/Administrator/Desktop/剪辑/图片/考城皇" \\
    --audio-path "/mnt/c/Users/Administrator/Desktop/剪辑/音频/考城皇.mp3" \\
    --text-path "/mnt/c/Users/Administrator/Desktop/剪辑/改写/考城皇.docx" \\
    --output "output.mp4"

# 2. 直接运行
./start_auto_edit.sh
```

### 新方式（命令行）：
```bash
./start_auto_edit.sh \\
    --images-dir "/mnt/c/Users/Administrator/Desktop/剪辑/图片/考城皇" \\
    --audio-path "/mnt/c/Users/Administrator/Desktop/剪辑/音频/考城皇.mp3" \\
    --text-path "/mnt/c/Users/Administrator/Desktop/剪辑/改写/考城皇.docx" \\
    --output "output.mp4"
```

新方式的优势：
- 自动配置GPU加速
- 容器化运行，环境隔离
- 可配置化，支持多种模式
- 更好的错误处理和日志记录