#!/usr/bin/env python3
"""
FFmpeg GPU加速启动器
支持Docker容器化GPU加速FFmpeg处理
"""

import json
import os
import subprocess
import argparse
import logging
from pathlib import Path
from typing import Dict, List, Optional
import signal
import sys


class FfmpegGpuLauncher:
    def __init__(self, config_path: str = "ffmpeg_config.json"):
        self.config_path = config_path
        self.config = self._load_config()
        self.logger = self._setup_logging()

    def _load_config(self) -> Dict:
        """加载配置文件"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            return config
        except FileNotFoundError:
            print(f"配置文件 {self.config_path} 不存在，将使用默认配置")
            return self._get_default_config()
        except json.JSONDecodeError as e:
            print(f"配置文件格式错误: {e}")
            return self._get_default_config()

    def _get_default_config(self) -> Dict:
        """获取默认配置"""
        return {
            "ffmpeg": {
                "docker_image": "ffmpeg-nvidia",
                "cuda_docker_image": "cuda-runtime",
                "container_name": "ffmpeg-gpu",
                "gpu_ids": "all",
                "cuda_version": "12.2"
            },
            "paths": {
                "input_dir": "./input",
                "output_dir": "./output",
                "temp_dir": "./temp",
                "logs_dir": "./logs"
            },
            "ffmpeg_settings": {
                "video_codec": "h264_nvenc",
                "preset": "medium",
                "crf": 23,
                "audio_codec": "aac",
                "bitrate": "2000k",
                "threads": 0
            },
            "docker_config": {
                "privileged": False,
                "network": "host",
                "auto_remove": True,
                "volumes": [
                    "./input:/workspace/input",
                    "./output:/workspace/output",
                    "./temp:/workspace/temp"
                ]
            }
        }

    def _setup_logging(self) -> logging.Logger:
        """设置日志"""
        logs_dir = Path(self.config["paths"]["logs_dir"])
        logs_dir.mkdir(parents=True, exist_ok=True)

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(logs_dir / "ffmpeg_launcher.log"),
                logging.StreamHandler()
            ]
        )
        return logging.getLogger("FfmpegGpuLauncher")

    def _create_directories(self):
        """创建必要的目录"""
        paths = self.config["paths"]
        for path_key, path_value in paths.items():
            if path_key != "logs_dir":  # logs_dir已经在_setup_logging中创建
                Path(path_value).mkdir(parents=True, exist_ok=True)
                self.logger.info(f"创建目录: {path_value}")

    def _check_docker(self) -> bool:
        """检查Docker是否可用"""
        try:
            subprocess.run(["docker", "--version"], check=True, capture_output=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            self.logger.error("Docker未安装或不可用")
            return False

    def _check_nvidia_docker(self) -> bool:
        """检查nvidia-docker是否可用"""
        try:
            subprocess.run(["nvidia-docker", "--version"], check=True, capture_output=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            try:
                # 检查docker是否有nvidia runtime
                result = subprocess.run(
                    ["docker", "info", "--format", "{{.Runtimes}}"],
                    check=True, capture_output=True, text=True
                )
                return "nvidia" in result.stdout
            except (subprocess.CalledProcessError, FileNotFoundError):
                self.logger.error("NVIDIA Docker runtime不可用")
                return False

    def _build_ffmpeg_docker_image(self):
        """构建FFmpeg Docker镜像"""
        dockerfile_content = f"""
FROM nvidia/cuda:{self.config['ffmpeg']['cuda_version']}-devel-ubuntu22.04

RUN apt-get update && apt-get install -y \\
    ffmpeg \\
    libnvidia-encode-470 \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# 设置环境变量
ENV NVIDIA_DRIVER_CAPABILITIES=compute,video,utility

# 添加运行用户
RUN useradd -m -u 1000 ffmpeguser
USER ffmpeguser

ENTRYPOINT ["ffmpeg"]
"""

        dockerfile_path = Path("Dockerfile.ffmpeg")
        with open(dockerfile_path, 'w') as f:
            f.write(dockerfile_content)

        self.logger.info("构建FFmpeg Docker镜像...")
        try:
            subprocess.run([
                "docker", "build",
                "-t", self.config["ffmpeg"]["docker_image"],
                "-f", str(dockerfile_path),
                "."
            ], check=True)
            self.logger.info("FFmpeg Docker镜像构建成功")
        finally:
            dockerfile_path.unlink()

    def _build_docker_command(self, ffmpeg_args: List[str]) -> List[str]:
        """构建Docker命令"""
        docker_cmd = ["docker", "run"]

        # GPU配置
        gpu_ids = self.config["ffmpeg"]["gpu_ids"]
        if gpu_ids == "all":
            docker_cmd.extend(["--gpus", "all"])
        else:
            docker_cmd.extend(["--gpus", f'"{gpu_ids}"'])

        # 容器配置
        docker_config = self.config["docker_config"]
        if docker_config["privileged"]:
            docker_cmd.append("--privileged")

        if docker_config["network"]:
            docker_cmd.extend(["--network", docker_config["network"]])

        if docker_config["auto_remove"]:
            docker_cmd.append("--rm")

        # 挂载卷
        for volume in docker_config["volumes"]:
            docker_cmd.extend(["-v", volume])

        # 容器名称
        container_name = self.config["ffmpeg"]["container_name"]
        if container_name:
            docker_cmd.extend(["--name", container_name])

        # 工作目录
        docker_cmd.extend(["-w", "/workspace"])

        # 镜像和命令
        docker_cmd.append(self.config["ffmpeg"]["docker_image"])
        docker_cmd.extend(ffmpeg_args)

        return docker_cmd

    def _generate_ffmpeg_args(self, input_file: str, output_file: str,
                            additional_args: Optional[List[str]] = None) -> List[str]:
        """生成FFmpeg命令参数"""
        settings = self.config["ffmpeg_settings"]

        args = [
            "-i", input_file,
            "-c:v", settings["video_codec"],
            "-preset", settings["preset"],
            "-crf", str(settings["crf"]),
            "-c:a", settings["audio_codec"],
            "-b:v", settings["bitrate"],
        ]

        if settings["threads"] > 0:
            args.extend(["-threads", str(settings["threads"])])

        if additional_args:
            args.extend(additional_args)

        args.append(output_file)

        return args

    def run_ffmpeg(self, input_file: str, output_file: str,
                   additional_args: Optional[List[str]] = None,
                   use_docker: bool = True) -> bool:
        """运行FFmpeg命令"""
        self.logger.info(f"开始处理: {input_file} -> {output_file}")

        # 确保输入文件存在
        if not os.path.exists(input_file):
            self.logger.error(f"输入文件不存在: {input_file}")
            return False

        # 生成FFmpeg参数
        ffmpeg_args = self._generate_ffmpeg_args(input_file, output_file, additional_args)

        try:
            if use_docker:
                # 检查环境
                if not self._check_docker():
                    self.logger.error("Docker不可用")
                    return False

                if not self._check_nvidia_docker():
                    self.logger.error("NVIDIA Docker runtime不可用")
                    return False

                # 构建Docker命令
                docker_cmd = self._build_docker_command(ffmpeg_args)

                self.logger.info(f"执行Docker命令: {' '.join(docker_cmd)}")
                subprocess.run(docker_cmd, check=True)
            else:
                # 直接运行FFmpeg
                self.logger.info(f"执行FFmpeg命令: ffmpeg {' '.join(ffmpeg_args)}")
                subprocess.run(["ffmpeg"] + ffmpeg_args, check=True)

            self.logger.info(f"处理完成: {output_file}")
            return True

        except subprocess.CalledProcessError as e:
            self.logger.error(f"FFmpeg执行失败: {e}")
            return False
        except KeyboardInterrupt:
            self.logger.info("用户中断操作")
            return False

    def setup_environment(self):
        """设置环境"""
        self.logger.info("设置环境...")

        # 创建目录
        self._create_directories()

        # 检查Docker环境
        if not self._check_docker():
            self.logger.error("Docker环境不可用，请先安装Docker")
            return False

        # 检查NVIDIA Docker
        if not self._check_nvidia_docker():
            self.logger.warning("NVIDIA Docker runtime不可用，GPU加速可能无法使用")

        # 构建镜像
        try:
            # 检查镜像是否存在
            subprocess.run([
                "docker", "inspect", self.config["ffmpeg"]["docker_image"]
            ], check=True, capture_output=True)
            self.logger.info("FFmpeg镜像已存在")
        except subprocess.CalledProcessError:
            self.logger.info("构建FFmpeg镜像...")
            self._build_ffmpeg_docker_image()

        self.logger.info("环境设置完成")
        return True

    def interactive_mode(self):
        """交互模式"""
        print("=== FFmpeg GPU加速启动器 ===")
        print("1. 设置环境")
        print("2. 处理单个文件")
        print("3. 批量处理文件")
        print("4. 退出")

        while True:
            choice = input("\n请选择操作 (1-4): ").strip()

            if choice == "1":
                if self.setup_environment():
                    print("环境设置成功")
                else:
                    print("环境设置失败")

            elif choice == "2":
                input_file = input("输入文件路径: ").strip()
                output_file = input("输出文件路径: ").strip()
                if input_file and output_file:
                    self.run_ffmpeg(input_file, output_file)
                else:
                    print("文件路径不能为空")

            elif choice == "3":
                input_dir = input("输入目录: ").strip()
                output_dir = input("输出目录: ").strip()
                file_extension = input("文件扩展名 (如 mp4): ").strip()

                if input_dir and output_dir and file_extension:
                    self.batch_process(input_dir, output_dir, file_extension)
                else:
                    print("参数不能为空")

            elif choice == "4":
                print("退出")
                break

            else:
                print("无效选择")

    def batch_process(self, input_dir: str, output_dir: str,
                     file_extension: str = "mp4",
                     additional_args: Optional[List[str]] = None):
        """批量处理文件"""
        input_path = Path(input_dir)
        output_path = Path(output_dir)

        if not input_path.exists():
            self.logger.error(f"输入目录不存在: {input_dir}")
            return

        output_path.mkdir(parents=True, exist_ok=True)

        files = list(input_path.glob(f"*.{file_extension}"))
        if not files:
            self.logger.warning(f"在 {input_dir} 中未找到 {file_extension} 文件")
            return

        self.logger.info(f"找到 {len(files)} 个文件进行处理")

        for file in files:
            output_file = output_path / file.name
            self.run_ffmpeg(str(file), str(output_file), additional_args)

    def show_config(self):
        """显示当前配置"""
        print("当前配置:")
        print(json.dumps(self.config, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="FFmpeg GPU加速启动器")
    parser.add_argument("--config", "-c", default="ffmpeg_config.json",
                       help="配置文件路径")
    parser.add_argument("--setup", action="store_true",
                       help="设置环境")
    parser.add_argument("--input", "-i", help="输入文件路径")
    parser.add_argument("--output", "-o", help="输出文件路径")
    parser.add_argument("--batch", action="store_true",
                       help="批量处理模式")
    parser.add_argument("--input-dir", help="批量处理输入目录")
    parser.add_argument("--output-dir", help="批量处理输出目录")
    parser.add_argument("--extension", default="mp4",
                       help="批量处理文件扩展名")
    parser.add_argument("--interactive", action="store_true",
                       help="交互模式")
    parser.add_argument("--show-config", action="store_true",
                       help="显示配置")
    parser.add_argument("--no-docker", action="store_true",
                       help="不使用Docker")

    args = parser.parse_args()

    launcher = FfmpegGpuLauncher(args.config)

    if args.show_config:
        launcher.show_config()
        return

    if args.setup:
        launcher.setup_environment()
        return

    if args.interactive:
        launcher.interactive_mode()
        return

    if args.input and args.output:
        launcher.run_ffmpeg(args.input, args.output, use_docker=not args.no_docker)
        return

    if args.batch and args.input_dir and args.output_dir:
        launcher.batch_process(args.input_dir, args.output_dir,
                             args.extension, use_docker=not args.no_docker)
        return

    # 如果没有指定操作，进入交互模式
    print("未指定操作，进入交互模式...")
    launcher.interactive_mode()


if __name__ == "__main__":
    main()