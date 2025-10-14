# 豆包API配置文件
# 请将以下配置替换为您的实际豆包API信息
import os

DOUBAO_CONFIG = {
    # API基础URL - 支持多个区域
    "base_urls": {
        "beijing": "https://ark.cn-beijing.volces.com/api/v3",
        "southeast": "https://ark.ap-southeast.bytepluses.com/api/v3"
    },
    "current_region": "southeast",  # 当前使用的区域

    # API密钥
    "api_key": os.environ.get("ARK_API_KEY", "d683903e-7a11-4973-b474-e4992c661001"), # sky-api 5e3b715c-955f-471c-95de-f120309aa191 doubao-api d683903e-7a11-4973-b474-e4992c661001

    # 基础URL (用于OpenAI SDK)
    "base_url": "https://ark.cn-beijing.volces.com/api/v3", # https://ark.cn-beijing.volces.com/api/v3 https://ark.ap-southeast.bytepluses.com/api/v3

    # 模型配置
    "models": {
        # 微调模型endpoint ID
        "finetuned_model": "ep-20241205145234-bn9z7",

        # 标准模型endpoint ID
        "standard_model": "ep-20250827101037-nblfp", # ep-m-20250820165654-6hxbp ep-20241205145234-bn9z7

        # 备用模型ID
        "backup_model": "doubao-pro-4k"
    },

    # 价格配置（每1M token的价格，单位：人民币元）
    "pricing": {
        "finetuned": {
            "input_price": 0.5,    # 输入价格 ¥0.5/1M tokens
            "output_price": 2.0   # 输出价格 ¥2.0/1M tokens
        },
        "standard": {
            "input_price": 0.25,   # 输入价格 ¥0.25/1M tokens
            "output_price": 1.0   # 输出价格 ¥1.0/1M tokens
        }
    },

    # 请求参数
    "request_params": {
        "max_tokens": 16000,
        "temperature": {
            "default": 0.75,
            "translation": 0.7,
            "min": 0.2,
            "step": 0.1
        },
        "thinking": {
            "enabled": False,
            "type": "disabled"  # 可选: "disabled", "enabled", "auto"
        },
        "max_retries": 3,
        "timeout": 30
    }
}

# 使用说明：
# 1. 登录火山引擎控制台获取API密钥
# 2. 创建模型推理端点获取endpoint ID
# 3. 根据实际使用情况调整价格配置
# 4. 根据需要调整请求参数