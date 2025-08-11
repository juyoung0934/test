import google.generativeai as genai
import os
from dotenv import load_dotenv

# 발급받은 API 키 설정
genai.configure(api_key="API_KEY")

model = genai.GenerativeModel('gemini-pro')

original_text = "이 영화는 정말 재미있고 감동적이었어."

# 동의어 대체 기법으로 데이터 증강
prompt = f"다음 문장의 의미는 유지하면서 다른 단어를 사용해서 비슷한 문장 5개를 만들어줘: '{original_text}'"
response = model.generate_content(prompt)

print(response.text)