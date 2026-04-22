import requests
import json

# 测试注册API
def test_register():
    url = "http://127.0.0.1:8000/api/auth/register/"
    
    # 测试数据
    test_data = {
        "username": "testuser_" + str(hash("test") % 10000),
        "password": "test123",
        "email": "test@example.com"
    }
    
    print("测试注册API...")
    print(f"请求URL: {url}")
    print(f"请求数据: {json.dumps(test_data, indent=2)}")
    
    try:
        response = requests.post(url, json=test_data)
        print(f"状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        
        if response.status_code == 200:
            print("✓ 注册成功！")
            return True
        else:
            print("✗ 注册失败")
            return False
            
    except Exception as e:
        print(f"✗ 请求异常: {e}")
        return False

# 测试登录API（验证注册的用户可以登录）
def test_login(username, password):
    url = "http://127.0.0.1:8000/api/auth/login/"
    
    login_data = {
        "username": username,
        "password": password
    }
    
    print(f"\n测试登录API（用户: {username}）...")
    
    try:
        response = requests.post(url, json=login_data)
        print(f"状态码: {response.status_code}")
        
        if response.status_code == 200:
            print("✓ 登录成功！")
            print(f"响应数据: {json.dumps(response.json(), indent=2)}")
            return True
        else:
            print("✗ 登录失败")
            return False
            
    except Exception as e:
        print(f"✗ 请求异常: {e}")
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("篮球俱乐部系统 - 注册功能测试")
    print("=" * 50)
    
    # 生成唯一的用户名
    import time
    username = f"testuser_{int(time.time()) % 10000}"
    password = "test123"
    email = f"test_{int(time.time()) % 10000}@example.com"
    
    # 测试注册
    test_data = {
        "username": username,
        "password": password,
        "email": email
    }
    
    url = "http://127.0.0.1:8000/api/auth/register/"
    
    print(f"测试注册用户: {username}")
    print(f"密码: {password}")
    print(f"邮箱: {email}")
    print("-" * 30)
    
    try:
        response = requests.post(url, json=test_data)
        print(f"注册响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            print("✓ 注册成功！")
            print(f"响应数据: {json.dumps(response.json(), indent=2)}")
            
            # 测试登录
            print("\n" + "-" * 30)
            print("测试新注册用户的登录功能...")
            test_login(username, password)
        else:
            print("✗ 注册失败")
            print(f"错误信息: {response.text}")
            
    except Exception as e:
        print(f"✗ 请求异常: {e}")
    
    print("\n" + "=" * 50)
    print("测试完成")
    print("=" * 50)