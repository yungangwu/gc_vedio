#!/usr/bin/env python3
"""
基于音频生成字幕的工具
使用Whisper从音频文件生成准确的字幕文件
"""

import os
import sys
from pathlib import Path
import subprocess

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

def generate_subtitles_from_audio(audio_file: str, output_srt: str = None, model_size: str = "small") -> str:
    """
    使用Whisper从音频文件生成字幕
    
    Args:
        audio_file: 音频文件路径
        output_srt: 输出SRt文件路径（可选）
        model_size: Whisper模型大小 ("tiny", "base", "small", "medium", "large")
    
    Returns:
        生成的SRt文件路径
    """
    try:
        # 检查音频文件是否存在
        if not os.path.exists(audio_file):
            raise FileNotFoundError(f"音频文件不存在: {audio_file}")
        
        # 导入Whisper
        try:
            import whisper
        except ImportError:
            raise ImportError("请安装Whisper: pip install openai-whisper")
        
        # 设置输出文件路径
        if output_srt is None:
            output_srt = audio_file.rsplit('.', 1)[0] + '.srt'
        
        print(f"正在使用Whisper({model_size}模型)从音频生成字幕...")
        print(f"音频文件: {audio_file}")
        print(f"输出字幕: {output_srt}")
        
        # 加载Whisper模型
        print(f"正在加载Whisper {model_size}模型...")
        model = whisper.load_model(model_size)
        
        # 使用Whisper进行语音识别
        print("开始进行语音识别...")
        result = model.transcribe(
            audio_file,
            language="zh",
            word_timestamps=True,
            condition_on_previous_text=True,
            fp16=False
        )
        
        # 创建SRt字幕内容
        srt_content = []
        
        # 处理识别结果中的每个段落
        for i, segment in enumerate(result["segments"]):
            start_time = segment["start"]
            end_time = segment["end"]
            text = segment["text"].strip()
            
            # 如果文本为空，跳过
            if not text:
                continue
            
            # 将时间转换为SRt格式 (HH:MM:SS,mmm)
            def format_time(seconds):
                hours = int(seconds // 3600)
                minutes = int((seconds % 3600) // 60)
                secs = int(seconds % 60)
                millis = int((seconds - int(seconds)) * 1000)
                return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
            
            start_time_str = format_time(start_time)
            end_time_str = format_time(end_time)
            
            # 创建SRt条目
            srt_entry = f"{len(srt_content) + 1}\n{start_time_str} --> {end_time_str}\n{text}\n"
            srt_content.append(srt_entry)
        
        # 如果没有生成任何字幕，返回失败
        if not srt_content:
            raise Exception("未能生成任何字幕")
        
        # 写入SRt文件
        with open(output_srt, 'w', encoding='utf-8') as f:
            f.write('\n'.join(srt_content))
        
        print(f"字幕生成完成，保存到: {output_srt}")
        return output_srt
        
    except Exception as e:
        print(f"生成字幕失败: {str(e)}")
        raise

def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法: python generate_subtitles.py <音频文件路径> [输出字幕路径] [模型大小]")
        print("示例: python generate_subtitles.py audio.mp3")
        print("示例: python generate_subtitles.py audio.mp3 subtitles.srt")
        print("示例: python generate_subtitles.py audio.mp3 subtitles.srt medium")
        return
    
    audio_file = sys.argv[1]
    output_srt = sys.argv[2] if len(sys.argv) > 2 else None
    model_size = sys.argv[3] if len(sys.argv) > 3 else "small"
    
    try:
        generate_subtitles_from_audio(audio_file, output_srt, model_size)
        print("字幕生成成功!")
    except Exception as e:
        print(f"字幕生成失败: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()