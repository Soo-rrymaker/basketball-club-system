#!/usr/bin/env python
"""
测试球员注册功能
"""

import requests
import json
import sys

# API基础URL
BASE_URL = "http://localhost:8000/api"

def test_player_registration():
    """测试球员注册"""
    print("=== 测试球员注册功能 ===")
    
    # 准备球员注册数据
    player_data = {
        "username": f"test_player_{sys.argv[1] if len(sys.argv) > 1 else '001'}",
        "password": "test123456",
        "email": "player@test.com",
        "role": "player"
    }
    
    print(f"注册数据: {json.dumps(player_data, indent=2, ensure_ascii=False)}")
    
    try:
        # 发送注册请求
        response = requests.post(f"{BASE_URL}/auth/register/", json=player_data)
        
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
        
        if response.status_code == 200:
            print("✅ 球员注册成功！")
            return True
        else:
            print("❌ 球员注册失败")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ 无法连接到服务器，请确保Django服务器正在运行")
        return False
    except Exception as e:
        print(f"❌ 发生错误: {str(e)}")
        return False

def test_coach_registration():
    """测试教练注册"""
    print("\n=== 测试教练注册功能 ===")
    
    # 准备教练注册数据
    coach_data = {
        "username": f"test_coach_{sys.argv[1] if len(sys.argv) > 1 else '001'}",
        "password": "test123456",
        "email": "coach@test.com",
        "role": "coach",
        "coach_name": "测试教练",
        "coach_phone": "13800138000",
        "coach_specialty": "投篮训练、战术指导",
        "coach_experience": 5
    }
    
    print(f"注册数据: {json.dumps(coach_data, indent=2, ensure_ascii=False)}")
    
    try:
        # 发送注册请求
        response = requests.post(f"{BASE_URL}/auth/register/", json=coach_data)
        
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
        
        if response.status_code == 200:
            print("✅ 教练注册成功！")
            return True
        else:
            print("❌ 教练注册失败")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ 无法连接到服务器，请确保Django服务器正在运行")
        return False
    except Exception as e:
        print(f"❌ 发生错误: {str(e)}")
        return False

def test_login():
    """测试登录功能"""
    print("\n=== 测试登录功能 ===")
    
    # 测试球员登录
    player_login_data = {
        "username": f"test_player_{sys.argv[1] if len(sys.argv) > 1 else '001'}",
        "password": "test123456"
    }
    
    print(f"球员登录数据: {json.dumps(player_login_data, indent=2, ensure_ascii=False)}")
    
    try:
        response = requests.post(f"{BASE_URL}/auth/login/", json=player_login_data)
        
        print(f"状态码: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"登录成功！")
            print(f"Token: {data.get('access', 'N/A')[:50]}...")
            print(f"用户ID: {data.get('user_id', 'N/A')}")
            print(f"用户名: {data.get('username', 'N/A')}")
            print(f"是否是教练: {data.get('is_coach', 'N/A')}")
            print(f"是否是管理员: {data.get('is_admin', 'N/A')}")
            return True
        else:
            print(f"登录失败: {response.json()}")
            return False
            
    except Exception as e:
        print(f"❌ 登录测试失败: {str(e)}")
        return False

def main():
    """主测试函数"""
    print("开始测试注册系统...")
    
    # 测试球员注册
    player_success = test_player_registration()
    
    # 测试教练注册
    coach_success = test_coach_registration()
    
    # 测试登录
    login_success = test_login()
    
    # 总结
    print("\n=== 测试总结 ===")
    print(f"球员注册: {'✅ 成功' if player_success else '❌ 失败'}")
    print(f"教练注册: {'✅ 成功' if coach_success else '❌ 失败'}")
    print(f"登录测试: {'✅ 成功' if login_success else '❌ 失败'}")
    
    if player_success and coach_success and login_success:
        print("\n🎉 所有测试通过！注册系统正常工作。")
        return 0
    else:
        print("\n⚠️ 部分测试失败，请检查系统。")
        return 1

if __name__ == "__main__":
    sys.exit(main())