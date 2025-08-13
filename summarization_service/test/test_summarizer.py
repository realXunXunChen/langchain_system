import requests
import json
import sys

# Configure stdout to use UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

url = "http://localhost:8001/summarize"

headers = {
    'Content-Type': 'application/json'
}

# Long text for summarization
long_text = """
人工智能（Artificial Intelligence，AI）是计算机科学的一个分支，它企图了解智能的实质，
并生产出一种新的能以人类智能相似的方式做出反应的智能机器。该领域的研究包括机器人、
语言识别、图像识别、自然语言处理和专家系统等。人工智能从诞生以来，理论和技术日益成熟，
应用领域也不断扩大，可以设想，未来人工智能带来的科技产品，将会是人类智慧的"容器"。

人工智能是对人的意识、思维的信息过程的模拟。人工智能不是人的智能，但能像人那样思考，
也可能超过人的智能。人工智能是一门极富挑战性的科学，从事这项工作的人必须懂得计算机
知识、心理学和哲学。人工智能是包括十分广泛的科学，它由不同的领域组成，如机器学习、
计算机视觉等。总的来说，人工智能研究的一个主要目标是使机器能够胜任一些通常需要人类
智能才能完成的复杂工作。

人工智能的发展历程可以分为几个阶段。1956年，约翰·麦卡锡等人在美国达特茅斯学院
召开了人工智能研讨会，标志着人工智能学科的诞生。在20世纪60年代，人工智能研究主要
集中在符号推理和问题求解上。到了20世纪80年代，专家系统成为人工智能研究的热点。
21世纪以来，随着大数据、云计算和深度学习等技术的发展，人工智能进入了快速发展期。

目前，人工智能已经在多个领域得到了广泛应用。在医疗领域，人工智能可以帮助医生进行
疾病诊断和药物研发；在交通领域，人工智能可以实现自动驾驶和智能交通管理；在金融领域，
人工智能可以进行风险评估和智能投顾；在教育领域，人工智能可以实现个性化教学和智能辅导。
"""

data = {
    "text": long_text,
    "model_alias": "ms-qwen-coder"
}

try:
    print("Sending summarization request...")
    response = requests.post(url, headers=headers, data=json.dumps(data))
    response.raise_for_status()  # Raise an exception for bad status codes
    
    print("--- SUCCESS ---")
    result = response.json()
    print("Summary:", result["summary"])

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- FAILED ---")
    print(f"An error occurred: {e}")