from rest_framework import serializers
from django.contrib.auth.models import User
from .models import *

# ==================== 用户序列化器 ====================
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    role = serializers.ChoiceField(
        choices=[('player', '球员'), ('coach', '教练')],
        default='player',
        write_only=True,
        required=False
    )
    # 教练注册的额外字段
    coach_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    coach_phone = serializers.CharField(write_only=True, required=False, allow_blank=True)
    coach_specialty = serializers.CharField(write_only=True, required=False, allow_blank=True)
    coach_experience = serializers.IntegerField(write_only=True, required=False, default=0)
    
    class Meta:
        model = User
        fields = ['username', 'password', 'email', 'role', 'coach_name', 'coach_phone', 'coach_specialty', 'coach_experience']
    
    def create(self, validated_data):
        # 提取角色信息
        role = validated_data.pop('role', 'player')
        
        # 提取教练相关字段
        coach_name = validated_data.pop('coach_name', '')
        coach_phone = validated_data.pop('coach_phone', '')
        coach_specialty = validated_data.pop('coach_specialty', '')
        coach_experience = validated_data.pop('coach_experience', 0)
        
        # 创建用户
        user = User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            email=validated_data.get('email', '')
        )
        
        # 根据角色创建相应的记录
        if role == 'player':
            # 创建会员记录
            from .models import Member
            member = Member.objects.create(
                user=user,
                phone='',  # 默认为空，用户可以在个人资料中完善
                level='bronze',
                points=0,
                status='active'
            )
        elif role == 'coach':
            # 首先创建会员记录（教练也是会员）
            from .models import Member, Coach
            member = Member.objects.create(
                user=user,
                phone=coach_phone if coach_phone else '',
                level='coach',  # 特殊级别标识教练
                points=0,
                status='active'
            )
            
            # 创建教练记录
            coach = Coach.objects.create(
                member=member,
                name=coach_name if coach_name else user.username,
                phone=coach_phone,
                specialty=coach_specialty,
                experience=coach_experience,
                role='assistant',  # 默认助理教练
                status='active'
            )
        
        return user

# ==================== 会员序列化器 ====================
class MemberSerializer(serializers.ModelSerializer):
    username = serializers.CharField(write_only=True, required=False)
    password = serializers.CharField(write_only=True, required=False)
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = Member
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at', 'user']
    
    def create(self, validated_data):
        username = validated_data.pop('username', None)
        password = validated_data.pop('password', None)
        
        if username and password:
            from django.contrib.auth.models import User
            user = User.objects.create_user(username=username, password=password)
            validated_data['user'] = user
        elif 'user_id' in validated_data:
            # 如果传了 user_id，直接关联
            pass
        else:
            raise serializers.ValidationError({'error': '需要提供用户名和密码或 user_id'})
        
        return super().create(validated_data)
    
    
class MemberSimpleSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    
    class Meta:
        model = Member
        fields = ['id', 'username', 'phone', 'level', 'points', 'status', 'join_date']

# ==================== 会员卡序列化器 ====================
class MemberCardSerializer(serializers.ModelSerializer):
    member_name = serializers.CharField(source='member.user.username', read_only=True)
    
    class Meta:
        model = MemberCard
        fields = '__all__'

# ==================== 课程序列化器 ====================
class CourseSerializer(serializers.ModelSerializer):
    coach_name = serializers.CharField(source='coach_fk.name', read_only=True)
    
    class Meta:
        model = Course
        fields = '__all__'
        read_only_fields = ['coach']  # 保留旧的教练姓名字段为只读

class CourseScheduleSerializer(serializers.ModelSerializer):
    course_name = serializers.CharField(source='course.name', read_only=True)
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    coach = serializers.CharField(source='course.coach_fk.name', read_only=True)
    price = serializers.DecimalField(source='course.price', read_only=True, max_digits=10, decimal_places=2)
    duration = serializers.IntegerField(source='course.duration', read_only=True)
    
    class Meta:
        model = CourseSchedule
        fields = '__all__'

class CourseBookingSerializer(serializers.ModelSerializer):
    member_name = serializers.CharField(source='member.user.username', read_only=True)
    course_name = serializers.CharField(source='schedule.course.name', read_only=True)
    start_time = serializers.DateTimeField(source='schedule.start_time', read_only=True)  # 添加
    end_time = serializers.DateTimeField(source='schedule.end_time', read_only=True)  # 添加
    venue_name = serializers.CharField(source='schedule.venue.name', read_only=True)  # 添加
    
    class Meta:
        model = CourseBooking
        fields = '__all__'

# ==================== 场地序列化器 ====================
class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = '__all__'

class VenueBookingSerializer(serializers.ModelSerializer):
    member_name = serializers.CharField(source='member.user.username', read_only=True)
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    
    class Meta:
        model = VenueBooking
        fields = '__all__'
        read_only_fields = ['created_at']
        extra_kwargs = {
            'status': {'default': 'confirmed'}  # 添加这一行
        }

# ==================== 赛事序列化器 ====================
class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = '__all__'

class MatchSerializer(serializers.ModelSerializer):
    event_name = serializers.CharField(source='event.name', read_only=True)
    
    class Meta:
        model = Match
        fields = '__all__'

class EventRegistrationSerializer(serializers.ModelSerializer):
    event_name = serializers.CharField(source='event.name', read_only=True)
    captain_name = serializers.CharField(source='captain.user.username', read_only=True)
    
    class Meta:
        model = EventRegistration
        fields = '__all__'
        read_only_fields = ['registration_time', 'payment_status', 'captain', 'members']
    
    def validate(self, data):
        """全局校验"""
        request = self.context.get('request')
        team_name = data.get('team_name')
        event = data.get('event')
        
        # 检查该队伍是否已报名此赛事
        if team_name and event:
            exists = EventRegistration.objects.filter(
                event=event, 
                team_name=team_name
            ).exists()
            if exists:
                raise serializers.ValidationError({'team_name': '该队伍已报名此赛事，请勿重复报名'})
        
        return data

    def create(self, validated_data):
        print("=== 创建报名开始 ===")
        print("收到的数据:", validated_data)
        request = self.context.get('request')
        print("request:", request)
        if request:
            print("当前用户:", request.user)
            print("用户是否认证:", request.user.is_authenticated)
            print("是否有 member 属性:", hasattr(request.user, 'member'))
        if request and hasattr(request.user, 'member'):
            validated_data['captain'] = request.user.member
            print("设置 captain:", validated_data['captain'])
        else:
            print("无法设置 captain")
        print("最终数据:", validated_data)
        return super().create(validated_data)



# ==================== 球队序列化器 ====================
class TeamSerializer(serializers.ModelSerializer):
    player_count = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = Team
        fields = '__all__'

class TeamSimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = ['id', 'name']


# ==================== 球员数据序列化器（修改） ====================
class PlayerSerializer(serializers.ModelSerializer):
    team_name = serializers.CharField(source='team.name', read_only=True)
    member_name = serializers.CharField(source='member.user.username', read_only=True, allow_null=True)
    position_name = serializers.CharField(source='get_position_display', read_only=True)
    
    class Meta:
        model = Player
        fields = '__all__'

class PlayerStatSerializer(serializers.ModelSerializer):
    player_name = serializers.CharField(source='player.name', read_only=True)
    match_info = serializers.CharField(source='match.__str__', read_only=True)
    
    class Meta:
        model = PlayerStat
        fields = '__all__'

# ==================== 教练序列化器 ====================
class CoachSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source='get_role_display', read_only=True)
    status_name = serializers.CharField(source='get_status_display', read_only=True)
    member_name = serializers.CharField(source='member.user.username', read_only=True, allow_null=True)
    
    # 添加账号创建字段
    username = serializers.CharField(write_only=True, required=False)
    password = serializers.CharField(write_only=True, required=False)
    email = serializers.CharField(write_only=True, required=False)
    
    class Meta:
        model = Coach
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at', 'member']
    
    def create(self, validated_data):
        # 提取账号信息
        username = validated_data.pop('username', None)
        password = validated_data.pop('password', None)
        email = validated_data.pop('email', None)
        
        # 如果提供了用户名和密码，创建用户和会员
        if username and password:
            from django.contrib.auth.models import User
            # 创建用户
            user = User.objects.create_user(
                username=username,
                password=password,
                email=email if email else ''
            )
            
            # 创建会员
            from .models import Member
            member = Member.objects.create(
                user=user,
                phone=validated_data.get('phone', ''),
                gender='M',  # 默认男性
                level='normal',  # 默认普通会员
                status='active'
            )
            
            # 将会员关联到教练
            validated_data['member'] = member
        
        # 创建教练
        return super().create(validated_data)

# ==================== 统一响应格式 ====================
class ApiResponseSerializer(serializers.Serializer):
    code = serializers.IntegerField()
    message = serializers.CharField()
    data = serializers.JSONField(required=False)


# ==================== 视频分析序列化器 ====================

class VideoAnalysisSerializer(serializers.ModelSerializer):
    """视频分析序列化器"""
    match_info = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = VideoAnalysis
        fields = [
            'id', 'match', 'match_info', 'video_file', 'original_filename', 
            'file_size', 'duration', 'resolution', 'status', 'status_display',
            'detection_results', 'created_by', 'created_by_name', 
            'created_at', 'updated_at', 'completed_at'
        ]
        read_only_fields = [
            'id', 'match_info', 'file_size', 'duration', 'resolution', 
            'status', 'detection_results', 'created_by', 'created_by_name',
            'created_at', 'updated_at', 'completed_at'
        ]
    
    def get_match_info(self, obj):
        """获取比赛信息"""
        return {
            'event_name': obj.match.event.name,
            'team_a': obj.match.team_a,
            'team_b': obj.match.team_b,
            'match_time': obj.match.match_time,
            'venue': obj.match.venue
        }
    
    def create(self, validated_data):
        """创建视频分析记录"""
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['created_by'] = request.user
        
        # 计算文件大小
        video_file = validated_data.get('video_file')
        if video_file:
            validated_data['file_size'] = video_file.size
            validated_data['original_filename'] = video_file.name
        
        return super().create(validated_data)


class VideoAnalysisUploadSerializer(serializers.Serializer):
    """视频上传序列化器"""
    match_id = serializers.IntegerField(required=True)
    video_file = serializers.FileField(required=True)
    
    def validate_match_id(self, value):
        """验证比赛ID是否存在"""
        try:
            match = Match.objects.get(id=value)
            return value
        except Match.DoesNotExist:
            raise serializers.ValidationError("比赛不存在")


class VideoAnalysisStatusSerializer(serializers.Serializer):
    """视频分析状态序列化器"""
    status = serializers.CharField()
    progress = serializers.FloatField(required=False)
    message = serializers.CharField(required=False)


# ==================== 分片上传序列化器 ====================

class VideoClipAnalysisCreateSerializer(serializers.Serializer):
    """片段分析创建请求"""
    start_time = serializers.FloatField(required=True)
    end_time = serializers.FloatField(required=True)

    def validate(self, attrs):
        start_time = float(attrs.get('start_time', 0))
        end_time = float(attrs.get('end_time', 0))
        duration = end_time - start_time

        if start_time < 0:
            raise serializers.ValidationError({'start_time': '开始时间不能小于 0 秒'})
        if end_time <= start_time:
            raise serializers.ValidationError({'end_time': '结束时间必须大于开始时间'})
        if duration < 5:
            raise serializers.ValidationError({'duration': '片段时长不能少于 5 秒'})
        if duration > 120:
            raise serializers.ValidationError({'duration': '片段时长不能超过 120 秒'})

        attrs['duration'] = duration
        return attrs


class VideoClipAnalysisSerializer(serializers.ModelSerializer):
    """片段分析响应"""
    clip_video_url = serializers.SerializerMethodField()
    is_browser_playable = serializers.SerializerMethodField()
    match_info = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = VideoClipAnalysis
        fields = [
            'id',
            'source_video_analysis',
            'start_time',
            'end_time',
            'duration',
            'clip_file',
            'clip_video_url',
            'status',
            'status_display',
            'is_browser_playable',
            'detection_results',
            'analysis_result',
            'failure_reason',
            'created_at',
            'updated_at',
            'completed_at',
            'match_info',
        ]

    def get_clip_video_url(self, obj):
        try:
            return obj.clip_file.url if obj.clip_file else ''
        except Exception:
            return ''

    def get_is_browser_playable(self, obj):
        clip_url = self.get_clip_video_url(obj)
        if not clip_url:
            return False
        return clip_url.lower().endswith(('.mp4', '.webm', '.ogg'))

    def get_match_info(self, obj):
        source = obj.source_video_analysis
        return {
            'event_name': source.match.event.name,
            'team_a': source.match.team_a,
            'team_b': source.match.team_b,
            'match_time': source.match.match_time,
            'venue': source.match.venue,
        }


class ChunkedUploadInitSerializer(serializers.Serializer):
    """分片上传初始化序列化器"""
    filename = serializers.CharField(required=True)
    file_size = serializers.IntegerField(required=True)
    total_chunks = serializers.IntegerField(required=True)
    chunk_size = serializers.IntegerField(required=True)
    match_id = serializers.IntegerField(required=True)
    
    def validate_match_id(self, value):
        """验证比赛ID是否存在"""
        try:
            match = Match.objects.get(id=value)
            return value
        except Match.DoesNotExist:
            raise serializers.ValidationError("比赛不存在")


class ChunkedUploadSerializer(serializers.Serializer):
    """分片上传序列化器"""
    upload_id = serializers.CharField(required=True)
    chunk_index = serializers.IntegerField(required=True)
    total_chunks = serializers.IntegerField(required=True)
    chunk_data = serializers.FileField(required=True)


class ChunkedUploadCompleteSerializer(serializers.Serializer):
    """分片上传完成序列化器"""
    upload_id = serializers.CharField(required=True)
    filename = serializers.CharField(required=True)
    file_hash = serializers.CharField(required=False)
    match_id = serializers.IntegerField(required=True)
