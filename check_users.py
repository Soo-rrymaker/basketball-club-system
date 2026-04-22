#!/usr/bin/env python
"""
检查用户和教练
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

django.setup()

from django.contrib.auth.models import User
from core.models import Coach, Course

print('=== 用户列表 ===')
for user in User.objects.all():
    print(f'ID: {user.id}, 用户名: {user.username}, 邮箱: {user.email}')

print('\n=== 教练列表 ===')
for coach in Coach.objects.all():
    print(f'ID: {coach.id}, 姓名: {coach.name}, 角色: {coach.role}, 状态: {coach.status}')

print('\n=== 课程列表 ===')
for course in Course.objects.all():
    print(f'ID: {course.id}, 名称: {course.name}, 教练(旧): {course.coach}, 教练外键: {course.coach_fk.name if course.coach_fk else "无"}')