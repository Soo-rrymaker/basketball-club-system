#!/usr/bin/env python
"""
直接测试API
"""

import requests
import json

# 1. 登录获取token
print("1. 登录获取token...")
login_url = "http://127.0.0.1:8000/api/auth/login/"
login_data = {
    "username": "admin",
    "password": "admin123"
}

response = requests.post(login_url, json=login_data)
if response.status_code == 200:
    token_data = response.json()
    access_token = token_data.get('access')
    print(f"   登录成功，token: {access_token[:20]}...")
    
    # 2. 测试获取所有课程
    print("\n2. 测试获取所有课程...")
    headers = {"Authorization": f"Bearer {access_token}"}
    courses_url = "http://127.0.0.1:8000/api/courses/"
    response = requests.get(courses_url, headers=headers)
    
    print(f"   状态码: {response.status_code}")
    print(f"   响应内容: {response.text[:500]}...")
    
    if response.status_code == 200:
        try:
            courses_data = response.json()
            print(f"   解析成功，完整响应:")
            print(json.dumps(courses_data, indent=2, ensure_ascii=False))
        except:
            print("   无法解析JSON响应")
    
    # 3. 测试按教练过滤
    print("\n3. 测试按教练'波波维奇'过滤...")
    courses_url = "http://127.0.0.1:8000/api/courses/?coach=波波维奇"
    response = requests.get(courses_url, headers=headers)
    
    print(f"   状态码: {response.status_code}")
    print(f"   响应内容: {response.text[:500]}...")
    
else:
    print(f"   登录失败: {response.status_code}, {response.text}")