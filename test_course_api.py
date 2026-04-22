#!/usr/bin/env python
"""
测试课程API
"""

import os
import sys
import django
import requests
import json

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

django.setup()

from django.contrib.auth.models import User

def test_course_api():
    print("=== 测试课程API ===")
    
    # 1. 登录获取token
    print("1. 登录获取token...")
    login_url = "http://127.0.0.1:8000/api/auth/login/"
    login_data = {
        "username": "admin",
        "password": "admin123"
    }
    
    try:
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
            
            if response.status_code == 200:
                courses_data = response.json()
                print(f"   成功获取课程数据，数量: {courses_data.get('count', 0)}")
                for course in courses_data.get('results', []):
                    print(f"   课程: {course.get('name')}, 教练: {course.get('coach')}, 教练外键: {course.get('coach_fk')}, 教练姓名: {course.get('coach_name')}")
            else:
                print(f"   获取课程失败: {response.status_code}, {response.text}")
            
            # 3. 测试按教练过滤课程
            print("\n3. 测试按教练过滤课程...")
            # 先获取教练姓名
            from core.models import Coach
            coaches = Coach.objects.all()
            for coach in coaches:
                print(f"   测试教练: {coach.name}")
                courses_url = f"http://127.0.0.1:8000/api/courses/?coach={coach.name}"
                response = requests.get(courses_url, headers=headers)
                
                if response.status_code == 200:
                    courses_data = response.json()
                    count = courses_data.get('count', 0)
                    print(f"   找到 {count} 个课程")
                    for course in courses_data.get('results', []):
                        print(f"     - {course.get('name')}")
                else:
                    print(f"   过滤失败: {response.status_code}, {response.text}")
            
        else:
            print(f"   登录失败: {response.status_code}, {response.text}")
            
    except Exception as e:
        print(f"   测试过程中出错: {str(e)}")
    
    print("\n=== 测试完成 ===")

if __name__ == '__main__':
    test_course_api()