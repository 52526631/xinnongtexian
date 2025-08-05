import datetime

import requests

DEEPSEEK_API_KEY = "sk-a33536aee2f6469ba907709cac34f68d"  # 替换成你的 API Key
API_URL = "https://api.deepseek.com/v1/chat/completions"

# 初始化对话历史（包含 system 角色）
conversation_history = [
    {"role": "system", "content": "You are a helpful assistant."}
]


def chat_with_deepseek(user_input):
    global conversation_history

    # 添加用户新消息到历史
    conversation_history.append({"role": "user", "content": user_input})
    if len(conversation_history) > 10:
        conversation_history=conversation_history[-10:]
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    data = {
        "model": "deepseek-chat",
         "messages": [
        {
            "role": "system",
            "content": "你是一个专业的AI助手，回答需满足以下要求：\n"
                      "1. 用中文回复\n"
                      "2. 回答贴心一点\n"
                      "3. 避免无关内容\n"
                      "4. 回答尽量与饮品相关，如果用户问的问题和饮品无关可以推荐一些，\n"
                      "5. 回答字数不要太多\n"
                    f"6.{conversation_history}\n"
                        f"7. 现在是{datetime.datetime.now().strftime('%Y%m%d%H%M%S')},这个时间了，如果有人问你你就回答这个，不许回答无法获取时间，但不需要每次都说时间，有人问相关的你再说"

        },
        {"role": "user", "content": user_input}
    ],
        "temperature": 0.7,
        "max_tokens": 8192,
    }

    response = requests.post(API_URL, headers=headers, json=data)

    if response.status_code == 200:
        ai_response = response.json()["choices"][0]["message"]["content"]
        # 添加 AI 回复到历史
        conversation_history.append({"role": "assistant", "content": ai_response})
        return ai_response
    else:
        return f"Error: {response.status_code} - {response.text}"

