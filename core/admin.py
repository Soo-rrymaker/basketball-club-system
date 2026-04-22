from django.contrib import admin
from .models import *

# 然后注册所有模型
@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'phone', 'level', 'points', 'status']
    search_fields = ['phone', 'user__username']

@admin.register(MemberCard)
class MemberCardAdmin(admin.ModelAdmin):
    list_display = ['id', 'member', 'card_type', 'remaining_times', 'expire_date', 'status']

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'coach', 'type', 'price', 'status']

@admin.register(CourseSchedule)
class CourseScheduleAdmin(admin.ModelAdmin):
    list_display = ['id', 'course', 'start_time', 'venue', 'enrolled', 'status']

@admin.register(CourseBooking)
class CourseBookingAdmin(admin.ModelAdmin):
    list_display = ['id', 'member', 'schedule', 'status']

@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'type', 'price_per_hour', 'status']

@admin.register(VenueBooking)
class VenueBookingAdmin(admin.ModelAdmin):
    list_display = ['id', 'member', 'venue', 'start_time', 'end_time', 'status']
    list_filter = ['status']

@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'type', 'start_date', 'status']

@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ['id', 'event', 'team_name', 'captain', 'status']

@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ['id', 'event', 'team_a', 'team_b', 'match_time', 'status']

@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'team', 'jersey_number', 'position']

@admin.register(PlayerStat)
class PlayerStatAdmin(admin.ModelAdmin):
    list_display = ['id', 'player', 'match', 'points', 'rebounds', 'assists']

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['id', 'member', 'amount', 'type', 'status', 'created_at']

@admin.register(Coach)
class CoachAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'role', 'phone', 'status']


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'coach']

@admin.register(VideoAnalysis)
class VideoAnalysisAdmin(admin.ModelAdmin):
    list_display = ['id', 'match', 'created_by', 'original_filename', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['original_filename', 'match__event__name']
    readonly_fields = ['video_file', 'file_size', 'duration', 'resolution', 'detection_results', 'completed_at']
    fieldsets = (
        ('基本信息', {
            'fields': ('match', 'created_by', 'original_filename', 'status')
        }),
        ('文件信息', {
            'fields': ('video_file', 'file_size', 'duration', 'resolution')
        }),
        ('分析结果', {
            'fields': ('detection_results', 'completed_at'),
            'classes': ('collapse',)
        }),
    )
