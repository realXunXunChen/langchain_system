# tts_service/test_tts.py - 修正版

import requests
import json
import os

url = "http://localhost:8011/synthesize"

headers = {
    'Content-Type': 'application/json'
}

# 修正了键名以匹配 FastAPI 的 Pydantic 模型
# 并且修正了中文乱码问题
data = {
    "text": "你好，这是一个测试语音合成。",
    "text_lang": "zh",                 # 从 text_language 改为 text_lang
    "ref_audio_path": "G:/Application/GPT-SoVITS/GPT-SoVITS-v4-20250422fix/output/character/kisaki/Kisaki_1.wav", # 从 refer_wav_path 改为 ref_audio_path
    "prompt_text": "你好，这是一个参考音频。",
    "prompt_lang": "zh"                # 从 prompt_language 改为 prompt_lang
}

# 确保你的 Python 脚本文件是以 UTF-8 格式保存的！

try:
    print("Sending TTS synthesis request...")
    # 使用 json=data 参数，requests 库会自动处理 json.dumps 和 headers
    response = requests.post(url, json=data, stream=True) 
    response.raise_for_status()

    output_audio_path = "./output_audio.wav"
    with open(output_audio_path, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    print("--- SUCCESS ---")
    print(f"Audio synthesized and saved to {output_audio_path}")

except requests.exceptions.RequestException as e:
    # 改进了错误打印，以显示更详细的 FastAPI 错误信息
    print(f"--- HTTP ERROR ---")
    print(f"An HTTP request error occurred: {e}")
    if e.response is not None:
        print(f"Status Code: {e.response.status_code}")
        try:
            print(f"Error Detail: {e.response.json()}") 
        except json.JSONDecodeError:
            print(f"Response Body: {e.response.text}")
except Exception as e:
    print(f"--- FAILED ---")
    print(f"An unexpected error occurred: {e}")