# Create your models here.
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator

# ==================== 会员管理模块 ====================

class Member(models.Model):
    """会员表"""
    GENDER_CHOICES = [
        ('M', '男'),
        ('F', '女'),
    ]
    LEVEL_CHOICES = [
        ('normal', '普通会员'),
        ('silver', '银卡会员'),
        ('gold', '金卡会员'),
    ]
    STATUS_CHOICES = [
        ('active', '正常'),
        ('frozen', '冻结'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='member')
    phone = models.CharField('手机号', max_length=11, unique=True)
    gender = models.CharField('性别', max_length=2, choices=GENDER_CHOICES, blank=True, null=True)
    birthday = models.DateField('生日', blank=True, null=True)
    join_date = models.DateField('入会日期', auto_now_add=True)
    level = models.CharField('会员等级', max_length=20, choices=LEVEL_CHOICES, default='normal')
    points = models.IntegerField('积分余额', default=0)
    status = models.CharField('状态', max_length=10, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        db_table = 'member'
        verbose_name = '会员'
        verbose_name_plural = '会员'
    
    def __str__(self):
        return f"{self.user.username} - {self.phone}"


class MemberCard(models.Model):
    """会员卡表"""
    CARD_TYPE_CHOICES = [
        ('time', '次卡'),
        ('month', '月卡'),
        ('season', '季卡'),
        ('year', '年卡'),
    ]
    STATUS_CHOICES = [
        ('active', '有效'),
        ('expired', '已过期'),
        ('used_up', '已用完'),
    ]
    
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='cards')
    card_type = models.CharField('卡类型', max_length=20, choices=CARD_TYPE_CHOICES)
    remaining_times = models.IntegerField('剩余次数', default=0)
    expire_date = models.DateField('过期日期')
    status = models.CharField('状态', max_length=10, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        db_table = 'member_card'
        verbose_name = '会员卡'
        verbose_name_plural = '会员卡'
    
    def __str__(self):
        return f"{self.member.user.username} - {self.get_card_type_display()}"


class RechargeRecord(models.Model):
    """充值记录表"""
    PAYMENT_METHOD_CHOICES = [
        ('wechat', '微信支付'),
        ('alipay', '支付宝'),
        ('cash', '现金'),
    ]
    
    member_card = models.ForeignKey(MemberCard, on_delete=models.CASCADE, related_name='recharges')
    amount = models.DecimalField('充值金额', max_digits=10, decimal_places=2)
    bonus = models.IntegerField('赠送积分/次数', default=0)
    payment_method = models.CharField('支付方式', max_length=20, choices=PAYMENT_METHOD_CHOICES)
    created_at = models.DateTimeField('充值时间', auto_now_add=True)
    
    class Meta:
        db_table = 'recharge_record'
        verbose_name = '充值记录'
        verbose_name_plural = '充值记录'


# ==================== 课程管理模块 ====================

class Course(models.Model):
    """课程表"""
    TYPE_CHOICES = [
        ('basic', '基础课程'),
        ('advanced', '进阶课程'),
        ('private', '私教课程'),
    ]
    STATUS_CHOICES = [
        ('active', '上架'),
        ('inactive', '下架'),
    ]
    
    name = models.CharField('课程名称', max_length=100)
    coach = models.CharField('教练姓名', max_length=50)  # 保留旧的CharField
    coach_fk = models.ForeignKey(
        'Coach',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='courses',
        verbose_name='教练（外键）'
    )
    type = models.CharField('课程类型', max_length=20, choices=TYPE_CHOICES)
    max_students = models.IntegerField('最大人数', default=20)
    price = models.DecimalField('课程价格', max_digits=10, decimal_places=2)
    duration = models.IntegerField('时长（分钟）', default=60)
    description = models.TextField('课程描述', blank=True)
    status = models.CharField('状态', max_length=10, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        db_table = 'course'
        verbose_name = '课程'
        verbose_name_plural = '课程'
    
    def __str__(self):
        return self.name


class CourseSchedule(models.Model):
    """课程排期表"""
    STATUS_CHOICES = [
        ('available', '可预约'),
        ('full', '已满'),
        ('ended', '已结束'),
    ]
    
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='schedules')
    start_time = models.DateTimeField('开始时间')
    end_time = models.DateTimeField('结束时间')
    venue = models.ForeignKey('Venue', on_delete=models.SET_NULL, null=True, related_name='course_schedules')
    max_students = models.IntegerField('最大人数')
    enrolled = models.IntegerField('已报名人数', default=0)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='available')
    
    class Meta:
        db_table = 'course_schedule'
        verbose_name = '课程排期'
        verbose_name_plural = '课程排期'
    
    def __str__(self):
        return f"{self.course.name} - {self.start_time}"


class CourseBooking(models.Model):
    """课程预约表"""
    STATUS_CHOICES = [
        ('pending', '待支付'),
        ('confirmed', '已预约'),
        ('cancelled', '已取消'),
        ('completed', '已完成'),
    ]
    
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='course_bookings')
    schedule = models.ForeignKey(CourseSchedule, on_delete=models.CASCADE, related_name='bookings')
    booking_time = models.DateTimeField('预约时间', auto_now_add=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    
    class Meta:
        db_table = 'course_booking'
        verbose_name = '课程预约'
        verbose_name_plural = '课程预约'
        unique_together = ['member', 'schedule']
    
    def __str__(self):
        return f"{self.member.user.username} - {self.schedule.course.name}"


# ==================== 场地管理模块 ====================

class Venue(models.Model):
    """场地表"""
    TYPE_CHOICES = [
        ('full', '全场'),
        ('half', '半场'),
    ]
    STATUS_CHOICES = [
        ('available', '可用'),
        ('maintenance', '维护中'),
    ]
    
    name = models.CharField('场地名称', max_length=50)
    type = models.CharField('类型', max_length=20, choices=TYPE_CHOICES)
    price_per_hour = models.DecimalField('每小时价格', max_digits=10, decimal_places=2)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='available')
    
    class Meta:
        db_table = 'venue'
        verbose_name = '场地'
        verbose_name_plural = '场地'
    
    def __str__(self):
        return self.name


class VenueBooking(models.Model):
    """场地预约表"""
    STATUS_CHOICES = [
        ('pending', '待支付'),
        ('confirmed', '已预约'),
        ('cancelled', '已取消'),
        ('completed', '已完成'),
    ]
    
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='venue_bookings')
    venue = models.ForeignKey(Venue, on_delete=models.CASCADE, related_name='bookings')
    start_time = models.DateTimeField('开始时间')
    end_time = models.DateTimeField('结束时间')
    total_price = models.DecimalField('总价格', max_digits=10, decimal_places=2)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        db_table = 'venue_booking'
        verbose_name = '场地预约'
        verbose_name_plural = '场地预约'
    
    def __str__(self):
        return f"{self.member.user.username} - {self.venue.name} - {self.start_time}"


# ==================== 赛事管理模块 ====================

class Event(models.Model):
    """赛事表"""
    TYPE_CHOICES = [
        ('3v3', '3v3篮球赛'),
        ('5v5', '5v5篮球赛'),
        ('skill', '技巧挑战赛'),
    ]
    STATUS_CHOICES = [
        ('registering', '报名中'),
        ('ongoing', '进行中'),
        ('ended', '已结束'),
    ]
    
    name = models.CharField('赛事名称', max_length=100)
    type = models.CharField('类型', max_length=20, choices=TYPE_CHOICES)
    start_date = models.DateField('开始日期')
    end_date = models.DateField('结束日期')
    location = models.CharField('比赛地点', max_length=100)
    max_teams = models.IntegerField('最多队伍数', default=16)
    registered_teams = models.IntegerField('已报名队伍数', default=0)
    entry_fee = models.DecimalField('报名费', max_digits=10, decimal_places=2, default=0)
    description = models.TextField('赛事描述', blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='registering')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        db_table = 'event'
        verbose_name = '赛事'
        verbose_name_plural = '赛事'
        ordering = ['-start_date'] 
    
    def __str__(self):
        return self.name


class EventRegistration(models.Model):
    """赛事报名表"""
    STATUS_CHOICES = [
        ('registered', '已报名'),
        ('withdrawn', '已退赛'),
    ]
    PAYMENT_CHOICES = [
        ('paid', '已支付'),
        ('unpaid', '未支付'),
    ]
    
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='registrations')
    team_name = models.CharField('队伍名称', max_length=50)
    captain = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='captain_teams')
    members = models.ManyToManyField(Member, related_name='joined_teams', verbose_name='队员')
    registration_time = models.DateTimeField('报名时间', auto_now_add=True)
    payment_status = models.CharField('支付状态', max_length=10, choices=PAYMENT_CHOICES, default='unpaid')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='registered')
    
    class Meta:
        db_table = 'event_registration'
        verbose_name = '赛事报名'
        verbose_name_plural = '赛事报名'
        unique_together = ['event', 'team_name']  # 改为 event + team_name 
    
    def __str__(self):
        return f"{self.team_name} - {self.event.name}"


class Match(models.Model):
    """赛程表"""
    ROUND_CHOICES = [
        ('group', '小组赛'),
        ('quarter', '四分之一决赛'),
        ('semi', '半决赛'),
        ('final', '决赛'),
    ]
    STATUS_CHOICES = [
        ('pending', '未开始'),
        ('ongoing', '进行中'),
        ('ended', '已结束'),
    ]
    
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='matches')
    round = models.CharField('轮次', max_length=20, choices=ROUND_CHOICES)
    team_a = models.CharField('A队名称', max_length=50)
    team_b = models.CharField('B队名称', max_length=50)
    match_time = models.DateTimeField('比赛时间')
    venue = models.CharField('比赛场地', max_length=50)
    score_a = models.IntegerField('A队得分', default=0, null=True, blank=True)
    score_b = models.IntegerField('B队得分', default=0, null=True, blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    
    class Meta:
        db_table = 'match'
        verbose_name = '赛程'
        verbose_name_plural = '赛程'
    
    def __str__(self):
        return f"{self.team_a} vs {self.team_b} - {self.event.name}"


# ==================== 球队管理模块 ====================

class Team(models.Model):
    """球队表"""
    name = models.CharField('球队名称', max_length=50, unique=True)
    coach = models.CharField('主教练', max_length=50, blank=True)  # 主教练姓名
    assistant_coach = models.CharField('助理教练', max_length=50, blank=True)  # 助理教练
    establish_date = models.DateField('成立日期', blank=True, null=True)
    logo = models.CharField('队徽URL', max_length=200, blank=True)
    description = models.TextField('球队描述', blank=True)
    status = models.CharField('状态', max_length=20, default='active')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        db_table = 'team'
        verbose_name = '球队'
        verbose_name_plural = '球队'
    
    def __str__(self):
        return self.name


# ==================== 球员数据统计模块（修改） ====================

class Player(models.Model):
    """球员表（增加球队关联）"""
    POSITION_CHOICES = [
        ('PG', '控球后卫'),
        ('SG', '得分后卫'),
        ('SF', '小前锋'),
        ('PF', '大前锋'),
        ('C', '中锋'),
    ]
    
    member = models.OneToOneField(Member, on_delete=models.CASCADE, related_name='player', null=True, blank=True)
    team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name='players')
    name = models.CharField('球员姓名', max_length=50)
    jersey_number = models.IntegerField('球衣号码', validators=[MinValueValidator(0), MaxValueValidator(99)])
    position = models.CharField('位置', max_length=10, choices=POSITION_CHOICES)
    height = models.IntegerField('身高（cm）', validators=[MinValueValidator(100), MaxValueValidator(230)])
    weight = models.IntegerField('体重（kg）', validators=[MinValueValidator(40), MaxValueValidator(150)])
    is_active = models.BooleanField('是否活跃', default=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        db_table = 'player'
        verbose_name = '球员'
        verbose_name_plural = '球员'
    
    def __str__(self):
        return self.name
    
    
class PlayerStat(models.Model):

    
    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name='stats')
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name='stats')
    minutes = models.IntegerField('上场时间（分钟）', default=0)
    points = models.IntegerField('得分', default=0)
    rebounds = models.IntegerField('篮板', default=0)
    assists = models.IntegerField('助攻', default=0)
    steals = models.IntegerField('抢断', default=0)
    blocks = models.IntegerField('盖帽', default=0)
    turnovers = models.IntegerField('失误', default=0)
    fg_made = models.IntegerField('投篮命中数', default=0)
    fg_attempted = models.IntegerField('投篮出手数', default=0)
    three_made = models.IntegerField('三分命中数', default=0)
    ft_made = models.IntegerField('罚球命中数', default=0)
        
    class Meta:
        db_table = 'player_stat'
        verbose_name = '比赛数据'
        verbose_name_plural = '比赛数据'
        unique_together = ['player', 'match']
        
    def __str__(self):
            return f"{self.player.name} - {self.points}分"  

# ==================== 教练管理模块 ====================

class Coach(models.Model):
    """教练表"""
    ROLE_CHOICES = [
        ('head', '主教练'),
        ('assistant', '助理教练'),
        ('fitness', '体能教练'),
        ('youth', '青训教练'),
    ]
    STATUS_CHOICES = [
        ('active', '在职'),
        ('inactive', '离职'),
    ]
    
    # 关联会员（可选，教练可以是会员）
    member = models.OneToOneField(
        'Member', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='coach_profile'
    )
    
    name = models.CharField('姓名', max_length=50)
    phone = models.CharField('手机号', max_length=11, blank=True)
    avatar = models.CharField('头像URL', max_length=200, blank=True)
    role = models.CharField('角色', max_length=20, choices=ROLE_CHOICES, default='assistant')
    specialty = models.CharField('专长', max_length=100, blank=True)
    experience = models.IntegerField('从业年限', default=0)
    bio = models.TextField('简介', blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        db_table = 'coach'
        verbose_name = '教练'
        verbose_name_plural = '教练'
    
    def __str__(self):
        return f"{self.name} ({self.get_role_display()})"

# ==================== 支付记录模块 ====================

class Payment(models.Model):
    """支付记录表"""
    TYPE_CHOICES = [
        ('course', '课程'),
        ('venue', '场地'),
        ('event', '赛事'),
        ('recharge', '充值'),
    ]
    METHOD_CHOICES = [
        ('wechat', '微信支付'),
        ('alipay', '支付宝'),
        ('cash', '现金'),
    ]
    STATUS_CHOICES = [
        ('success', '成功'),
        ('failed', '失败'),
    ]
    
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField('金额', max_digits=10, decimal_places=2)
    type = models.CharField('类型', max_length=20, choices=TYPE_CHOICES)
    related_id = models.IntegerField('关联记录ID', help_text='对应课程/场地/赛事/充值的ID')
    payment_method = models.CharField('支付方式', max_length=20, choices=METHOD_CHOICES)
    status = models.CharField('状态', max_length=10, choices=STATUS_CHOICES, default='success')
    created_at = models.DateTimeField('支付时间', auto_now_add=True)
    
    class Meta:
        db_table = 'payment'
        verbose_name = '支付记录'
        verbose_name_plural = '支付记录'
    
    def __str__(self):
        return f"{self.member.user.username} - {self.amount}元 - {self.get_type_display()}"


# ==================== 视频分析模块 ====================

class VideoAnalysis(models.Model):
    """视频分析记录"""
    STATUS_CHOICES = [
        ('uploaded', '已上传'),
        ('processing', '分析中'),
        ('completed', '已完成'),
        ('failed', '分析失败'),
    ]
    
    match = models.ForeignKey('Match', on_delete=models.CASCADE, related_name='video_analyses')
    video_file = models.FileField('视频文件', upload_to='videos/', null=True, blank=True)
    original_filename = models.CharField('原始文件名', max_length=255)
    file_size = models.IntegerField('文件大小(字节)', default=0)
    duration = models.FloatField('视频时长(秒)', null=True, blank=True)
    resolution = models.CharField('分辨率', max_length=20, null=True, blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='uploaded')
    detection_results = models.JSONField('检测结果', null=True, blank=True)
    analysis_result = models.JSONField('分析结果', null=True, blank=True)
    task_id = models.CharField('任务ID', max_length=100, null=True, blank=True)
    cloud_storage_url = models.URLField('云存储URL', max_length=500, null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='video_analyses')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    completed_at = models.DateTimeField('完成时间', null=True, blank=True)
    
    class Meta:
        db_table = 'video_analysis'
        verbose_name = '视频分析'
        verbose_name_plural = '视频分析'
    
    def __str__(self):
        return f"{self.match.event.name} - {self.match.team_a} vs {self.match.team_b}"


class VideoClipAnalysis(models.Model):
    """视频片段分析记录"""
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('failed', '失败'),
    ]

    source_video_analysis = models.ForeignKey(
        VideoAnalysis,
        on_delete=models.CASCADE,
        related_name='clip_analyses',
        verbose_name='原始整场视频分析',
    )
    start_time = models.FloatField('片段开始时间(秒)')
    end_time = models.FloatField('片段结束时间(秒)')
    duration = models.FloatField('片段时长(秒)', default=0)
    clip_file = models.FileField('片段视频文件', upload_to='videos/clips/', null=True, blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    detection_results = models.JSONField('检测结果', null=True, blank=True)
    analysis_result = models.JSONField('分析结果', null=True, blank=True)
    failure_reason = models.TextField('失败原因', blank=True, default='')
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='video_clip_analyses')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    completed_at = models.DateTimeField('完成时间', null=True, blank=True)

    class Meta:
        db_table = 'video_clip_analysis'
        verbose_name = '视频片段分析'
        verbose_name_plural = '视频片段分析'
        ordering = ['-created_at']

    def __str__(self):
        return (
            f"Clip {self.start_time:.1f}s-{self.end_time:.1f}s "
            f"for VideoAnalysis #{self.source_video_analysis_id}"
        )
