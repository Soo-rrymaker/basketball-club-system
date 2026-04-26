"""
视频分析异步任务
"""
import os
import time
import logging
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from .models import VideoAnalysis, VideoClipAnalysis
from .cloud_storage import cloud_storage_service
from .video_analysis.result_formatter import format_analysis_result

logger = logging.getLogger(__name__)


def _make_json_safe(value):
    """将调试 metadata 转成可落入 JSONField 的安全结构。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {
            str(key): _make_json_safe(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_make_json_safe(item) for item in value]
    return str(value)


def _build_analyzer_config(video_info):
    """根据视频规模生成保守的真实分析配置。"""
    file_size_mb = float((video_info or {}).get('file_size_mb') or 0)
    duration = float((video_info or {}).get('duration') or 0)

    frame_interval = 1
    batch_size = 10
    sampling_mode = 'full_frame'

    if file_size_mb >= 2000 or duration >= 3600:
        frame_interval = 100000
        batch_size = 2
        sampling_mode = 'extreme_sampling'
    elif file_size_mb >= 500 or duration >= 1800:
        frame_interval = 30000
        batch_size = 2
        sampling_mode = 'very_large_video'
    elif file_size_mb >= 200 or duration >= 600:
        frame_interval = 5000
        batch_size = 4
        sampling_mode = 'large_video'
    elif file_size_mb >= 100 or duration >= 180:
        frame_interval = 300
        batch_size = 6
        sampling_mode = 'medium_video'

    return {
        'video_processor': {
            'frame_interval': frame_interval,
        },
        'analysis': {
            'batch_size': batch_size,
            'save_results': False,
            'visualize': False,
            'save_video': False,
        },
        'detector': {
            'device': 'cpu',
        },
        'runtime': {
            'sampling_mode': sampling_mode,
        },
    }


def _normalize_video_info(video_info, video_analysis):
    """标准化视频信息，确保采样策略在元信息缺失时仍可用。"""
    normalized = dict(video_info or {}) if isinstance(video_info, dict) else {}
    file_size_bytes = getattr(video_analysis, 'file_size', 0) or 0

    if not normalized.get('file_size_mb') and file_size_bytes:
        normalized['file_size_mb'] = round(file_size_bytes / 1024 / 1024, 2)

    if normalized.get('success') is False:
        normalized['metadata_probe_failed'] = True
        normalized.setdefault('duration', getattr(video_analysis, 'duration', 0) or 0)
        normalized.setdefault('resolution', getattr(video_analysis, 'resolution', '') or '')

    return normalized

def _build_clip_analyzer_config(clip_duration, clip_video_info=None):
    """为短片段生成更密集的分析配置。"""
    clip_duration = float(clip_duration or 0)
    frame_interval = 1
    batch_size = 10
    sampling_mode = 'clip_dense'

    if clip_duration > 60:
        frame_interval = 5
        batch_size = 8
        sampling_mode = 'clip_medium_dense'
    elif clip_duration > 30:
        frame_interval = 2
        batch_size = 8
        sampling_mode = 'clip_balanced_dense'

    return {
        'video_processor': {
            'frame_interval': frame_interval,
        },
        'analysis': {
            'batch_size': batch_size,
            'save_results': False,
            'visualize': False,
            'save_video': False,
        },
        'detector': {
            'device': 'cpu',
        },
        'runtime': {
            'sampling_mode': sampling_mode,
            'clip_duration': clip_duration,
            'mode': 'clip_analysis',
        },
    }


def _to_media_relative_path(file_path):
    """将绝对文件路径转换为 FileField 可保存的 MEDIA_ROOT 相对路径。"""
    if not file_path:
        return ''

    try:
        return str(Path(file_path).resolve().relative_to(Path(settings.MEDIA_ROOT).resolve())).replace(os.sep, '/')
    except Exception:
        return ''


def analyze_video(video_analysis_id):
    """
    异步分析视频任务
    """
    try:
        video_analysis = VideoAnalysis.objects.get(id=video_analysis_id)
        processing_started_at = timezone.now()
        compression_applied = False
        cloud_upload_succeeded = False
        fallback_reason = ''
        
        # 更新状态为处理中
        video_analysis.status = 'processing'
        video_analysis.save()
        
        logger.info(
            "开始分析视频: id=%s, file=%s",
            video_analysis_id,
            video_analysis.video_file.name,
        )
        
        # 步骤0: 智能压缩视频
        logger.info("步骤0: 智能压缩视频")
        video_path = video_analysis.video_file.path
        video_info = {}
        try:
            from .video_compression import video_compression_service
            
            # 获取视频信息
            video_info = video_compression_service.get_video_info(video_path)
            video_info = _normalize_video_info(video_info, video_analysis)
            logger.info(f"视频信息: {video_info}")
            
            # 根据文件大小决定压缩质量
            file_size_mb = video_info.get('file_size_mb', 0)
            if file_size_mb > 500:  # 大于500MB，使用高压缩
                quality = 'low'
            elif file_size_mb > 200:  # 200-500MB，使用中等压缩
                quality = 'medium'
            elif file_size_mb > 100:  # 100-200MB，使用高质量压缩
                quality = 'high'
            else:  # 小于100MB，使用非常高压缩
                quality = 'very_high'
            
            # 压缩视频
            compression_result = video_compression_service.compress_video(
                video_path, 
                quality=quality,
                target_size_mb=min(200, file_size_mb * 0.5)  # 目标大小为原大小的一半，最大200MB
            )
            
            if compression_result['success']:
                logger.info(f"视频压缩成功: {compression_result['message']}")
                # 使用压缩后的视频进行分析
                video_path = compression_result['output_path']
                compression_applied = True
            else:
                logger.warning(f"视频压缩失败，使用原始视频: {compression_result.get('error', '未知错误')}")
                
        except Exception as e:
            logger.warning(f"视频压缩失败，继续使用原始视频: {str(e)}")
        
        # 步骤1: 上传到云存储
        logger.info("步骤1: 上传到云存储")
        try:
            upload_result = cloud_storage_service.upload_video(video_path, video_analysis_id)
            logger.info(f"云存储上传成功: {upload_result}")
            cloud_upload_succeeded = True
        except Exception as e:
            logger.warning(f"云存储上传失败，继续本地处理: {str(e)}")
        
        # 使用实际的视频分析算法
        analyzer_runtime_metadata = {}
        analyzer = None
        analyzer_config = _build_analyzer_config(video_info)
        try:
            # 导入视频分析模块
            from .video_analysis.analyzer import BasketballAnalyzer
            
            logger.info("开始实际视频分析，配置: %s", analyzer_config.get('runtime', {}))
            
            # 创建分析器实例
            analyzer = BasketballAnalyzer(config=analyzer_config)
            
            # 初始化组件
            analyzer.initialize_components()
            
            # 分析视频
            logger.info(f"分析视频: {video_path}")
            success = analyzer.analyze_video(video_path)
            
            if success:
                # 获取实际的分析结果
                results = analyzer.get_analysis_results()
                analysis_video_info = results.get('video_info') or {}
                analyzer_runtime_metadata = (
                    analyzer.get_runtime_metadata()
                    if hasattr(analyzer, 'get_runtime_metadata')
                    else {}
                )
                
                # 转换为系统需要的格式
                analysis_result = _generate_analysis_result(
                    results,
                    video_analysis,
                    runtime_metadata=analyzer_runtime_metadata,
                )
                if not _is_valid_analysis_result(analysis_result):
                    raise ValueError("真实分析结果为空或无效，已切换到回退结果")
                analysis_result = _attach_result_metadata(
                    analysis_result,
                    source='real',
                    fallback_used=False,
                    completed_at=timezone.now(),
                    processing_started_at=processing_started_at,
                    stage='completed',
                    pipeline_metadata={
                        'video_analysis_id': video_analysis_id,
                        'compression_applied': compression_applied,
                        'cloud_upload_succeeded': cloud_upload_succeeded,
                        'video_path_changed': video_path != video_analysis.video_file.path,
                        'sampling_mode': analyzer_config.get('runtime', {}).get('sampling_mode'),
                        'frame_interval': analyzer_config.get('video_processor', {}).get('frame_interval'),
                        'batch_size': analyzer_config.get('analysis', {}).get('batch_size'),
                    },
                    analyzer_metadata=analyzer_runtime_metadata,
                )
                
                # 更新状态为完成
                video_analysis.status = 'completed'
                video_analysis.duration = (
                    analysis_video_info.get('duration')
                    or video_info.get('duration')
                    or video_analysis.duration
                )
                video_analysis.resolution = (
                    analysis_video_info.get('resolution')
                    or video_info.get('resolution')
                    or video_analysis.resolution
                )
                video_analysis.completed_at = timezone.now()
                video_analysis.detection_results = analysis_result
                video_analysis.analysis_result = analysis_result  # 同时保存到两个字段
                
                logger.info(
                    "视频分析成功完成: id=%s, players=%s, actions=%s",
                    video_analysis_id,
                    analysis_result.get('player_count', 0),
                    analysis_result.get('action_count', 0),
                )
            else:
                logger.error("视频分析失败")
                raise Exception("视频分析失败")
                
        except Exception as e:
            fallback_reason = str(e)
            if analyzer and hasattr(analyzer, 'get_runtime_metadata'):
                try:
                    analyzer_runtime_metadata = analyzer.get_runtime_metadata() or analyzer_runtime_metadata
                except Exception as metadata_error:
                    logger.warning("获取分析器运行元数据失败: %s", metadata_error)
            logger.error(f"视频分析过程中发生错误: {str(e)}")
            # 如果实际分析失败，回退到模拟分析
            logger.warning("回退到模拟分析")
            video_analysis.status = 'completed'
            video_analysis.duration = video_info.get('duration') or video_analysis.duration
            video_analysis.resolution = video_info.get('resolution') or video_analysis.resolution
            video_analysis.completed_at = timezone.now()
            simulated_result = _generate_simulated_result(video_analysis)
            simulated_result = _attach_result_metadata(
                simulated_result,
                source='fallback',
                fallback_used=True,
                failure_reason=str(e),
                completed_at=video_analysis.completed_at,
                processing_started_at=processing_started_at,
                stage='fallback_completed',
                pipeline_metadata={
                    'video_analysis_id': video_analysis_id,
                    'compression_applied': compression_applied,
                    'cloud_upload_succeeded': cloud_upload_succeeded,
                    'video_path_changed': video_path != video_analysis.video_file.path,
                    'sampling_mode': analyzer_config.get('runtime', {}).get('sampling_mode'),
                    'frame_interval': analyzer_config.get('video_processor', {}).get('frame_interval'),
                    'batch_size': analyzer_config.get('analysis', {}).get('batch_size'),
                    'fallback_trigger': 'real_analysis_exception_or_invalid_result',
                },
                analyzer_metadata=analyzer_runtime_metadata,
            )
            video_analysis.detection_results = simulated_result
            video_analysis.analysis_result = simulated_result
        
        video_analysis.save()
        logger.info(
            "视频分析完成: id=%s, source=%s, fallback=%s, reason=%s",
            video_analysis_id,
            video_analysis.detection_results.get('source', ''),
            video_analysis.detection_results.get('fallback_used', False),
            fallback_reason,
        )
        
        return True
        
    except VideoAnalysis.DoesNotExist:
        logger.error(f"视频分析记录不存在: {video_analysis_id}")
        return False
    except Exception as e:
        logger.error(f"视频分析失败: {str(e)}")
        
        # 更新状态为失败
        try:
            video_analysis = VideoAnalysis.objects.get(id=video_analysis_id)
            video_analysis.status = 'failed'
            video_analysis.completed_at = timezone.now()
            video_analysis.save()
        except:
            pass
            
        return False

def _generate_analysis_result(analysis_results, video_analysis, runtime_metadata=None):
    """
    将真实分析器输出统一交给结果适配层处理。

    这里保留同名函数，避免影响现有任务主流程调用入口。
    """
    try:
        payload = dict(analysis_results or {}) if isinstance(analysis_results, dict) else analysis_results
        if isinstance(payload, dict) and runtime_metadata:
            payload['runtime_metadata'] = _make_json_safe(runtime_metadata)
        return format_analysis_result(payload, video_analysis=video_analysis)
    except Exception as e:
        logger.error(f"结果适配失败: {str(e)}")
        return _generate_simulated_result(video_analysis)


def _attach_result_metadata(
    result,
    source,
    fallback_used,
    completed_at,
    failure_reason=None,
    processing_started_at=None,
    stage='completed',
    pipeline_metadata=None,
    analyzer_metadata=None,
):
    """为分析结果补充统一的来源与调试元数据。"""
    if not isinstance(result, dict):
        return result
 
    completed_at_value = completed_at.isoformat() if completed_at else None
    processing_started_at_value = (
        processing_started_at.isoformat() if processing_started_at else None
    )
    metadata = {
        'source': source,
        'fallback_used': fallback_used,
        'stage': stage,
        'processing_started_at': processing_started_at_value,
        'completed_at': completed_at_value,
        'failure_reason': failure_reason or '',
        'pipeline': _make_json_safe(pipeline_metadata or {}),
        'analyzer': _make_json_safe(analyzer_metadata or {}),
    }
 
    result['source'] = source
    result['fallback_used'] = fallback_used
    result['stage'] = stage
    result['processing_started_at'] = processing_started_at_value
    result['completed_at'] = completed_at_value
    result['failure_reason'] = failure_reason or ''
    result['metadata'] = metadata
    return result


def _is_valid_analysis_result(result):
    """判断格式化后的真实分析结果是否有效。"""
    if not isinstance(result, dict):
        return False

    player_count = int(result.get('player_count') or 0)
    action_count = int(result.get('action_count') or 0)
    player_stats = result.get('player_stats') or []
    team_stats = result.get('team_stats') or {}
    team_a = team_stats.get('team_a') or {}
    team_b = team_stats.get('team_b') or {}

    has_team_totals = any(
        int(team_a.get(key) or 0) > 0 or int(team_b.get(key) or 0) > 0
        for key in ['points', 'rebounds', 'assists', 'steals', 'blocks']
    )

    return bool(player_count > 0 or action_count > 0 or player_stats or has_team_totals)

def _generate_simulated_result(video_analysis):
    """
    生成模拟分析结果（回退方案）
    注意：返回的数据结构需要与前端期望的格式匹配
    """
    # 计算关键指标
    player_stats = [
        {
            'player_number': 23,
            'player_name': 'Player A',
            'team': 'team_a',
            'points': 18,
            'rebounds': 8,
            'assists': 5,
            'steals': 2,
            'blocks': 1,
            'field_goal_made': 7,
            'field_goal_attempted': 15,
            'three_point_made': 2,
            'three_point_attempted': 6,
            'free_throw_made': 2,
            'free_throw_attempted': 3
        },
        {
            'player_number': 11,
            'player_name': 'Player B',
            'team': 'team_a',
            'points': 12,
            'rebounds': 5,
            'assists': 7,
            'steals': 3,
            'blocks': 0,
            'field_goal_made': 5,
            'field_goal_attempted': 11,
            'three_point_made': 1,
            'three_point_attempted': 4,
            'free_throw_made': 1,
            'free_throw_attempted': 2
        },
        {
            'player_number': 7,
            'player_name': 'Player C',
            'team': 'team_b',
            'points': 15,
            'rebounds': 6,
            'assists': 4,
            'steals': 1,
            'blocks': 2,
            'field_goal_made': 6,
            'field_goal_attempted': 14,
            'three_point_made': 1,
            'three_point_attempted': 5,
            'free_throw_made': 2,
            'free_throw_attempted': 3
        }
    ]
    
    # 计算关键统计数据
    max_points = max(p['points'] for p in player_stats)
    max_assists = max(p['assists'] for p in player_stats)
    max_rebounds = max(p['rebounds'] for p in player_stats)
    
    # 计算团队统计数据
    team_a_stats = {
        'points': 45,
        'field_goal_percentage': 42.3,
        'three_point_percentage': 35.6,
        'free_throw_percentage': 78.9,
        'rebounds': 28,
        'assists': 15,
        'turnovers': 8,
        'steals': 6,
        'blocks': 3
    }
    
    team_b_stats = {
        'points': 38,
        'field_goal_percentage': 38.7,
        'three_point_percentage': 32.1,
        'free_throw_percentage': 72.4,
        'rebounds': 24,
        'assists': 12,
        'turnovers': 10,
        'steals': 4,
        'blocks': 2
    }
    
    # 计算团队平均命中率
    team_field_goal_percentage = (team_a_stats['field_goal_percentage'] + team_b_stats['field_goal_percentage']) / 200
    three_point_percentage = (team_a_stats['three_point_percentage'] + team_b_stats['three_point_percentage']) / 200
    total_turnovers = team_a_stats['turnovers'] + team_b_stats['turnovers']
    
    # 动作识别统计
    actions_recognized = {
        'shooting': 25,
        'passing': 42,
        'dribbling': 68,
        'rebounding': 12,
        'defense': 31
    }
    total_actions = sum(actions_recognized.values())
    
    return {
        # 基础统计
        'player_count': 10,
        'action_count': total_actions,
        'accuracy': 0.85,
        
        # 关键指标
        'max_points': max_points,
        'max_assists': max_assists,
        'max_rebounds': max_rebounds,
        'team_field_goal_percentage': team_field_goal_percentage,
        'three_point_percentage': three_point_percentage,
        'turnovers': total_turnovers,
        
        # 详细数据
        'player_stats': player_stats,
        'team_stats': {
            'team_a': team_a_stats,
            'team_b': team_b_stats
        },
        'actions_recognized': actions_recognized,
        
        # 分析摘要
        'analysis_summary': {
            'key_insights': [
                'Team A在三分球命中率上表现更好',
                'Player A是本场比赛的MVP，贡献了18分8篮板',
                'Team B在篮板球争夺上需要加强',
                '比赛节奏较快，双方都有较多快攻机会'
            ],
            'recommendations': [
                'Team A可以加强内线防守',
                'Team B需要提高三分球稳定性',
                '双方都需要减少失误',
                '建议增加快攻训练'
            ]
        },
        
        # 原始数据（保持向后兼容）
        'total_frames': 1800,
        'duration_seconds': 60,
        'players_detected': 10
    }

def analyze_video_clip(clip_analysis_id):
    """
    片段分析任务：
    原视频截片 -> 片段分析 -> 保存结构化结果。
    """
    try:
        clip_analysis = VideoClipAnalysis.objects.select_related(
            'source_video_analysis',
            'source_video_analysis__match',
            'source_video_analysis__match__event',
        ).get(id=clip_analysis_id)
        source_video_analysis = clip_analysis.source_video_analysis
        processing_started_at = timezone.now()

        clip_analysis.status = 'processing'
        clip_analysis.failure_reason = ''
        clip_analysis.save(update_fields=['status', 'failure_reason', 'updated_at'])

        if not source_video_analysis.video_file:
            raise ValueError('source_video_missing')

        from .video_compression import video_compression_service
        from .video_analysis.analyzer import BasketballAnalyzer

        source_video_path = source_video_analysis.video_file.path
        clip_result = video_compression_service.extract_clip(
            source_video_path,
            clip_analysis.start_time,
            clip_analysis.end_time,
        )
        if not clip_result.get('success'):
            raise ValueError(clip_result.get('error') or clip_result.get('message') or 'clip_extraction_failed')

        clip_output_path = clip_result.get('output_path') or ''
        if not clip_output_path:
            raise ValueError('clip_output_missing')

        clip_relative_path = _to_media_relative_path(clip_output_path)
        if not clip_relative_path:
            raise ValueError('clip_output_not_in_media_root')

        clip_analysis.clip_file.name = clip_relative_path
        clip_analysis.duration = float(clip_result.get('duration') or (clip_analysis.end_time - clip_analysis.start_time))
        clip_analysis.save(update_fields=['clip_file', 'duration', 'updated_at'])

        clip_video_info = video_compression_service.get_video_info(clip_output_path)
        analyzer_config = _build_clip_analyzer_config(
            clip_analysis.duration,
            clip_video_info=clip_video_info,
        )

        analyzer = BasketballAnalyzer(config=analyzer_config)
        analyzer.initialize_components()
        success = analyzer.analyze_video(clip_output_path)
        if not success:
            raise ValueError('clip_analysis_failed')

        results = analyzer.get_analysis_results()
        analyzer_runtime_metadata = (
            analyzer.get_runtime_metadata()
            if hasattr(analyzer, 'get_runtime_metadata')
            else {}
        )

        analysis_result = _generate_analysis_result(
            results,
            source_video_analysis,
            runtime_metadata=analyzer_runtime_metadata,
        )
        if not _is_valid_analysis_result(analysis_result):
            raise ValueError('clip_analysis_result_invalid')

        completed_at = timezone.now()
        analysis_result = _attach_result_metadata(
            analysis_result,
            source='real',
            fallback_used=False,
            completed_at=completed_at,
            processing_started_at=processing_started_at,
            stage='completed',
            pipeline_metadata={
                'mode': 'clip_analysis',
                'source_video_analysis_id': source_video_analysis.id,
                'clip_analysis_id': clip_analysis.id,
                'clip_start_time': clip_analysis.start_time,
                'clip_end_time': clip_analysis.end_time,
                'clip_duration': clip_analysis.duration,
                'sampling_mode': analyzer_config.get('runtime', {}).get('sampling_mode'),
                'frame_interval': analyzer_config.get('video_processor', {}).get('frame_interval'),
                'batch_size': analyzer_config.get('analysis', {}).get('batch_size'),
            },
            analyzer_metadata=analyzer_runtime_metadata,
        )

        clip_analysis.status = 'completed'
        clip_analysis.completed_at = completed_at
        clip_analysis.detection_results = analysis_result
        clip_analysis.analysis_result = analysis_result
        clip_analysis.failure_reason = ''
        clip_analysis.save()

        logger.info(
            "片段分析完成: clip_id=%s, source_video_id=%s, start=%s, end=%s, actions=%s",
            clip_analysis.id,
            source_video_analysis.id,
            clip_analysis.start_time,
            clip_analysis.end_time,
            analysis_result.get('action_count', 0),
        )
        return True
    except VideoClipAnalysis.DoesNotExist:
        logger.error("片段分析记录不存在: %s", clip_analysis_id)
        return False
    except Exception as e:
        logger.error("片段分析失败: clip_id=%s, error=%s", clip_analysis_id, e)
        try:
            clip_analysis = VideoClipAnalysis.objects.get(id=clip_analysis_id)
            clip_analysis.status = 'failed'
            clip_analysis.failure_reason = str(e)
            clip_analysis.completed_at = timezone.now()
            clip_analysis.save(update_fields=['status', 'failure_reason', 'completed_at', 'updated_at'])
        except Exception:
            pass
        return False


def process_video_clip_async(clip_analysis_id):
    """片段分析任务包装函数，当前先同步执行。"""
    return analyze_video_clip(clip_analysis_id)


def process_video_async(video_analysis_id):
    """
    异步处理视频的包装函数
    在实际部署中，这里应该调用Celery任务
    """
    # 这里可以集成Celery或线程池
    # 为了简化，我们直接调用同步函数
    # 在实际项目中，应该使用: analyze_video.delay(video_analysis_id)
    return analyze_video(video_analysis_id)
