#!/usr/bin/env python
"""
测试管理员登录功能
"""

import requests
import json

# API基础URL
BASE_URL = "http://localhost:8000/api"

def test_admin_login():
    """测试管理员登录"""
    print("=== 测试管理员登录功能 ===")
    
    # 测试管理员登录
    admin_login_data = {
        "username": "admin",
        "password": "admin123"  # 假设密码是admin123，可能需要根据实际情况调整
    }
    
    print(f"管理员登录数据: {json.dumps(admin_login_data, indent=2, ensure_ascii=False)}")
    
    try:
        response = requests.post(f"{BASE_URL}/auth/login/", json=admin_login_data)
        
        print(f"状态码: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ 管理员登录成功！")
            print(f"Token: {data.get('access', 'N/A')[:50]}...")
            print(f"用户ID: {data.get('user_id', 'N/A')}")
            print(f"用户名: {data.get('username', 'N/A')}")
            print(f"是否是教练: {data.get('is_coach', 'N/A')}")
            print(f"是否是管理员: {data.get('is_admin', 'N/A')}")
            
            # 验证是否是管理员
            if data.get('is_admin') == True:
                print("✅ 用户被正确识别为管理员")
                return True
            else:
                print("❌ 用户未被识别为管理员")
                return False
        else:
            print(f"❌ 管理员登录失败: {response.json()}")
            return False
            
    except Exception as e:
        print(f"❌ 管理员登录测试失败: {str(e)}")
        return False

def test_admin_user_creation():
    """测试管理员用户创建（通过Django管理后台）"""
    print("\n=== 测试管理员用户创建 ===")
    
    # 注意：管理员通常不是通过公开注册创建的
    # 这里只是说明管理员创建流程
    print("管理员用户通常通过以下方式创建：")
    print("1. 使用Django管理后台创建")
    print("2. 使用命令行: python manage.py createsuperuser")
    print("3. 通过代码设置 is_staff=True 和 is_superuser=True")
    
    # 检查现有管理员用户
    try:
        import subprocess
        result = subprocess.run(
            ['python', 'manage.py', 'shell', '-c', 
             'from django.contrib.auth.models import User; '
             'admins = User.objects.filter(is_staff=True); '
             'print(f"系统中有 {admins.count()} 个管理员用户"); '
             'for admin in admins: print(f"  - {admin.username}")'],
            capture_output=True,
            text=True,
            cwd='c:\\Users\\KYRIE\\Desktop\\basketball-club-system'
        )
        print(result.stdout)
    except Exception as e:
        print(f"检查管理员用户时出错: {str(e)}")
    
    return True

def main():
    """主测试函数"""
    print("开始测试管理员登录系统...")
    
    # 测试管理员登录
    admin_login_success = test_admin_login()
    
    # 测试管理员用户创建说明
    admin_creation_info = test_admin_user_creation()
    
    # 总结
    print("\n=== 测试总结 ===")
    print(f"管理员登录: {'✅ 成功' if admin_login_success else '❌ 失败'}")
    print(f"管理员创建说明: {'✅ 完成' if admin_creation_info else '❌ 失败'}")
    
    if admin_login_success:
        print("\n🎉 管理员登录测试通过！")
        return 0
    else:
        print("\n⚠️ 管理员登录测试失败，可能需要检查管理员密码或用户权限。")
        return 1

if __name__ == "__main__":
    import sys
    sys.exit(main())