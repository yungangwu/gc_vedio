# FFmpeg GPU加速启动器使用说明

## 功能特性

- 基于Docker容器化运行FFmpeg
- 支持NVIDIA GPU硬件加速
- 可配置路径和编码参数
- 支持单文件和批量处理
- 交互式命令行界面

## 环境要求

- Docker
- NVIDIA Docker runtime
- Python 3.6+
- NVIDIA GPU驱动

## 配置说明

### 主要配置文件: `ffmpeg_config.json`

```json
{
  "ffmpeg": {
    "docker_image": "ffmpeg-nvidia",           // Docker镜像名称
    "cuda_docker_image": "cuda-runtime",       // CUDA基础镜像
    "container_name": "ffmpeg-gpu",           // 容器名称
    "gpu_ids": "all",                         // GPU设备ID (all 或 0,1,2)
    "cuda_version": "12.2"                    // CUDA版本
  },
  "paths": {
    "input_dir": "./input",                   // 输入目录
    "output_dir": "./output",                 // 输出目录
    "temp_dir": "./temp",                     // 临时目录
    "logs_dir": "./logs"                      // 日志目录
  },
  "ffmpeg_settings": {
    "video_codec": "h264_nvenc",              // 视频编码器
    "preset": "medium",                       // 编码预设
    "crf": 23,                                // 质量参数
    "audio_codec": "aac",                     // 音频编码器
    "bitrate": "2000k",                       // 视频码率
    "threads": 0                              // 线程数 (0为自动)
  },
  "docker_config": {
    "privileged": false,                      // 特权模式
    "network": "host",                        // 网络模式
    "auto_remove": true,                      // 自动删除容器
    "volumes": [                              // 挂载卷
      "./input:/workspace/input",
      "./output:/workspace/output",
      "./temp:/workspace/temp"
    ]
  }
}
```

## 使用方法

### 1. 设置环境

首次使用前需要设置环境：

```bash
# 使用启动脚本
./start_ffmpeg.sh --setup

# 或直接使用Python
python3 ffmpeg_gpu_launcher.py --setup
```

### 2. 交互模式

```bash
./start_ffmpeg.sh --interactive
```

交互模式提供以下选项：
1. 设置环境
2. 处理单个文件
3. 批量处理文件
4. 退出

### 3. 命令行模式

#### 单文件处理
```bash
./start_ffmpeg.sh --input input.mp4 --output output.mp4
```

#### 批量处理
```bash
./start_ffmpeg.sh --batch --input-dir ./input --output-dir ./output --extension mp4
```

#### 不使用Docker（本地FFmpeg）
```bash
./start_ffmpeg.sh --input input.mp4 --output output.mp4 --no-docker
```

#### 显示当前配置
```bash
./start_ffmpeg.sh --show-config
```

#### 使用自定义配置文件
```bash
./start_ffmpeg.sh --config custom_config.json --input input.mp4 --output output.mp4
```

## 视频编码器选项

### NVIDIA GPU加速编码器
- `h264_nvenc` - H.264编码
- `hevc_nvenc` - H.265编码
- `av1_nvenc` - AV1编码 (需要较新的GPU)

### 编码预设 (Preset)
- `fast` - 快速编码，文件较大
- `medium` - 平衡速度和质量
- `slow` - 慢速编码，文件较小

### 质量参数 (CRF)
- 范围：0-51
- 数值越小质量越高，文件越大
- 推荐：18-28
- 默认：23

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

# 检查Docker GPU支持
docker run --gpus all nvidia/cuda:12.2-base nvidia-smi
```

### 3. 权限问题
确保脚本有执行权限：
```bash
chmod +x start_ffmpeg.sh
```

### 4. 目录权限
确保输出目录有写入权限：
```bash
chmod 755 input output temp logs
```

## 高级用法

### 自定义FFmpeg参数
可以通过修改配置文件中的`ffmpeg_settings`或通过代码添加额外参数：

```python
# 在代码中使用
additional_args = [
    "-vf", "scale=1920:1080",  # 缩放视频
    "-ss", "00:00:10",         # 开始时间
    "-t", "00:00:30"           # 持续时间
]
launcher.run_ffmpeg(input_file, output_file, additional_args)
```

### 多GPU使用
配置文件中设置GPU IDs：
```json
{
  "ffmpeg": {
    "gpu_ids": "0,1"  // 使用GPU 0和1
  }
}
```

### 性能优化
1. 使用更快的预设：`fast`
2. 调整CRF值：18-28
3. 使用多线程：`threads: 4`
4. 合理设置码率：根据视频分辨率调整

## 日志
日志文件保存在`./logs/ffmpeg_launcher.log`中，包含详细的运行信息和错误信息。

## 目录结构
```
ai_for_gcvideo/
├── ffmpeg_gpu_launcher.py    # 主启动程序
├── start_ffmpeg.sh          # 启动脚本
├── ffmpeg_config.json       # 配置文件
├── FFMPEG_USAGE.md          # 使用说明
├── input/                   # 输入文件目录
├── output/                  # 输出文件目录
├── temp/                    # 临时文件目录
└── logs/                    # 日志文件目录
```