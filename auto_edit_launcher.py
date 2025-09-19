#!/usr/bin/env python3
"""
Auto Edit GPU加速启动器
支持Docker容器化GPU加速的auto_edit.py处理
"""

import json
import os
import subprocess
import argparse
import logging
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import tempfile
import shutil


class AutoEditGpuLauncher:
    def __init__(self, config_path: str = "auto_edit_config.json"):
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
                "container_name": "auto-edit-ffmpeg",
                "gpu_ids": "all",
                "cuda_version": "12.2"
            },
            "paths": {
                "images_dir": "./images",
                "audio_path": "./audio.mp3",
                "text_path": "./text.txt",
                "output_path": "./output.mp4",
                "temp_dir": "./temp",
                "logs_dir": "./logs"
            },
            "auto_edit_settings": {
                "save_intermediate": False,
                "disable_subtitles": False,
                "fast_export": False,
                "quality": "balanced",
                "subtitle_method": "adaptive",
                "log_level": "INFO"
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
                  "./images:/workspace/images",
                  "./audio:/workspace/audio",
                  "./text:/workspace/text",
                  "./temp:/workspace/temp",
                  "./logs:/workspace/logs"
                ]
            }
        }

    def _setup_logging(self) -> logging.Logger:
        """设置日志"""
        logs_dir = Path(self.config["paths"]["logs_dir"])
        logs_dir.mkdir(parents=True, exist_ok=True)

        log_level = self.config["auto_edit_settings"]["log_level"]
        logging.basicConfig(
            level=getattr(logging, log_level),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(logs_dir / "auto_edit_launcher.log"),
                logging.StreamHandler()
            ]
        )
        return logging.getLogger("AutoEditGpuLauncher")

    def _create_directories(self):
        """创建必要的目录"""
        paths = self.config["paths"]
        for path_key, path_value in paths.items():
            if path_key not in ["images_dir", "audio_path", "text_path", "output_path"]:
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
                result = subprocess.run(
                    ["docker", "info", "--format", "{{.Runtimes}}"],
                    check=True, capture_output=True, text=True
                )
                return "nvidia" in result.stdout
            except (subprocess.CalledProcessError, FileNotFoundError):
                self.logger.error("NVIDIA Docker runtime不可用")
                return False

    def _read_text_from_file(self, text_path: str) -> str:
        """从文件读取文本内容"""
        if text_path.endswith('.docx'):
            try:
                from docx import Document
                doc = Document(text_path)
                text = '\n'.join([paragraph.text for paragraph in doc.paragraphs])
                return text
            except ImportError:
                self.logger.error("需要安装 python-docx 库来读取 .docx 文件")
                return ""
            except Exception as e:
                self.logger.error(f"读取DOCX文件失败: {e}")
                return ""
        else:
            try:
                with open(text_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                self.logger.error(f"读取文本文件失败: {e}")
                return ""

    def _build_auto_edit_docker_image(self):
        """构建包含auto_edit.py的Docker镜像"""
        dockerfile_content = f"""
FROM nvidia/cuda:{self.config['ffmpeg']['cuda_version']}-devel-ubuntu22.04

RUN apt-get update && apt-get install -y \\
    python3 \\
    python3-pip \\
    ffmpeg \\
    libnvidia-encode-470 \\
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install opencv-python-headless numpy pillow python-docx

WORKDIR /workspace

# 设置环境变量
ENV NVIDIA_DRIVER_CAPABILITIES=compute,video,utility
ENV PYTHONPATH=/workspace

# 复制auto_edit.py和相关文件
COPY auto_edit.py /workspace/
COPY auto_video_editor/ /workspace/auto_video_editor/

# 添加运行用户
RUN useradd -m -u 1000 autoedituser
USER autoedituser

ENTRYPOINT ["python3", "auto_edit.py"]
"""

        dockerfile_path = Path("Dockerfile.auto_edit")
        with open(dockerfile_path, 'w') as f:
            f.write(dockerfile_content)

        self.logger.info("构建Auto Edit Docker镜像...")
        try:
            subprocess.run([
                "docker", "build",
                "-t", "auto-edit-gpu",
                "-f", str(dockerfile_path),
                "."
            ], check=True)
            self.logger.info("Auto Edit Docker镜像构建成功")
        finally:
            dockerfile_path.unlink()

    def _build_docker_command(self, images_dir: str, audio_path: str, text: str, output_path: str,
                             additional_args: List[str]) -> List[str]:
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
        # 映射输入输出路径
        images_host = str(Path(images_dir).parent)
        audio_host = str(Path(audio_path).parent)
        output_host = str(Path(output_path).parent)
        temp_host = str(Path(self.config["paths"]["temp_dir"]))
        logs_host = str(Path(self.config["paths"]["logs_dir"]))

        docker_cmd.extend([
            "-v", f"{images_host}:/workspace/images",
            "-v", f"{audio_host}:/workspace/audio",
            "-v", f"{output_host}:/workspace/output",
            "-v", f"{temp_host}:/workspace/temp",
            "-v", f"{logs_host}:/workspace/logs"
        ])

        # 容器名称
        container_name = self.config["ffmpeg"]["container_name"]
        if container_name:
            docker_cmd.extend(["--name", container_name])

        # 工作目录
        docker_cmd.extend(["-w", "/workspace"])

        # 环境变量
        docker_cmd.extend([
            "-e", f"FFMPEG_VIDEO_CODEC={self.config['ffmpeg_settings']['video_codec']}",
            "-e", f"FFMPEG_PRESET={self.config['ffmpeg_settings']['preset']}",
            "-e", f"FFMPEG_CRF={self.config['ffmpeg_settings']['crf']}",
            "-e", f"FFMPEG_AUDIO_CODEC={self.config['ffmpeg_settings']['audio_codec']}",
            "-e", f"FFMPEG_BITRATE={self.config['ffmpeg_settings']['bitrate']}"
        ])

        # 镜像和参数
        docker_cmd.append("auto-edit-gpu")

        # 映射路径到容器内路径
        images_container = f"/workspace/images/{Path(images_dir).name}"
        audio_container = f"/workspace/audio/{Path(audio_path).name}"
        output_container = f"/workspace/output/{Path(output_path).name}"

        # 构建auto_edit.py参数
        docker_cmd.extend([
            images_container,
            audio_container,
            text,
            "-o", output_container
        ])

        # 添加额外参数
        docker_cmd.extend(additional_args)

        return docker_cmd

    def run_auto_edit(self, images_dir: str = None, audio_path: str = None,
                      text_path: str = None, text_content: str = None,
                      output_path: str = None, use_docker: bool = True,
                      additional_args: List[str] = None) -> bool:
        """运行auto_edit.py"""
        # 从配置文件获取默认值
        config = self.config["paths"]
        images_dir = images_dir or config["images_dir"]
        audio_path = audio_path or config["audio_path"]
        output_path = output_path or config["output_path"]
        text_path = text_path or config["text_path"]

        self.logger.info(f"开始自动编辑视频...")
        self.logger.info(f"图片目录: {images_dir}")
        self.logger.info(f"音频文件: {audio_path}")
        self.logger.info(f"输出文件: {output_path}")

        # 检查输入文件
        if not os.path.exists(images_dir):
            self.logger.error(f"图片目录不存在: {images_dir}")
            return False

        if not os.path.exists(audio_path):
            self.logger.error(f"音频文件不存在: {audio_path}")
            return False

        # 获取文本内容
        if text_content:
            text = text_content
        elif os.path.exists(text_path):
            text = self._read_text_from_file(text_path)
            if not text:
                self.logger.error(f"无法读取文本内容: {text_path}")
                return False
        else:
            self.logger.error(f"文本路径不存在且没有直接文本内容: {text_path}")
            return False

        # 构建auto_edit.py参数
        auto_edit_args = []
        if additional_args:
            auto_edit_args.extend(additional_args)

        # 添加配置文件中的设置
        settings = self.config["auto_edit_settings"]
        if settings["save_intermediate"]:
            auto_edit_args.extend(["--save-intermediate"])
        if settings["disable_subtitles"]:
            auto_edit_args.extend(["--no-embedded-subtitles"])
        if settings["fast_export"]:
            auto_edit_args.extend(["--fast-export"])
        if settings["quality"] != "balanced":
            auto_edit_args.extend(["--quality", settings["quality"]])
        if settings["subtitle_method"] != "adaptive":
            auto_edit_args.extend(["--subtitle-method", settings["subtitle_method"]])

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
                docker_cmd = self._build_docker_command(
                    images_dir, audio_path, text, output_path, auto_edit_args
                )

                self.logger.info(f"执行Docker命令: {' '.join(docker_cmd)}")
                subprocess.run(docker_cmd, check=True)
            else:
                # 直接运行auto_edit.py
                cmd = ["python3", "auto_edit.py", images_dir, audio_path, text, "-o", output_path]
                cmd.extend(auto_edit_args)

                self.logger.info(f"执行auto_edit.py命令: {' '.join(cmd)}")
                subprocess.run(cmd, check=True)

            self.logger.info(f"视频编辑完成: {output_path}")
            return True

        except subprocess.CalledProcessError as e:
            self.logger.error(f"auto_edit.py执行失败: {e}")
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
                "docker", "inspect", "auto-edit-gpu"
            ], check=True, capture_output=True)
            self.logger.info("Auto Edit镜像已存在")
        except subprocess.CalledProcessError:
            self.logger.info("构建Auto Edit镜像...")
            self._build_auto_edit_docker_image()

        self.logger.info("环境设置完成")
        return True

    def update_config_paths(self, images_dir: str = None, audio_path: str = None,
                           text_path: str = None, output_path: str = None):
        """更新配置文件中的路径"""
        config = self.config

        if images_dir:
            config["paths"]["images_dir"] = images_dir
        if audio_path:
            config["paths"]["audio_path"] = audio_path
        if text_path:
            config["paths"]["text_path"] = text_path
        if output_path:
            config["paths"]["output_path"] = output_path

        # 保存配置
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)

        self.logger.info(f"配置已更新并保存到 {self.config_path}")

    def interactive_mode(self):
        """交互模式"""
        print("=== Auto Edit GPU加速启动器 ===")
        print("1. 设置环境")
        print("2. 更新路径配置")
        print("3. 使用配置文件中的路径运行")
        print("4. 指定新的路径运行")
        print("5. 显示当前配置")
        print("6. 退出")

        while True:
            choice = input("\n请选择操作 (1-6): ").strip()

            if choice == "1":
                if self.setup_environment():
                    print("环境设置成功")
                else:
                    print("环境设置失败")

            elif choice == "2":
                images_dir = input(f"图片目录 [{self.config['paths']['images_dir']}]: ").strip()
                audio_path = input(f"音频文件 [{self.config['paths']['audio_path']}]: ").strip()
                text_path = input(f"文本文件 [{self.config['paths']['text_path']}]: ").strip()
                output_path = input(f"输出文件 [{self.config['paths']['output_path']}]: ").strip()

                self.update_config_paths(
                    images_dir or None,
                    audio_path or None,
                    text_path or None,
                    output_path or None
                )

            elif choice == "3":
                self.run_auto_edit()

            elif choice == "4":
                images_dir = input("图片目录: ").strip()
                audio_path = input("音频文件: ").strip()
                text_path = input("文本文件: ").strip()
                output_path = input("输出文件: ").strip()

                if images_dir and audio_path and text_path and output_path:
                    self.run_auto_edit(images_dir, audio_path, text_path, output_path)
                else:
                    print("所有路径都不能为空")

            elif choice == "5":
                print("\n当前配置:")
                print(json.dumps(self.config, indent=2, ensure_ascii=False))

            elif choice == "6":
                print("退出")
                break

            else:
                print("无效选择")

    def show_config(self):
        """显示当前配置"""
        print("当前配置:")
        print(json.dumps(self.config, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="Auto Edit GPU加速启动器")
    parser.add_argument("--config", "-c", default="auto_edit_config.json",
                       help="配置文件路径")
    parser.add_argument("--setup", action="store_true",
                       help="设置环境")
    parser.add_argument("--images-dir", help="图片目录路径")
    parser.add_argument("--audio-path", help="音频文件路径")
    parser.add_argument("--text-path", help="文本文件路径")
    parser.add_argument("--text", help="直接输入文本内容")
    parser.add_argument("--output", "-o", help="输出文件路径")
    parser.add_argument("--update-config", action="store_true",
                       help="更新配置文件中的路径")
    parser.add_argument("--interactive", action="store_true",
                       help="交互模式")
    parser.add_argument("--show-config", action="store_true",
                       help="显示配置")
    parser.add_argument("--no-docker", action="store_true",
                       help="不使用Docker")
    parser.add_argument("--save-intermediate", action="store_true",
                       help="保存中间文件")
    parser.add_argument("--no-embedded-subtitles", action="store_true",
                       help="不在视频中嵌入字幕")
    parser.add_argument("--fast-export", action="store_true",
                       help="启用快速导出模式")
    parser.add_argument("--quality", choices=['fast', 'balanced', 'quality'],
                       help="导出质量预设")
    parser.add_argument("--subtitle-method", choices=['proportional', 'equal', 'adaptive'],
                       help="字幕生成方法")

    args = parser.parse_args()

    launcher = AutoEditGpuLauncher(args.config)

    if args.show_config:
        launcher.show_config()
        return

    if args.setup:
        launcher.setup_environment()
        return

    if args.update_config:
        launcher.update_config_paths(
            args.images_dir, args.audio_path, args.text_path, args.output
        )
        return

    if args.interactive:
        launcher.interactive_mode()
        return

    # 如果指定了参数，运行auto_edit
    if args.images_dir and args.audio_path and (args.text_path or args.text) and args.output:
        additional_args = []
        if args.save_intermediate:
            additional_args.append("--save-intermediate")
        if args.no_embedded_subtitles:
            additional_args.append("--no-embedded-subtitles")
        if args.fast_export:
            additional_args.append("--fast-export")
        if args.quality:
            additional_args.extend(["--quality", args.quality])
        if args.subtitle_method:
            additional_args.extend(["--subtitle-method", args.subtitle_method])

        launcher.run_auto_edit(
            args.images_dir, args.audio_path, args.text_path, args.text, args.output,
            use_docker=not args.no_docker, additional_args=additional_args
        )
        return

    # 如果没有指定操作，进入交互模式
    print("未指定操作，进入交互模式...")
    launcher.interactive_mode()


if __name__ == "__main__":
    main()