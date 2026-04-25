"""
视频压缩服务
支持智能压缩、格式转换、质量优化等功能
"""
import os
import logging
import subprocess
import shutil
import json
from django.conf import settings

logger = logging.getLogger(__name__)

class VideoCompressionService:
    """视频压缩服务"""
    
    def __init__(self):
        """初始化视频压缩服务"""
        self.supported_formats = ['mp4', 'avi', 'mov', 'mkv', 'flv', 'wmv']
        self.default_quality = 'medium'
        self.ffmpeg_binary = getattr(settings, 'FFMPEG_BINARY', 'ffmpeg')
        self.ffprobe_binary = getattr(settings, 'FFPROBE_BINARY', 'ffprobe')

    def _resolve_binary(self, binary_name):
        if not binary_name:
            return None
        if os.path.isabs(binary_name) and os.path.exists(binary_name):
            return binary_name
        resolved = shutil.which(binary_name)
        if resolved:
            return resolved
        if os.path.exists(binary_name):
            return binary_name
        return None

    def _get_ffmpeg_binary(self):
        return self._resolve_binary(self.ffmpeg_binary)

    def _get_ffprobe_binary(self):
        return self._resolve_binary(self.ffprobe_binary)

    def _remove_output_if_exists(self, output_path):
        """删除残留输出文件，避免误复用坏文件。"""
        try:
            if output_path and os.path.exists(output_path):
                os.remove(output_path)
        except OSError as e:
            logger.warning(f"删除输出文件失败: {output_path}, error={e}")

    def _validate_video_file(self, path):
        """
        使用 ffprobe 校验视频文件是否有效。
        """
        if not path:
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': 'missing_path'
            }

        if not os.path.exists(path):
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': 'file_not_found'
            }

        try:
            if os.path.getsize(path) <= 0:
                return {
                    'valid': False,
                    'duration': None,
                    'codec': None,
                    'error': 'empty_file'
                }
        except OSError as e:
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': f'file_size_error: {e}'
            }

        ffprobe_binary = self._get_ffprobe_binary()
        if not ffprobe_binary:
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': 'ffprobe_not_found'
            }

        cmd = [
            ffprobe_binary,
            '-v', 'error',
            '-show_entries', 'format=duration',
            '-show_entries', 'stream=codec_type,codec_name',
            '-of', 'json',
            path
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
        except subprocess.TimeoutExpired:
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': 'ffprobe_timeout'
            }
        except Exception as e:
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': f'ffprobe_execution_error: {e}'
            }

        if result.returncode != 0:
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': result.stderr.strip() or 'ffprobe_failed'
            }

        try:
            info = json.loads(result.stdout or '{}')
        except json.JSONDecodeError as e:
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': f'ffprobe_json_error: {e}'
            }

        streams = info.get('streams', []) or []
        video_streams = [stream for stream in streams if stream.get('codec_type') == 'video']
        if not video_streams:
            return {
                'valid': False,
                'duration': None,
                'codec': None,
                'error': 'missing_video_stream'
            }

        try:
            duration = float((info.get('format', {}) or {}).get('duration', 0) or 0)
        except (TypeError, ValueError):
            duration = 0

        codec = video_streams[0].get('codec_name')
        if duration <= 0:
            return {
                'valid': False,
                'duration': duration,
                'codec': codec,
                'error': 'invalid_duration'
            }

        return {
            'valid': True,
            'duration': duration,
            'codec': codec,
            'error': ''
        }
        
    def compress_video(self, input_path, output_path=None, quality='medium', target_size_mb=None):
        """
        压缩视频文件
        
        Args:
            input_path: 输入视频文件路径
            output_path: 输出视频文件路径（可选）
            quality: 压缩质量，可选值：low, medium, high, very_high
            target_size_mb: 目标文件大小（MB），可选
            
        Returns:
            dict: 压缩结果信息
        """
        try:
            # 检查输入文件
            if not os.path.exists(input_path):
                raise FileNotFoundError(f"输入文件不存在: {input_path}")
            
            # 获取文件信息
            file_size_mb = os.path.getsize(input_path) / (1024 * 1024)
            logger.info(f"开始压缩视频: {input_path} ({file_size_mb:.2f} MB)")
            
            # 设置输出路径
            if output_path is None:
                output_path = self._generate_output_path(input_path, quality)
            
            # 根据质量设置压缩参数
            compression_params = self._get_compression_params(quality, target_size_mb, file_size_mb)
            
            # 执行压缩
            success = self._execute_compression(input_path, output_path, compression_params)
            
            if success:
                # 获取压缩后文件信息
                compressed_size_mb = os.path.getsize(output_path) / (1024 * 1024)
                compression_ratio = (1 - compressed_size_mb / file_size_mb) * 100
                
                result = {
                    'success': True,
                    'input_path': input_path,
                    'output_path': output_path,
                    'original_size_mb': round(file_size_mb, 2),
                    'compressed_size_mb': round(compressed_size_mb, 2),
                    'compression_ratio': round(compression_ratio, 2),
                    'quality': quality,
                    'message': f'视频压缩成功，压缩率: {compression_ratio:.1f}%'
                }
                
                logger.info(f"视频压缩成功: {result['message']}")
                return result
            else:
                raise Exception("视频压缩失败")
                
        except Exception as e:
            logger.error(f"视频压缩失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'message': f'视频压缩失败: {str(e)}'
            }
    
    def _generate_output_path(self, input_path, quality):
        """生成输出文件路径"""
        dir_name = os.path.dirname(input_path)
        file_name = os.path.basename(input_path)
        name, ext = os.path.splitext(file_name)
        
        # 添加质量后缀
        output_file = f"{name}_{quality}{ext}"
        return os.path.join(dir_name, 'compressed', output_file)
    
    def _get_compression_params(self, quality, target_size_mb, original_size_mb):
        """获取压缩参数"""
        params = {
            'crf': 23,  # 默认CRF值
            'preset': 'medium',
            'video_bitrate': None,
            'audio_bitrate': '128k',
            'resolution': None
        }
        
        # 根据质量设置参数
        if quality == 'low':
            params['crf'] = 28
            params['preset'] = 'ultrafast'
            params['audio_bitrate'] = '64k'
        elif quality == 'medium':
            params['crf'] = 23
            params['preset'] = 'medium'
            params['audio_bitrate'] = '128k'
        elif quality == 'high':
            params['crf'] = 18
            params['preset'] = 'slow'
            params['audio_bitrate'] = '192k'
        elif quality == 'very_high':
            params['crf'] = 14
            params['preset'] = 'veryslow'
            params['audio_bitrate'] = '256k'
        
        # 如果指定了目标大小，计算比特率
        if target_size_mb and target_size_mb < original_size_mb:
            # 简单估算视频比特率（假设音频占10%）
            target_bitrate_kbps = int((target_size_mb * 8 * 1024) / (original_size_mb / file_size_mb * 0.9))
            params['video_bitrate'] = f"{target_bitrate_kbps}k"
            params['crf'] = None  # 使用比特率模式时禁用CRF
        
        return params
    
    def _execute_compression(self, input_path, output_path, params):
        """执行视频压缩"""
        try:
            # 确保输出目录存在
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            # 构建FFmpeg命令
            ffmpeg_binary = self._get_ffmpeg_binary()
            if not ffmpeg_binary:
                logger.error("FFmpeg 不可用，请检查 FFMPEG_BINARY 或系统 PATH 配置")
                return False

            cmd = [ffmpeg_binary, '-i', input_path]
            
            # 添加视频编码参数
            if params['video_bitrate']:
                cmd.extend(['-b:v', params['video_bitrate']])
            else:
                cmd.extend(['-crf', str(params['crf'])])
            
            # 添加预设
            cmd.extend(['-preset', params['preset']])
            
            # 添加音频参数
            cmd.extend(['-b:a', params['audio_bitrate']])
            
            # 添加分辨率参数（如果有）
            if params['resolution']:
                cmd.extend(['-vf', f'scale={params["resolution"]}'])
            
            # 添加输出文件
            cmd.extend(['-y', output_path])
            
            # 执行命令
            logger.info(f"执行FFmpeg命令: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5分钟超时
            )
            
            if result.returncode == 0:
                logger.info("FFmpeg命令执行成功")
                return True
            else:
                logger.error(f"FFmpeg命令执行失败: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("视频压缩超时")
            return False
        except Exception as e:
            logger.error(f"执行视频压缩时出错: {str(e)}")
            return False
    
    def convert_format(self, input_path, output_format='mp4', quality='medium'):
        """
        转换视频格式
        
        Args:
            input_path: 输入视频文件路径
            output_format: 输出格式，可选值：mp4, avi, mov, mkv
            quality: 转换质量
            
        Returns:
            dict: 转换结果信息
        """
        try:
            if output_format not in self.supported_formats:
                raise ValueError(f"不支持的输出格式: {output_format}")
            
            # 生成输出路径
            dir_name = os.path.dirname(input_path)
            file_name = os.path.basename(input_path)
            name, _ = os.path.splitext(file_name)
            output_path = os.path.join(dir_name, 'converted', f"{name}.{output_format}")
            
            # 使用压缩功能进行格式转换
            result = self.compress_video(input_path, output_path, quality)
            
            if result['success']:
                result['message'] = f'视频格式转换成功: {output_format}'
                result['output_format'] = output_format
            
            return result
            
        except Exception as e:
            logger.error(f"视频格式转换失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'message': f'视频格式转换失败: {str(e)}'
            }
    
    def optimize_for_web(self, input_path, max_width=1280, max_height=720):
        """
        为Web优化视频
        
        Args:
            input_path: 输入视频文件路径
            max_width: 最大宽度
            max_height: 最大高度
            
        Returns:
            dict: 优化结果信息
        """
        try:
            # 生成输出路径
            dir_name = os.path.dirname(input_path)
            file_name = os.path.basename(input_path)
            ffmpeg_binary = self._get_ffmpeg_binary()
            if not ffmpeg_binary:
                return {
                    'success': False,
                    'error': 'ffmpeg_not_found',
                    'message': 'FFmpeg 不可用，无法生成浏览器兼容的回看视频'
                }
            name, _ = os.path.splitext(file_name)
            output_path = os.path.join(dir_name, 'web_optimized', f"{name}_web.mp4")
            
            # 确保输出目录存在
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            # 构建FFmpeg命令
            cmd = [
                ffmpeg_binary, '-i', input_path,
                '-vf', f'scale=w={max_width}:h={max_height}:force_original_aspect_ratio=decrease',
                '-c:v', 'libx264',
                '-crf', '23',
                '-preset', 'medium',
                '-c:a', 'aac',
                '-b:a', '128k',
                '-movflags', '+faststart',  # 优化Web播放
                '-y', output_path
            ]
            
            # 执行命令
            logger.info(f"执行Web优化命令: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode == 0:
                # 获取文件信息
                original_size = os.path.getsize(input_path)
                optimized_size = os.path.getsize(output_path)
                optimization_ratio = (1 - optimized_size / original_size) * 100
                
                return {
                    'success': True,
                    'input_path': input_path,
                    'output_path': output_path,
                    'original_size_mb': round(original_size / (1024 * 1024), 2),
                    'optimized_size_mb': round(optimized_size / (1024 * 1024), 2),
                    'optimization_ratio': round(optimization_ratio, 2),
                    'resolution': f"{max_width}x{max_height}",
                    'message': f'Web优化成功，优化率: {optimization_ratio:.1f}%'
                }
            else:
                logger.error(f"Web优化失败: {result.stderr}")
                return {
                    'success': False,
                    'error': result.stderr,
                    'message': 'Web优化失败'
                }
                
        except Exception as e:
            logger.error(f"Web优化失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'message': f'Web优化失败: {str(e)}'
            }
    
    def optimize_for_web(self, input_path, max_width=1280, max_height=720):
        """
        生成浏览器可播放的 Web 优化 MP4。
        """
        output_path = ''
        try:
            if not os.path.exists(input_path):
                return {
                    'success': False,
                    'output_path': '',
                    'codec': None,
                    'duration': None,
                    'optimized_size_mb': 0,
                    'message': '源视频文件不存在，无法生成回看视频',
                    'error': 'input_file_not_found'
                }

            dir_name = os.path.dirname(input_path)
            file_name = os.path.basename(input_path)
            ffmpeg_binary = self._get_ffmpeg_binary()
            if not ffmpeg_binary:
                return {
                    'success': False,
                    'output_path': '',
                    'codec': None,
                    'duration': None,
                    'optimized_size_mb': 0,
                    'error': 'ffmpeg_not_found',
                    'message': 'FFmpeg 不可用，无法生成浏览器兼容的回看视频'
                }

            name, _ = os.path.splitext(file_name)
            output_path = os.path.join(dir_name, 'web_optimized', f"{name}_web.mp4")
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            self._remove_output_if_exists(output_path)

            cmd = [
                ffmpeg_binary, '-i', input_path,
                '-map', '0:v:0',
                '-map', '0:a:0?',
                '-vf', f'scale=w={max_width}:h={max_height}:force_original_aspect_ratio=decrease',
                '-c:v', 'libx264',
                '-pix_fmt', 'yuv420p',
                '-profile:v', 'main',
                '-level', '4.0',
                '-crf', '23',
                '-preset', 'medium',
                '-c:a', 'aac',
                '-b:a', '128k',
                '-movflags', '+faststart',
                '-y', output_path
            ]

            logger.info(f"执行Web优化命令: {' '.join(cmd)}")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=1800
            )

            if result.returncode != 0:
                self._remove_output_if_exists(output_path)
                logger.error(f"Web优化失败: {result.stderr}")
                return {
                    'success': False,
                    'output_path': output_path,
                    'codec': None,
                    'duration': None,
                    'optimized_size_mb': 0,
                    'error': result.stderr.strip() or 'ffmpeg_failed',
                    'message': 'Web优化失败'
                }

            validation = self._validate_video_file(output_path)
            if not validation.get('valid'):
                self._remove_output_if_exists(output_path)
                logger.error(f"Web优化输出校验失败: {validation.get('error')}")
                return {
                    'success': False,
                    'output_path': output_path,
                    'codec': validation.get('codec'),
                    'duration': validation.get('duration'),
                    'optimized_size_mb': 0,
                    'message': 'Web优化输出无效，已清理残缺文件',
                    'error': validation.get('error') or 'invalid_optimized_video'
                }

            original_size = os.path.getsize(input_path)
            optimized_size = os.path.getsize(output_path)
            optimization_ratio = (1 - optimized_size / original_size) * 100 if original_size else 0

            return {
                'success': True,
                'input_path': input_path,
                'output_path': output_path,
                'codec': validation.get('codec'),
                'duration': validation.get('duration'),
                'original_size_mb': round(original_size / (1024 * 1024), 2),
                'optimized_size_mb': round(optimized_size / (1024 * 1024), 2),
                'optimization_ratio': round(optimization_ratio, 2),
                'resolution': f"{max_width}x{max_height}",
                'message': f'Web优化成功，优化率: {optimization_ratio:.1f}%',
                'error': ''
            }
        except subprocess.TimeoutExpired:
            self._remove_output_if_exists(output_path)
            logger.error("Web优化超时")
            return {
                'success': False,
                'output_path': output_path,
                'codec': None,
                'duration': None,
                'optimized_size_mb': 0,
                'message': 'Web优化超时，已清理残缺文件',
                'error': 'web_optimization_timeout'
            }
        except Exception as e:
            self._remove_output_if_exists(output_path)
            logger.error(f"Web优化失败: {str(e)}")
            return {
                'success': False,
                'output_path': output_path,
                'codec': None,
                'duration': None,
                'optimized_size_mb': 0,
                'error': str(e),
                'message': f'Web优化失败: {str(e)}'
            }

    def extract_clip(self, input_path, start_time, end_time, output_path=None):
        """
        从原视频截取指定时间段，并直接输出浏览器兼容 MP4。
        """
        final_output_path = output_path or ''
        try:
            if not os.path.exists(input_path):
                return {
                    'success': False,
                    'output_path': '',
                    'codec': None,
                    'duration': None,
                    'optimized_size_mb': 0,
                    'message': '源视频文件不存在，无法截取片段',
                    'error': 'input_file_not_found'
                }

            try:
                start_time = float(start_time)
                end_time = float(end_time)
            except (TypeError, ValueError):
                return {
                    'success': False,
                    'output_path': '',
                    'codec': None,
                    'duration': None,
                    'optimized_size_mb': 0,
                    'message': '片段时间参数无效',
                    'error': 'invalid_time_range'
                }

            if start_time < 0 or end_time <= start_time:
                return {
                    'success': False,
                    'output_path': '',
                    'codec': None,
                    'duration': None,
                    'optimized_size_mb': 0,
                    'message': '片段开始/结束时间不合法',
                    'error': 'invalid_time_range'
                }

            ffmpeg_binary = self._get_ffmpeg_binary()
            if not ffmpeg_binary:
                return {
                    'success': False,
                    'output_path': '',
                    'codec': None,
                    'duration': None,
                    'optimized_size_mb': 0,
                    'message': 'FFmpeg 不可用，无法截取片段',
                    'error': 'ffmpeg_not_found'
                }

            clip_duration = end_time - start_time
            input_dir = os.path.dirname(input_path)
            input_name = os.path.basename(input_path)
            input_stem, _ = os.path.splitext(input_name)

            if not final_output_path:
                safe_start = int(start_time * 1000)
                safe_end = int(end_time * 1000)
                final_output_path = os.path.join(
                    input_dir,
                    'clips',
                    f'{input_stem}_{safe_start}_{safe_end}.mp4'
                )

            os.makedirs(os.path.dirname(final_output_path), exist_ok=True)
            self._remove_output_if_exists(final_output_path)

            cmd = [
                ffmpeg_binary,
                '-ss', str(start_time),
                '-i', input_path,
                '-t', str(clip_duration),
                '-map', '0:v:0',
                '-map', '0:a:0?',
                '-c:v', 'libx264',
                '-pix_fmt', 'yuv420p',
                '-profile:v', 'main',
                '-level', '4.0',
                '-preset', 'medium',
                '-crf', '23',
                '-c:a', 'aac',
                '-b:a', '128k',
                '-movflags', '+faststart',
                '-y',
                final_output_path,
            ]

            logger.info(f"执行片段截取命令: {' '.join(cmd)}")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=1800
            )

            if result.returncode != 0:
                self._remove_output_if_exists(final_output_path)
                logger.error(f"片段截取失败: {result.stderr}")
                return {
                    'success': False,
                    'output_path': final_output_path,
                    'codec': None,
                    'duration': None,
                    'optimized_size_mb': 0,
                    'message': '片段截取失败',
                    'error': result.stderr.strip() or 'ffmpeg_clip_failed'
                }

            validation = self._validate_video_file(final_output_path)
            if not validation.get('valid'):
                self._remove_output_if_exists(final_output_path)
                logger.error(f"片段输出校验失败: {validation.get('error')}")
                return {
                    'success': False,
                    'output_path': final_output_path,
                    'codec': validation.get('codec'),
                    'duration': validation.get('duration'),
                    'optimized_size_mb': 0,
                    'message': '片段文件无效，已清理残缺文件',
                    'error': validation.get('error') or 'invalid_clip_video'
                }

            optimized_size = os.path.getsize(final_output_path)
            return {
                'success': True,
                'input_path': input_path,
                'output_path': final_output_path,
                'codec': validation.get('codec'),
                'duration': validation.get('duration'),
                'optimized_size_mb': round(optimized_size / (1024 * 1024), 2),
                'message': '片段截取成功',
                'error': ''
            }
        except subprocess.TimeoutExpired:
            self._remove_output_if_exists(final_output_path)
            logger.error("片段截取超时")
            return {
                'success': False,
                'output_path': final_output_path,
                'codec': None,
                'duration': None,
                'optimized_size_mb': 0,
                'message': '片段截取超时，已清理残缺文件',
                'error': 'clip_extraction_timeout'
            }
        except Exception as e:
            self._remove_output_if_exists(final_output_path)
            logger.error(f"片段截取异常: {str(e)}")
            return {
                'success': False,
                'output_path': final_output_path,
                'codec': None,
                'duration': None,
                'optimized_size_mb': 0,
                'message': f'片段截取失败: {str(e)}',
                'error': str(e)
            }

    def extract_thumbnail(self, input_path, time_seconds=10):
        """
        提取视频缩略图
        
        Args:
            input_path: 输入视频文件路径
            time_seconds: 提取时间点（秒）
            
        Returns:
            dict: 缩略图提取结果
        """
        try:
            # 生成输出路径
            dir_name = os.path.dirname(input_path)
            file_name = os.path.basename(input_path)
            name, _ = os.path.splitext(file_name)
            output_path = os.path.join(dir_name, 'thumbnails', f"{name}_thumbnail.jpg")
            
            # 确保输出目录存在
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            # 构建FFmpeg命令
            cmd = [
                'ffmpeg', '-i', input_path,
                '-ss', str(time_seconds),
                '-vframes', '1',
                '-vf', 'scale=320:-1',
                '-y', output_path
            ]
            
            # 执行命令
            logger.info(f"提取缩略图命令: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0 and os.path.exists(output_path):
                return {
                    'success': True,
                    'thumbnail_path': output_path,
                    'time_seconds': time_seconds,
                    'message': '缩略图提取成功'
                }
            else:
                logger.error(f"缩略图提取失败: {result.stderr}")
                return {
                    'success': False,
                    'error': result.stderr,
                    'message': '缩略图提取失败'
                }
                
        except Exception as e:
            logger.error(f"缩略图提取失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'message': f'缩略图提取失败: {str(e)}'
            }
    
    def get_video_info(self, input_path):
        """
        获取视频信息
        
        Args:
            input_path: 输入视频文件路径
            
        Returns:
            dict: 视频信息
        """
        try:
            ffprobe_binary = self._get_ffprobe_binary()
            if not ffprobe_binary:
                return {
                    'success': False,
                    'error': 'ffprobe_not_found',
                    'message': 'FFprobe 不可用，无法获取视频信息'
                }
            if not os.path.exists(input_path):
                raise FileNotFoundError(f"文件不存在: {input_path}")
            
            # 构建FFprobe命令
            cmd = [
                ffprobe_binary,
                '-v', 'error',
                '-select_streams', 'v:0',
                '-show_entries', 'stream=codec_name,width,height,duration,bit_rate',
                '-show_entries', 'format=size,duration',
                '-of', 'json',
                input_path
            ]
            
            # 执行命令
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                import json
                info = json.loads(result.stdout)
                
                # 提取信息
                format_info = info.get('format', {})
                stream_info = info.get('streams', [{}])[0]
                
                video_info = {
                    'file_path': input_path,
                    'file_size_mb': round(int(format_info.get('size', 0)) / (1024 * 1024), 2),
                    'duration_seconds': round(float(format_info.get('duration', 0)), 2),
                    'codec': stream_info.get('codec_name', 'unknown'),
                    'width': stream_info.get('width', 0),
                    'height': stream_info.get('height', 0),
                    'bitrate_kbps': round(int(stream_info.get('bit_rate', 0)) / 1000, 2) if stream_info.get('bit_rate') else 0,
                    'message': '视频信息获取成功'
                }
                
                return video_info
            else:
                logger.error(f"获取视频信息失败: {result.stderr}")
                return {
                    'success': False,
                    'error': result.stderr,
                    'message': '获取视频信息失败'
                }
                
        except Exception as e:
            logger.error(f"获取视频信息失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'message': f'获取视频信息失败: {str(e)}'
            }


# 全局视频压缩服务实例
video_compression_service = VideoCompressionService()
