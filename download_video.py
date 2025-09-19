import os
import sys
import time
import random
from pathlib import Path
from datetime import datetime
from docx import Document
import yt_dlp

def get_current_time():
    """获取当前时间的格式化字符串"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def log_message(message, level="INFO"):
    """打印带时间戳的日志"""
    print(f"[{get_current_time()}] [{level}] {message}")

def sanitize_filename(filename, max_length=100):
    """清理文件名，移除特殊字符并限制长度"""
    import re
    # 移除或替换特殊字符
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)  # 移除Windows不允许的字符
    filename = re.sub(r'[^\w\s\-_\.]', '', filename)  # 只保留字母、数字、空格、连字符、下划线和点
    filename = re.sub(r'\s+', ' ', filename)  # 将多个空格替换为单个空格
    filename = filename.strip()  # 移除首尾空格

    # 限制长度
    if len(filename) > max_length:
        filename = filename[:max_length].strip()

    return filename

def read_youtube_links():
    """从桌面剪辑文件夹中的youtube.docx读取视频链接"""
    try:
        #获取桌面剪辑文件夹路径
        clips_folder = "/mnt/c/Users/Administrator/Desktop/"
        docx_path = os.path.join(clips_folder, "youtube.docx")
        if not os.path.exists(docx_path):
            log_message(f"文件不存在: {docx_path}", "ERROR")
            return None

        # 读取文档
        doc = Document(docx_path)
        links = []

        # 从每个段落中提取链接
        for para in doc.paragraphs:
            text = para.text.strip()
            if "youtube.com" in text or "youtu.be" in text:
                links.append(text)
        log_message(f"从文档中读取到 {len(links)} 个链接")
        return links

    except Exception as e:
        log_message(f"读取链接失败: {e}", "ERROR")
        return None


def download_videos(links):
    """下载YouTube视频"""
    if not links:
        log_message("没有找到要下载的链接", "WARNING")
        return

    # 创建下载目录在剪辑文件夹中
    output_dir = "/mnt/c/Users/Administrator/Desktop/Youtube_download"
    os.makedirs(output_dir,exist_ok=True)

    # 在WSL环境中，暂时禁用cookies功能以避免兼容性问题
    # yt-dlp的cookiesfrombrowser在WSL中无法正确访问Windows Chrome cookies
    log_message("在WSL环境中禁用cookies功能，将直接下载公开视频", "INFO")

    # 检测代理是否可用
    proxy_config = {}
    proxy_url = 'http://127.0.0.1:7897'
    try:
        import requests
        # 测试代理连接
        response = requests.get('https://www.google.com',
                              proxies={'http': proxy_url, 'https': proxy_url},
                              timeout=5)
        if response.status_code == 200:
            proxy_config['proxy'] = proxy_url
            log_message(f"代理连接成功: {proxy_url}")
        else:
            log_message("代理连接失败，将不使用代理", "WARNING")
    except Exception as e:
        log_message(f"代理检测失败: {e}，将不使用代理", "WARNING")

    # 如果需要cookies，可以手动导出cookies文件：
    # 1. 在Windows Chrome中安装"Get cookies.txt"扩展
    # 2. 访问YouTube并导出cookies.txt文件
    # 3. 将cookies.txt放在项目目录下
    # 4. 取消注释下面的代码：
    # cookies_file = "./cookies.txt"
    # if os.path.exists(cookies_file):
    #     ydl_opts['cookiefile'] = cookies_file
    #     log_message("使用cookies.txt文件进行下载")

    # yt-dlp配置
    ydl_opts = {
        'format': 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best[height<=480]',  # 优先音频格式，避免视频签名问题
        'paths': {'home': output_dir},
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }, {
            'key': 'FFmpegThumbnailsConvertor',
            'format': 'jpg'
        }],
        'writethumbnail': True,  # 下载缩略图
        'outtmpl': {
            'default': '%(uploader)s - %(title).60s.%(ext)s',  # 使用上传者和限制长度的标题
            'thumbnail': '%(uploader)s - %(title).60s.%(ext)s'  # 缩略图文件名格式
        },
        # 'proxy': 'http://127.0.0.1:7890',  # 暂时禁用代理，如果代理不可用会导致连接失败
        'verbose': True,
        'no_warnings': False,
        'extract_flat': False,
        # 添加YouTube特定选项以处理签名问题
        'extractor_args': {
            'youtube': {
                'skip': ['dash', 'hls'],  # 跳过可能有签名问题的格式
                'player_skip': ['configs'],
            }
        },
        # 添加重试和错误处理选项
        'retries': 10,
        'fragment_retries': 10,
        'file_access_retries': 5,
        'retry_sleep': True,
        'sleep_interval': 3,
        'max_sleep_interval': 7,
        'sleep_interval_requests': 1,
        # 添加网络相关选项
        'socket_timeout': 30,
        'http_chunk_size': 10485760,  # 10MB
        'buffersize': 1024,
        # 添加地理位置绕过
        'geo_bypass': True,
        'geo_bypass_country': 'US',
        # 添加请求头
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate',
            'Origin': 'https://www.youtube.com',
            'Referer': 'https://www.youtube.com/',
            'Connection': 'keep-alive'
        }
    }

    # 合并代理配置
    ydl_opts.update(proxy_config)

    total = len(links)
    success = 0

    for i, url in enumerate(links, 1):
        try:
            # 添加随机延时，避免被限制
            delay = random.uniform(2, 5)
            log_message(f"等待 {delay:.1f} 秒后开始下载...")
            time.sleep(delay)

            log_message(f"正在处理第 {i}/{total} 个视频...")

            # 尝试主要下载方法
            download_success = False
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                error_code = ydl.download([url])
                if error_code == 0:
                    success += 1
                    download_success = True
                    log_message(f"视频下载成功: {url}")

            # 如果主要方法失败，尝试备用方法
            if not download_success:
                log_message(f"主要下载方法失败，尝试备用方法...", "WARNING")
                backup_opts = ydl_opts.copy()
                backup_opts['format'] = 'worst'  # 使用最低质量格式
                backup_opts['extractor_args'] = {}  # 移除提取器限制
                # 使用更简单的文件名模板
                backup_opts['outtmpl'] = {
                    'default': '%(id)s.%(ext)s',  # 使用视频ID作为文件名
                    'thumbnail': '%(id)s.%(ext)s'
                }

                with yt_dlp.YoutubeDL(backup_opts) as ydl:
                    error_code = ydl.download([url])
                    if error_code == 0:
                        success += 1
                        log_message(f"备用方法下载成功: {url}")
                    else:
                        log_message(f"视频下载失败: {url}", "ERROR")

        except Exception as e:
            log_message(f"下载失败: {str(e)}", "ERROR")
            log_message(f"跳过视频: {url}", "WARNING")

    log_message(f"下载完成! 成功: {success}/{total}")

def main():
    """主函数"""
    try:
        log_message("开始运行YouTube下载程序")

        # 读取链接
        links = read_youtube_links()
        if links:
            log_message(f"成功读取 {len(links)} 个链接")
            # 下载视频
            download_videos(links)
        else:
            log_message("未能读取到任何链接", "ERROR")

    except KeyboardInterrupt:
        log_message("用户中断下载", "WARNING")
        sys.exit(1)
    except Exception as e:
        log_message(f"程序执行出错: {str(e)}", "ERROR")
        sys.exit(1)

if __name__ == "__main__":
    main()