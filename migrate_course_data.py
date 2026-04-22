#!/usr/bin/env python
"""
手动迁移课程数据脚本
将课程中的教练姓名迁移为外键关联
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

django.setup()

from core.models import Course, Coach

def migrate_course_data():
    print("=== 开始迁移课程数据 ===")
    
    # 获取所有课程
    courses = Course.objects.all()
    print(f"找到 {courses.count()} 个课程")
    
    for course in courses:
        # 尝试根据教练姓名找到对应的教练
        coach_name = course.coach  # 这是旧的CharField值
        
        if coach_name:
            print(f"处理课程: {course.name}, 教练姓名: {coach_name}")
            
            # 查找匹配的教练
            try:
                # 尝试精确匹配
                coach = Coach.objects.get(name=coach_name)
                print(f"  找到匹配的教练: {coach.name} (ID: {coach.id})")
                
                # 设置外键关联
                course.coach_fk = coach
                course.save()
                print(f"  成功迁移: {course.name} -> 教练 {coach.name}")
                
            except Coach.DoesNotExist:
                print(f"  警告: 未找到教练 '{coach_name}'，创建新教练记录")
                
                # 创建新的教练记录
                coach = Coach.objects.create(
                    name=coach_name,
                    role='assistant',  # 默认角色
                    status='active'
                )
                
                # 设置外键关联
                course.coach_fk = coach
                course.save()
                print(f"  创建新教练并关联: {coach.name} (ID: {coach.id})")
                
            except Coach.MultipleObjectsReturned:
                print(f"  警告: 找到多个名为 '{coach_name}' 的教练，使用第一个")
                coach = Coach.objects.filter(name=coach_name).first()
                
                # 设置外键关联
                course.coach_fk = coach
                course.save()
                print(f"  使用第一个教练: {coach.name} (ID: {coach.id})")
        else:
            print(f"课程 '{course.name}' 没有教练信息，跳过")
    
    print("=== 迁移完成 ===")
    
    # 验证迁移结果
    print("\n=== 验证迁移结果 ===")
    for course in Course.objects.all():
        if course.coach_fk:
            print(f"课程: {course.name}, 教练: {course.coach_fk.name} (ID: {course.coach_fk.id})")
        else:
            print(f"课程: {course.name}, 教练: 无")

if __name__ == '__main__':
    migrate_course_data()
