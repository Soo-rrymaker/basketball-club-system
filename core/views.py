from django.shortcuts import render
from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.utils._os import safe_join

# Create your views here.
import os
import mimetypes
import re
import threading
from pathlib import Path

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth.models import User
from django.db.models import Sum, Count, Avg
from .models import *
from .serializers import *
from .tasks import process_video_async, process_video_clip_async

# ==================== 统一响应函数 ====================
def success_response(data=None, message='success'):
    return Response({
        'code': 200,
        'message': message,
        'data': data
    })

def error_response(message='error', code=400):
    return Response({
        'code': code,
        'message': message,
        'data': None
    }, status=code)


def _stream_file_range(file_obj, start, end, chunk_size=8192):
    """按字节范围流式返回文件内容，支持浏览器视频 seek。"""
    try:
        file_obj.seek(start)
        remaining = end - start + 1
        while remaining > 0:
            chunk = file_obj.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        file_obj.close()


def serve_media(request, path):
    """在 DEBUG 下为 media 文件提供基础的 Range 支持。"""
    if not settings.DEBUG:
        raise Http404

    try:
        full_path = safe_join(str(settings.MEDIA_ROOT), path)
    except ValueError as exc:
        raise Http404 from exc

    if not full_path or not os.path.isfile(full_path):
        raise Http404

    file_size = os.path.getsize(full_path)
    content_type, _ = mimetypes.guess_type(full_path)
    content_type = content_type or 'application/octet-stream'
    range_header = request.headers.get('Range') or request.META.get('HTTP_RANGE')

    if not range_header:
        response = FileResponse(open(full_path, 'rb'), content_type=content_type)
        response['Content-Length'] = str(file_size)
        response['Accept-Ranges'] = 'bytes'
        return response

    match = re.match(r'bytes=(\d*)-(\d*)$', range_header.strip())
    if not match:
        response = HttpResponse(status=416)
        response['Content-Range'] = f'bytes */{file_size}'
        response['Accept-Ranges'] = 'bytes'
        return response

    start_text, end_text = match.groups()
    if start_text == '' and end_text == '':
        response = HttpResponse(status=416)
        response['Content-Range'] = f'bytes */{file_size}'
        response['Accept-Ranges'] = 'bytes'
        return response

    if start_text == '':
        length = int(end_text)
        start = max(file_size - length, 0)
        end = file_size - 1
    else:
        start = int(start_text)
        end = int(end_text) if end_text else file_size - 1

    if start >= file_size or start < 0 or end < start:
        response = HttpResponse(status=416)
        response['Content-Range'] = f'bytes */{file_size}'
        response['Accept-Ranges'] = 'bytes'
        return response

    end = min(end, file_size - 1)
    length = end - start + 1
    file_obj = open(full_path, 'rb')
    response = StreamingHttpResponse(
        _stream_file_range(file_obj, start, end),
        status=206,
        content_type=content_type
    )
    response['Content-Length'] = str(length)
    response['Content-Range'] = f'bytes {start}-{end}/{file_size}'
    response['Accept-Ranges'] = 'bytes'
    return response

# ==================== 认证视图 ====================
class LoginView(TokenObtainPairView):
    """用户登录，返回 JWT token"""
    permission_classes = [AllowAny]
    
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        
        if response.status_code == 200:
            # 获取用户信息
            username = request.data.get('username')
            try:
                user = User.objects.get(username=username)
                
                # 检查用户角色
                is_admin = user.is_staff or user.is_superuser
                
                # 检查是否是教练
                is_coach = False
                coach_name = None
                if hasattr(user, 'member'):
                    # 检查是否有教练关联
                    try:
                        from .models import Coach
                        coach = Coach.objects.get(member=user.member)
                        is_coach = True
                        coach_name = coach.name
                    except Coach.DoesNotExist:
                        pass
                
                # 添加角色信息到响应
                response_data = response.data
                response_data['is_admin'] = is_admin
                response_data['is_coach'] = is_coach
                response_data['user_id'] = user.id
                response_data['username'] = user.username
                if coach_name:
                    response_data['coach_name'] = coach_name
                
                response.data = response_data
            except User.DoesNotExist:
                pass
        
        return response

class RegisterView(viewsets.GenericViewSet):
    """用户注册"""
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer
    
    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            
            # 获取角色信息
            role = request.data.get('role', 'player')
            
            # 构建响应数据
            response_data = {
                'id': user.id,
                'username': user.username,
                'role': role
            }
            
            # 如果是教练，添加教练信息
            if role == 'coach':
                try:
                    from .models import Coach
                    coach = Coach.objects.get(member__user=user)
                    response_data['coach_id'] = coach.id
                    response_data['coach_name'] = coach.name
                except Coach.DoesNotExist:
                    pass
            
            return success_response(response_data, '注册成功')
        return error_response(serializer.errors, 400)

class UserInfoView(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def me(self, request):
        user = request.user
        data = {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'is_staff': user.is_staff,  # 添加这行
        }
        if hasattr(user, 'member'):
            data['member'] = MemberSerializer(user.member).data
        return success_response(data)

# ==================== 会员管理 ViewSet ====================
class MemberViewSet(viewsets.ModelViewSet):
    """会员管理"""
    queryset = Member.objects.all()
    serializer_class = MemberSerializer
    permission_classes = [IsAuthenticated]
    
    def get_serializer_class(self):
        if self.action == 'list':
            return MemberSimpleSerializer
        return MemberSerializer
    
    @action(detail=True, methods=['get'])
    def cards(self, request, pk=None):
        """获取会员的所有会员卡"""
        member = self.get_object()
        cards = member.cards.all()
        serializer = MemberCardSerializer(cards, many=True)
        return success_response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def bookings(self, request, pk=None):
        """获取会员的课程预约"""
        member = self.get_object()
        bookings = member.course_bookings.all()
        serializer = CourseBookingSerializer(bookings, many=True)
        return success_response(serializer.data)
    
    def destroy(self, request, *args, **kwargs):
        """删除会员时同时删除关联的 User"""
        member = self.get_object()
        user = member.user
        member.delete()
        user.delete()
        return Response({'code': 200, 'message': '删除成功'})

# ==================== 课程管理 ViewSet ====================
class CourseViewSet(viewsets.ModelViewSet):
    """课程管理"""
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # 支持按教练姓名过滤
        coach_name = self.request.query_params.get('coach')
        if coach_name:
            # 通过教练姓名查找教练（可能有多个同名教练）
            from .models import Coach
            coaches = Coach.objects.filter(name=coach_name)
            if coaches.exists():
                # 使用外键过滤，匹配任意一个同名教练
                queryset = queryset.filter(coach_fk__in=coaches)
            else:
                # 如果没有找到教练，返回空结果集
                queryset = queryset.none()
        
        return queryset

class CourseScheduleViewSet(viewsets.ModelViewSet):
    """课程排期管理"""
    queryset = CourseSchedule.objects.all()
    serializer_class = CourseScheduleSerializer
    permission_classes = [IsAuthenticated]

class CourseBookingViewSet(viewsets.ModelViewSet):
    """课程预约管理"""
    queryset = CourseBooking.objects.all()
    serializer_class = CourseBookingSerializer
    permission_classes = [IsAuthenticated]
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """取消预约"""
        booking = self.get_object()
        booking.status = 'cancelled'
        booking.save()
        return success_response(None, '已取消预约')

# ==================== 场地管理 ViewSet ====================
class VenueViewSet(viewsets.ModelViewSet):
    """场地管理"""
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer
    permission_classes = [IsAuthenticated]

class VenueBookingViewSet(viewsets.ModelViewSet):
    """场地预约管理"""
    queryset = VenueBooking.objects.all()
    serializer_class = VenueBookingSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """取消预约"""
        booking = self.get_object()
        if booking.status == 'confirmed':
            booking.status = 'cancelled'
            booking.save()
            return success_response(None, '取消成功')
        return error_response('无法取消该预约', 400)
    
    def get_queryset(self):
        """只返回当前用户的预约记录"""
        user = self.request.user
        if hasattr(user, 'member'):
            return self.queryset.filter(member=user.member)
        return self.queryset.none()
    
    def create(self, request, *args, **kwargs):
        print("=== 创建场地预约 ===")
        print("请求数据:", request.data)
        
        # 检查时间冲突
        venue_id = request.data.get('venue')
        start_time = request.data.get('start_time')
        end_time = request.data.get('end_time')
        
        print(f"场地: {venue_id}, 时间: {start_time} - {end_time}")
        
        if venue_id and start_time and end_time:
            conflicts = VenueBooking.objects.filter(
                venue_id=venue_id,
                status='confirmed',
                start_time__lt=end_time,
                end_time__gt=start_time
            )
            print(f"冲突数量: {conflicts.count()}")
            if conflicts.exists():
                for c in conflicts:
                    print(f"冲突预约: {c.id}, {c.start_time} - {c.end_time}")
                return Response({
                    'code': 400,
                    'message': '该时段已被预约，请选择其他时间',
                    'data': None
                }, status=400)
        
        return super().create(request, *args, **kwargs)
        
# ==================== 赛事管理 ViewSet ====================
class EventViewSet(viewsets.ModelViewSet):
    """赛事管理"""
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    permission_classes = [IsAuthenticated]
    
    @action(detail=True, methods=['get'])
    def matches(self, request, pk=None):
        """获取赛事的所有赛程"""
        event = self.get_object()
        matches = event.matches.all()
        serializer = MatchSerializer(matches, many=True)
        return success_response(serializer.data)

class MatchViewSet(viewsets.ModelViewSet):
    """赛程管理"""
    queryset = Match.objects.all()
    serializer_class = MatchSerializer
    permission_classes = [IsAuthenticated]

class EventRegistrationViewSet(viewsets.ModelViewSet):
    """赛事报名管理"""
    queryset = EventRegistration.objects.all()
    serializer_class = EventRegistrationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if hasattr(user, 'member'):
            # 获取当前会员所在的球队
            try:
                from .models import Player
                player = Player.objects.get(member=user.member)
                team = player.team
                if team:
                    # 返回该球队所有队员的报名记录
                    return self.queryset.filter(team_name=team.name)
            except Player.DoesNotExist:
                pass
            # 如果没有球队，返回自己作为队长的报名记录
            return self.queryset.filter(captain=user.member)
        return self.queryset.none()
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """取消报名（退赛）"""
        registration = self.get_object()
        if registration.status == 'registered':
            registration.status = 'withdrawn'
            registration.save()
            return success_response(None, '退赛成功')
        return error_response('无法取消该报名', 400)
    
    def perform_create(self, serializer):
        registration = serializer.save()
        # 更新赛事的已报名队伍数
        event = registration.event
        event.registered_teams = event.registrations.filter(status='registered').count()
        event.save()

# ==================== 球队管理 ViewSet ====================
class TeamViewSet(viewsets.ModelViewSet):
    """球队管理"""
    queryset = Team.objects.all()
    serializer_class = TeamSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        # 添加球员数量注解
        from django.db.models import Count
        return queryset.annotate(player_count=Count('players'))

# ==================== 球员数据 ViewSet ====================
class PlayerViewSet(viewsets.ModelViewSet):
    """球员管理"""
    queryset = Player.objects.all()
    serializer_class = PlayerSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        team_id = self.request.query_params.get('team')
        if team_id:
            queryset = queryset.filter(team_id=team_id)
        return queryset
    
    @action(detail=False, methods=['get'])
    def ranking(self, request):
        """球员排行榜"""
        stat_type = request.query_params.get('type', 'points')
        team_id = request.query_params.get('team')
        valid_stats = ['points', 'rebounds', 'assists', 'steals', 'blocks']
        
        if stat_type not in valid_stats:
            stat_type = 'points'
        
        from django.db.models import Sum
        queryset = PlayerStat.objects.values('player').annotate(
            total=Sum(stat_type)
        ).order_by('-total')[:20]
        
        if team_id:
            queryset = queryset.filter(player__team_id=team_id)
        
        result = []
        for item in queryset:
            player = Player.objects.get(id=item['player'])
            result.append({
                'rank': len(result) + 1,
                'player_id': player.id,
                'player_name': player.name,
                'team_name': player.team.name if player.team else '未分配',
                'position': player.get_position_display(),
                'jersey_number': player.jersey_number,
                'total': item['total']
            })
        return success_response(result)

class PlayerStatViewSet(viewsets.ModelViewSet):
    """比赛数据管理"""
    queryset = PlayerStat.objects.all()
    serializer_class = PlayerStatSerializer
    permission_classes = [IsAuthenticated]

# ==================== 教练管理 ViewSet ====================
class CoachViewSet(viewsets.ModelViewSet):
    """教练管理"""
    queryset = Coach.objects.all()
    serializer_class = CoachSerializer
    permission_classes = [IsAuthenticated]

# ==================== 统计分析 ViewSet ====================
class StatisticsViewSet(viewsets.GenericViewSet):
    """经营数据分析"""
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def overview(self, request):
        """总览数据"""
        data = {
            'total_members': Member.objects.count(),
            'total_courses': Course.objects.count(),
            'total_events': Event.objects.count(),
            'total_players': Player.objects.count(),
            'active_members': Member.objects.filter(status='active').count(),
        }
        return success_response(data)
    
    @action(detail=False, methods=['get'])
    def revenue(self, request):
        """收入统计"""
        from datetime import datetime, timedelta
        
        # 获取最近7天的收入
        today = datetime.now().date()
        revenue_data = []
        
        for i in range(6, -1, -1):
            date = today - timedelta(days=i)
            day_payments = Payment.objects.filter(
                created_at__date=date,
                status='success'
            )
            total = day_payments.aggregate(total=Sum('amount'))['total'] or 0
            revenue_data.append({
                'date': date.strftime('%Y-%m-%d'),
                'amount': float(total)
            })
        
        # 按类型统计
        type_stats = Payment.objects.filter(status='success').values('type').annotate(
            total=Sum('amount')
        )
        
        return success_response({
            'daily': revenue_data,
            'by_type': list(type_stats)
        })
    
# ==================== 我的球队 ViewSet ====================
class MyTeamViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def info(self, request):
        """获取当前会员的球队信息"""
        user = request.user
        if not hasattr(user, 'member'):
            return error_response('您不是会员', 400)
        
        try:
            player = Player.objects.get(member=user.member)
            team = player.team
            if not team:
                return error_response('您还未加入任何球队', 404)
            
            teammates = Player.objects.filter(team=team).select_related('member__user')
            teammate_list = [{
                'id': p.id,
                'name': p.name,
                'jersey_number': p.jersey_number,
                'position': p.get_position_display(),
                'is_me': p.id == player.id
            } for p in teammates]
            
            return success_response({
                'team_id': team.id,
                'team_name': team.name,
                'coach': team.coach,  # 添加主教练
                'assistant_coach': team.assistant_coach,  # 添加助理教练
                'my_jersey': player.jersey_number,
                'my_position': player.get_position_display(),
                'members': teammate_list
            })
        except Player.DoesNotExist:
            return error_response('您还不是球员，请联系管理员', 404)


# ==================== 视频分析视图 ====================

class VideoAnalysisViewSet(viewsets.ModelViewSet):
    """视频分析管理"""
    queryset = VideoAnalysis.objects.all()
    serializer_class = VideoAnalysisSerializer
    permission_classes = [IsAuthenticated]

    def _build_media_url_from_path(self, file_path):
        """将 MEDIA_ROOT 下的本地文件路径转换成可访问的 media URL。"""
        if not file_path:
            return ''

        try:
            relative_path = Path(file_path).resolve().relative_to(Path(settings.MEDIA_ROOT).resolve())
        except Exception:
            return ''

        return f"{settings.MEDIA_URL.rstrip('/')}/{str(relative_path).replace(os.sep, '/')}"

    def _resolve_playback_video(self, video_analysis, local_video_url):
        """优先查找浏览器可播放的本地回看版本。"""
        if not video_analysis.video_file:
            return '', ''

        try:
            original_path = Path(video_analysis.video_file.path)
        except Exception:
            return '', ''

        stem = original_path.stem
        candidate_paths = [
            original_path.parent / 'converted' / f'{stem}.mp4',
            original_path.parent / 'web_optimized' / f'{stem}_web.mp4',
            original_path.parent / 'compressed' / f'{stem}_web.mp4',
            original_path.parent / 'compressed' / f'{stem}_medium.mp4',
            original_path.parent / 'compressed' / f'{stem}_high.mp4',
            original_path.parent / 'compressed' / f'{stem}_low.mp4',
        ]

        from .video_compression import video_compression_service

        for candidate in candidate_paths:
            if candidate.exists():
                validation = video_compression_service._validate_video_file(str(candidate))
                if not validation.get('valid'):
                    try:
                        candidate.unlink()
                    except OSError:
                        pass
                    continue
                return self._build_media_url_from_path(candidate), 'local_playback'

        original_ext = original_path.suffix.lstrip('.').lower()
        if original_ext in {'mp4', 'webm', 'ogg'} and local_video_url:
            return local_video_url, 'local'

        return '', ''

    def _generate_playback_video(self, video_analysis):
        """按需生成浏览器兼容的 MP4 回看版本。"""
        if not video_analysis.video_file:
            return '', '', ''

        try:
            original_path = Path(video_analysis.video_file.path)
        except Exception:
            return '', '', ''

        original_ext = original_path.suffix.lstrip('.').lower()
        if original_ext in {'mp4', 'webm', 'ogg'}:
            return '', '', ''

        try:
            from .video_compression import video_compression_service

            conversion_result = video_compression_service.optimize_for_web(
                str(original_path),
            )
        except Exception as e:
            return '', '', str(e)

        if not conversion_result.get('success'):
            return '', '', conversion_result.get('message') or conversion_result.get('error') or 'playback_generation_failed'

        output_path = conversion_result.get('output_path') or ''
        if not output_path:
            return '', '', 'playback_output_missing'

        validation = video_compression_service._validate_video_file(output_path)
        if not validation.get('valid'):
            return '', '', validation.get('error') or 'invalid_playback_output'

        playback_url = self._build_media_url_from_path(output_path)
        if not playback_url:
            return '', '', 'playback_output_not_in_media_root'

        return playback_url, 'generated_playback', ''
    
    def get_queryset(self):
        """根据用户角色过滤数据"""
        user = self.request.user
        
        # 管理员可以查看所有
        if user.is_staff or user.is_superuser:
            return VideoAnalysis.objects.all().select_related('match', 'match__event', 'created_by')
        
        # 教练只能查看自己球队相关的视频
        if hasattr(user, 'member') and hasattr(user.member, 'coach_profile'):
            # 教练可以查看所有比赛视频（简化版，实际应根据教练关联的球队过滤）
            return VideoAnalysis.objects.all().select_related('match', 'match__event', 'created_by')
        
        # 普通用户无权限
        return VideoAnalysis.objects.none()
    
    def create(self, request, *args, **kwargs):
        """上传视频并开始分析"""
        upload_serializer = VideoAnalysisUploadSerializer(data=request.data)
        if not upload_serializer.is_valid():
            return error_response(upload_serializer.errors, 400)
        
        try:
            match = Match.objects.get(id=upload_serializer.validated_data['match_id'])
            
            # 创建视频分析记录
            video_analysis = VideoAnalysis.objects.create(
                match=match,
                video_file=upload_serializer.validated_data['video_file'],
                created_by=request.user,
                status='uploaded'
            )
            
            # 启动异步分析任务
            process_video_async(video_analysis.id)
            
            return success_response({
                'id': video_analysis.id,
                'message': '视频上传成功，分析任务已启动',
                'status': video_analysis.status
            })
        except Match.DoesNotExist:
            return error_response('比赛不存在', 404)
        except Exception as e:
            return error_response(f'上传失败: {str(e)}', 500)
    
    @action(detail=True, methods=['post'])
    def retry(self, request, pk=None):
        """重新分析视频"""
        try:
            video_analysis = self.get_object()
            
            # 检查权限
            if not self._check_permission(video_analysis, request.user):
                return error_response('没有权限重新分析此视频', 403)
            
            # 重置状态
            video_analysis.status = 'uploaded'
            video_analysis.save()
            
            # 重新启动分析任务
            process_video_async(video_analysis.id)
            
            return success_response({
                'message': '重新分析任务已启动',
                'status': video_analysis.status
            })
        except VideoAnalysis.DoesNotExist:
            return error_response('视频分析记录不存在', 404)
    
    @action(detail=True, methods=['get'])
    def status(self, request, pk=None):
        """获取分析状态"""
        try:
            video_analysis = self.get_object()
            
            # 检查权限
            if not self._check_permission(video_analysis, request.user):
                return error_response('没有权限查看此视频分析状态', 403)
            
            # 计算进度（模拟）
            progress = 0
            if video_analysis.status == 'uploaded':
                progress = 10
            elif video_analysis.status == 'processing':
                # 模拟一个基于时间的进度
                import time
                created_timestamp = video_analysis.created_at.timestamp()
                current_timestamp = time.time()
                elapsed_minutes = (current_timestamp - created_timestamp) / 60
                
                # 假设分析需要10分钟完成
                if elapsed_minutes < 10:
                    progress = 10 + int((elapsed_minutes / 10) * 80)
                else:
                    progress = 90
            elif video_analysis.status == 'completed':
                progress = 100
            elif video_analysis.status == 'failed':
                progress = 0
            
            return success_response({
                'id': video_analysis.id,
                'status': video_analysis.status,
                'status_display': video_analysis.get_status_display(),
                'progress': progress,
                'created_at': video_analysis.created_at,
                'updated_at': video_analysis.updated_at,
                'completed_at': video_analysis.completed_at
            })
        except VideoAnalysis.DoesNotExist:
            return error_response('视频分析记录不存在', 404)
    
    @action(detail=True, methods=['get'])
    def results(self, request, pk=None):
        """获取分析结果"""
        try:
            video_analysis = self.get_object()
            
            # 检查权限
            if not self._check_permission(video_analysis, request.user):
                return error_response('没有权限查看此视频分析结果', 403)
            
            if video_analysis.status != 'completed':
                return error_response('视频分析尚未完成', 400)

            local_video_url = ''
            if video_analysis.video_file:
                try:
                    local_video_url = video_analysis.video_file.url
                except ValueError:
                    local_video_url = ''

            cloud_video_url = video_analysis.cloud_storage_url or ''
            playback_video_url, playback_video_source = self._resolve_playback_video(
                video_analysis,
                local_video_url,
            )
            playback_generation_error = ''
            if not playback_video_url and video_analysis.video_file:
                try:
                    original_ext = Path(video_analysis.video_file.path).suffix.lstrip('.').lower()
                except Exception:
                    original_ext = ''
                if original_ext and original_ext not in {'mp4', 'webm', 'ogg'}:
                    playback_generation_error = 'playback_not_ready'
            original_video_url = local_video_url or cloud_video_url
            video_url = playback_video_url or original_video_url
            video_source = playback_video_source or ('local' if local_video_url else ('cloud' if cloud_video_url else ''))
            video_format = os.path.splitext(video_url)[1].lstrip('.').lower() if video_url else ''
            browser_playable_formats = {'mp4', 'webm', 'ogg'}
            is_browser_playable = video_format in browser_playable_formats

            if not video_url:
                playback_message = '当前分析记录没有可用的视频地址，暂时无法进行浏览器回看。'
            elif playback_video_url and playback_video_url != original_video_url:
                if playback_video_source == 'generated_playback':
                    playback_message = '系统已为当前结果生成浏览器兼容的 MP4 回看版本，可直接在结果页播放。'
                else:
                    playback_message = '当前结果已优先使用浏览器兼容的回看版本，可直接在结果页播放。'
            elif is_browser_playable:
                playback_message = '当前视频格式支持浏览器在线播放，可直接在结果页回看。'
            else:
                playback_message = '当前视频格式可能不支持浏览器在线播放，建议上传 MP4（H.264）格式视频，或等待系统转码后播放。'
                if playback_generation_error:
                    playback_message = f"{playback_message} 当前自动转码失败：{playback_generation_error}"
            
            return success_response({
                'id': video_analysis.id,
                'original_filename': video_analysis.original_filename,
                'file_size': video_analysis.file_size,
                'duration': video_analysis.duration,
                'resolution': video_analysis.resolution,
                'status': video_analysis.status,
                'status_display': video_analysis.get_status_display(),
                'created_at': video_analysis.created_at,
                'completed_at': video_analysis.completed_at,
                'clip_analysis_count': video_analysis.clip_analyses.count(),
                'detection_results': video_analysis.detection_results,
                'video_url': video_url,
                'video_source': video_source,
                'playback_video_url': playback_video_url,
                'playback_video_source': playback_video_source,
                'original_video_url': original_video_url,
                'video_format': video_format,
                'is_browser_playable': is_browser_playable,
                'playback_message': playback_message,
                'playback_generation_error': playback_generation_error,
                'video_file': local_video_url,
                'cloud_storage_url': cloud_video_url,
                'match_info': {
                    'event_name': video_analysis.match.event.name,
                    'team_a': video_analysis.match.team_a,
                    'team_b': video_analysis.match.team_b,
                    'match_time': video_analysis.match.match_time,
                    'venue': video_analysis.match.venue
                }
            })
        except VideoAnalysis.DoesNotExist:
            return error_response('视频分析记录不存在', 404)
    
    @action(detail=True, methods=['post'])
    def analyze_clip(self, request, pk=None):
        """创建片段分析任务"""
        try:
            video_analysis = self.get_object()
            if not self._check_permission(video_analysis, request.user):
                return error_response('没有权限分析该视频片段', 403)

            if not video_analysis.video_file:
                return error_response('原始整场视频不存在，无法创建片段分析', 400)

            serializer = VideoClipAnalysisCreateSerializer(data=request.data)
            if not serializer.is_valid():
                return error_response(serializer.errors, 400)

            validated = serializer.validated_data
            start_time = validated['start_time']
            end_time = validated['end_time']
            duration = validated['duration']

            source_duration = float(video_analysis.duration or 0)
            if source_duration and end_time > source_duration:
                return error_response(f'片段结束时间不能超过原视频时长 {source_duration:.1f} 秒', 400)

            clip_analysis = VideoClipAnalysis.objects.create(
                source_video_analysis=video_analysis,
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                status='pending',
                created_by=request.user,
            )

            worker = threading.Thread(
                target=process_video_clip_async,
                args=(clip_analysis.id,),
                daemon=True,
            )
            worker.start()

            return success_response({
                'clip_analysis_id': clip_analysis.id,
                'status': 'processing',
                'message': '片段分析任务已启动',
            })
        except VideoAnalysis.DoesNotExist:
            return error_response('视频分析记录不存在', 404)
        except Exception as e:
            return error_response(f'创建片段分析失败: {str(e)}', 500)

    @action(detail=True, methods=['get'])
    def clip_analyses(self, request, pk=None):
        """获取整场视频下的片段分析列表"""
        try:
            video_analysis = self.get_object()
            if not self._check_permission(video_analysis, request.user):
                return error_response('没有权限查看该视频片段分析列表', 403)

            clip_qs = video_analysis.clip_analyses.all().order_by('-created_at')
            serializer = VideoClipAnalysisSerializer(clip_qs, many=True)
            return success_response(serializer.data)
        except VideoAnalysis.DoesNotExist:
            return error_response('视频分析记录不存在', 404)

    @action(detail=True, methods=['get'], url_path=r'clip_analyses/(?P<clip_id>[^/.]+)')
    def clip_analysis_detail(self, request, pk=None, clip_id=None):
        """获取指定片段分析结果"""
        try:
            video_analysis = self.get_object()
            if not self._check_permission(video_analysis, request.user):
                return error_response('没有权限查看该片段分析结果', 403)

            clip_analysis = video_analysis.clip_analyses.get(id=clip_id)
            serializer = VideoClipAnalysisSerializer(clip_analysis)
            return success_response(serializer.data)
        except VideoAnalysis.DoesNotExist:
            return error_response('视频分析记录不存在', 404)
        except VideoClipAnalysis.DoesNotExist:
            return error_response('片段分析记录不存在', 404)

    def _check_permission(self, video_analysis, user):
        """检查用户是否有权限访问视频分析记录"""
        # 管理员有所有权限
        if user.is_staff or user.is_superuser:
            return True
        
        # 创建者可以访问
        if video_analysis.created_by == user:
            return True
        
        # 教练可以访问（简化版，实际应根据教练关联的球队检查）
        if hasattr(user, 'member') and hasattr(user.member, 'coach_profile'):
            return True
        
        return False


class CoachVideoAnalysisViewSet(viewsets.ReadOnlyModelViewSet):
    """教练端视频分析视图（只读）"""
    serializer_class = VideoAnalysisSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """教练只能查看自己相关的视频分析"""
        user = self.request.user
        
        # 检查是否是教练
        if not hasattr(user, 'member') or not hasattr(user.member, 'coach_profile'):
            return VideoAnalysis.objects.none()
        
        # 教练可以查看所有视频（简化版）
        return VideoAnalysis.objects.filter(status='completed').select_related('match', 'match__event', 'created_by')


# ==================== 分片上传视图 ====================

class ChunkedUploadViewSet(viewsets.GenericViewSet):
    """分片上传视图集"""
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['post'])
    def init(self, request):
        """初始化分片上传"""
        serializer = ChunkedUploadInitSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer.errors, 400)
        
        try:
            # 生成唯一的上传ID
            import uuid
            import time
            upload_id = f"{uuid.uuid4().hex}_{int(time.time())}"
            
            # 创建临时目录
            import os
            temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp', upload_id)
            os.makedirs(temp_dir, exist_ok=True)
            
            # 保存上传信息
            upload_info = {
                'upload_id': upload_id,
                'filename': serializer.validated_data['filename'],
                'file_size': serializer.validated_data['file_size'],
                'total_chunks': serializer.validated_data['total_chunks'],
                'chunk_size': serializer.validated_data['chunk_size'],
                'match_id': serializer.validated_data['match_id'],
                'created_by': request.user.id,
                'created_at': time.time(),
                'uploaded_chunks': [],
                'temp_dir': temp_dir
            }
            
            # 保存上传信息到文件（简化版，实际应该用数据库或Redis）
            import json
            info_file = os.path.join(temp_dir, 'upload_info.json')
            with open(info_file, 'w', encoding='utf-8') as f:
                json.dump(upload_info, f, ensure_ascii=False, indent=2)
            
            return success_response({
                'upload_id': upload_id,
                'chunk_size': serializer.validated_data['chunk_size'],
                'total_chunks': serializer.validated_data['total_chunks'],
                'message': '分片上传初始化成功'
            })
            
        except Exception as e:
            return error_response(f'初始化失败: {str(e)}', 500)
    
    @action(detail=False, methods=['post'])
    def chunk(self, request):
        """上传分片"""
        serializer = ChunkedUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer.errors, 400)
        
        try:
            upload_id = serializer.validated_data['upload_id']
            chunk_index = serializer.validated_data['chunk_index']
            total_chunks = serializer.validated_data['total_chunks']
            chunk_data = serializer.validated_data['chunk_data']
            
            # 检查上传ID是否有效
            import os
            import json
            temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp', upload_id)
            info_file = os.path.join(temp_dir, 'upload_info.json')
            
            if not os.path.exists(info_file):
                return error_response('上传会话不存在或已过期', 404)
            
            # 读取上传信息
            with open(info_file, 'r', encoding='utf-8') as f:
                upload_info = json.load(f)
            
            # 检查分片索引是否有效
            if chunk_index < 0 or chunk_index >= total_chunks:
                return error_response('分片索引无效', 400)
            
            if total_chunks != upload_info['total_chunks']:
                return error_response('总分片数不匹配', 400)
            
            # 保存分片文件
            chunk_filename = f"chunk_{chunk_index:06d}.part"
            chunk_path = os.path.join(temp_dir, chunk_filename)
            
            with open(chunk_path, 'wb') as f:
                for chunk in chunk_data.chunks():
                    f.write(chunk)
            
            # 更新上传信息
            if chunk_index not in upload_info['uploaded_chunks']:
                upload_info['uploaded_chunks'].append(chunk_index)
                upload_info['uploaded_chunks'].sort()
            
            # 保存更新后的信息
            with open(info_file, 'w', encoding='utf-8') as f:
                json.dump(upload_info, f, ensure_ascii=False, indent=2)
            
            # 计算上传进度
            progress = len(upload_info['uploaded_chunks']) / total_chunks * 100
            
            return success_response({
                'upload_id': upload_id,
                'chunk_index': chunk_index,
                'uploaded_chunks': upload_info['uploaded_chunks'],
                'progress': progress,
                'message': f'分片 {chunk_index + 1}/{total_chunks} 上传成功'
            })
            
        except Exception as e:
            return error_response(f'分片上传失败: {str(e)}', 500)
    
    @action(detail=False, methods=['post'])
    def complete(self, request):
        """完成分片上传并合并文件"""
        serializer = ChunkedUploadCompleteSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer.errors, 400)
        
        try:
            upload_id = serializer.validated_data['upload_id']
            filename = serializer.validated_data['filename']
            match_id = serializer.validated_data['match_id']
            
            import os
            import json
            import shutil
            
            temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp', upload_id)
            info_file = os.path.join(temp_dir, 'upload_info.json')
            
            if not os.path.exists(info_file):
                return error_response('上传会话不存在或已过期', 404)
            
            # 读取上传信息
            with open(info_file, 'r', encoding='utf-8') as f:
                upload_info = json.load(f)
            
            # 检查是否所有分片都已上传
            total_chunks = upload_info['total_chunks']
            uploaded_chunks = upload_info['uploaded_chunks']
            
            if len(uploaded_chunks) != total_chunks:
                return error_response(f'还有 {total_chunks - len(uploaded_chunks)} 个分片未上传', 400)
            
            # 检查分片是否连续
            expected_chunks = list(range(total_chunks))
            if uploaded_chunks != expected_chunks:
                return error_response('分片不连续，请重新上传', 400)
            
            # 合并文件
            merged_filename = f"{upload_id}_{filename}"
            merged_path = os.path.join(settings.MEDIA_ROOT, settings.VIDEO_UPLOAD_PATH, merged_filename)
            os.makedirs(os.path.dirname(merged_path), exist_ok=True)
            
            with open(merged_path, 'wb') as merged_file:
                for i in range(total_chunks):
                    chunk_filename = f"chunk_{i:06d}.part"
                    chunk_path = os.path.join(temp_dir, chunk_filename)
                    
                    with open(chunk_path, 'rb') as chunk_file:
                        merged_file.write(chunk_file.read())
            
            # 获取比赛对象
            match = Match.objects.get(id=match_id)
            
            # 创建视频分析记录
            from django.core.files import File
            with open(merged_path, 'rb') as f:
                video_file = File(f, name=merged_filename)
                
                video_analysis = VideoAnalysis.objects.create(
                    match=match,
                    video_file=video_file,
                    created_by=request.user,
                    status='uploaded',
                    original_filename=filename,
                    file_size=upload_info['file_size']
                )
            
            # 启动异步分析任务
            process_video_async(video_analysis.id)
            
            # 清理临时文件
            try:
                shutil.rmtree(temp_dir)
            except:
                pass
            
            return success_response({
                'id': video_analysis.id,
                'filename': merged_filename,
                'file_size': upload_info['file_size'],
                'message': '文件上传成功，视频分析记录已创建，分析任务已启动',
                'status': video_analysis.status
            })
            
        except Match.DoesNotExist:
            return error_response('比赛不存在', 404)
        except Exception as e:
            return error_response(f'文件合并失败: {str(e)}', 500)
    
    @action(detail=False, methods=['get'])
    def status(self, request):
        """获取上传状态"""
        upload_id = request.query_params.get('upload_id')
        if not upload_id:
            return error_response('需要提供 upload_id', 400)
        
        try:
            import os
            import json
            
            temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp', upload_id)
            info_file = os.path.join(temp_dir, 'upload_info.json')
            
            if not os.path.exists(info_file):
                return error_response('上传会话不存在或已过期', 404)
            
            with open(info_file, 'r', encoding='utf-8') as f:
                upload_info = json.load(f)
            
            total_chunks = upload_info['total_chunks']
            uploaded_chunks = upload_info['uploaded_chunks']
            progress = len(uploaded_chunks) / total_chunks * 100 if total_chunks > 0 else 0
            
            return success_response({
                'upload_id': upload_id,
                'filename': upload_info['filename'],
                'file_size': upload_info['file_size'],
                'total_chunks': total_chunks,
                'uploaded_chunks': uploaded_chunks,
                'progress': progress,
                'is_complete': len(uploaded_chunks) == total_chunks
            })
            
        except Exception as e:
            return error_response(f'获取状态失败: {str(e)}', 500)
    
    @action(detail=False, methods=['post'])
    def cancel(self, request):
        """取消上传"""
        upload_id = request.data.get('upload_id')
        if not upload_id:
            return error_response('需要提供 upload_id', 400)
        
        try:
            import os
            import shutil
            
            temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp', upload_id)
            
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
                return success_response({'message': '上传已取消'})
            else:
                return error_response('上传会话不存在', 404)
                
        except Exception as e:
            return error_response(f'取消上传失败: {str(e)}', 500)
