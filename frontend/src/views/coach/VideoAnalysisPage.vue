<template>
  <div class="video-analysis-page">
    <div class="page-header">
      <h2>视频分析</h2>
      <p class="subtitle">上传比赛视频，获取球员表现分析报告</p>
    </div>

    <div class="content-container">
      <!-- 上传区域 -->
      <div class="upload-section">
        <el-card class="upload-card">
          <template #header>
            <div class="clearfix">
              <span>上传比赛视频</span>
            </div>
          </template>
          <el-form :model="uploadForm" :rules="uploadRules" ref="uploadFormRef" label-width="100px">
            <el-form-item label="选择比赛" prop="match_id">
              <el-select v-model="uploadForm.match_id" placeholder="请选择比赛" style="width: 100%">
                <el-option
                  v-for="match in matches"
                  :key="match.id"
                  :label="`${match.event_name} - ${match.team_a} vs ${match.team_b}`"
                  :value="match.id">
                </el-option>
              </el-select>
            </el-form-item>
            
            <el-form-item label="视频文件" prop="video_file">
              <el-upload
                class="video-upload"
                drag
                :action="uploadUrl"
                :headers="uploadHeaders"
                :data="uploadData"
                :on-success="handleUploadSuccess"
                :on-error="handleUploadError"
                :before-upload="beforeUpload"
                :show-file-list="false"
                accept="video/*">
                <i class="el-icon-upload"></i>
                <div class="el-upload__text">将视频文件拖到此处，或<em>点击上传</em></div>
                <template #tip>
                  <div class="el-upload__tip">支持 MP4、AVI、MOV 等格式，最大 500MB</div>
                </template>
              </el-upload>
              
              <!-- 分片上传进度显示 -->
              <div v-if="chunkedUpload.isUploading" class="chunked-upload-progress">
                <div class="progress-header">
                  <span>正在上传大文件: {{ chunkedUpload.fileName }}</span>
                  <el-button type="text" @click="cancelUpload" size="small">取消</el-button>
                </div>
                <el-progress 
                  :percentage="chunkedUpload.progress" 
                  :stroke-width="8"
                  :format="formatProgressText"
                  status="success"
                  class="upload-progress-bar" />
                <div class="progress-details">
                  <span>进度: {{ chunkedUpload.uploadedChunks }}/{{ chunkedUpload.totalChunks }} 分片</span>
                  <span v-if="chunkedUpload.uploadSpeed > 0">速度: {{ chunkedUpload.uploadSpeed }} KB/s</span>
                  <span v-if="chunkedUpload.estimatedTime > 0">预计剩余时间: {{ chunkedUpload.estimatedTime }} 秒</span>
                </div>
              </div>
            </el-form-item>
          </el-form>
        </el-card>
      </div>

      <!-- 分析记录列表 -->
      <div class="analysis-list">
        <el-card>
          <template #header>
            <div class="clearfix">
              <span>分析记录</span>
              <el-button type="primary" size="small" @click="refreshList" style="float: right">
                <i class="el-icon-refresh"></i> 刷新
              </el-button>
            </div>
          </template>
          
          <el-table :data="analysisList" v-loading="loading">
            <el-table-column prop="id" label="ID" width="80"></el-table-column>
            <el-table-column label="比赛信息" min-width="200">
              <template #default="{ row }">
                <div>
                  <div><strong>{{ row.match_info.event_name }}</strong></div>
                  <div>{{ row.match_info.team_a }} vs {{ row.match_info.team_b }}</div>
                  <div class="text-muted">{{ formatDate(row.match_info.match_time) }}</div>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="original_filename" label="视频文件" min-width="150">
              <template #default="{ row }">
                <el-tooltip :content="row.original_filename" placement="top">
                  <span class="filename">{{ truncateFilename(row.original_filename) }}</span>
                </el-tooltip>
              </template>
            </el-table-column>
            <el-table-column prop="file_size" label="文件大小" width="120">
              <template #default="{ row }">
                {{ formatFileSize(row.file_size) }}
              </template>
            </el-table-column>
            <el-table-column prop="status_display" label="状态" width="120">
              <template #default="{ row }">
                <el-tag :type="getStatusType(row.status)" size="small">
                  {{ row.status_display }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="结果来源" width="130">
              <template #default="{ row }">
                <div v-if="getAnalysisResultSource(row)" class="result-source-cell">
                  <el-tag
                    :type="getResultSourceTagType(getAnalysisResultSource(row))"
                    size="small">
                    {{ getResultSourceShortLabel(getAnalysisResultSource(row)) }}
                  </el-tag>
                  <div class="result-source-cell-hint">
                    {{ getResultSourceSubtext(row) }}
                  </div>
                </div>
                <span v-else class="text-muted">--</span>
              </template>
            </el-table-column>
            <el-table-column label="分析进度" width="150">
              <template #default="{ row }">
                <div v-if="row.status === 'processing'">
                  <el-progress 
                    :percentage="row.progress || 0" 
                    :stroke-width="6"
                    :show-text="false"
                    :status="getProgressStatus(row.progress)"
                    style="margin-bottom: 5px;" />
                  <div class="progress-text">
                    {{ formatProgress(row.progress) }}
                  </div>
                </div>
                <span v-else class="text-muted">--</span>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="创建时间" width="180">
              <template #default="{ row }">
                {{ formatDateTime(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="200" fixed="right">
              <template #default="{ row }">
                <el-button
                  v-if="row.status === 'completed'"
                  type="primary"
                  size="small"
                  @click="viewResults(row)">
                  查看结果
                </el-button>
                <el-button
                  v-if="row.status === 'failed'"
                  type="warning"
                  size="small"
                  @click="retryAnalysis(row)">
                  重新分析
                </el-button>
                <el-button
                  v-if="row.status === 'processing'"
                  type="info"
                  size="small"
                  @click="checkStatus(row)">
                  检查状态
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </div>
    </div>

    <!-- 结果查看对话框 -->
    <el-dialog
      title="分析结果"
      v-model="resultsDialogVisible"
      width="80%"
      top="5vh">
      <div v-if="currentAnalysis">
        <div class="results-header">
          <h3>{{ currentAnalysis.match_info.event_name }}</h3>
          <p>{{ currentAnalysis.match_info.team_a }} vs {{ currentAnalysis.match_info.team_b }}</p>
          <p class="text-muted">{{ formatDateTime(currentAnalysis.match_info.match_time) }}</p>
          <div v-if="getCurrentResultSource()" class="result-source-row">
            <el-tag :type="getResultSourceTagType(getCurrentResultSource())" size="small">
              {{ getResultSourceLabel(getCurrentResultSource()) }}
            </el-tag>
            <span
              v-if="isCurrentFallbackResult() && getCurrentFailureReason()"
              class="result-source-hint">
              回退原因：{{ getCurrentFailureReason() }}
            </span>
          </div>
          <div v-if="getCurrentResultNotice()" class="result-notice-card">
            <div class="result-notice-title">分析说明</div>
            <div v-if="getCurrentResultStatusItems().length" class="result-status-grid">
              <div
                v-for="item in getCurrentResultStatusItems()"
                :key="item.key"
                class="result-status-item">
                <span class="result-status-label">{{ item.label }}</span>
                <span class="result-status-value">{{ item.value }}</span>
              </div>
            </div>
            <div class="result-notice-text">{{ getCurrentResultNotice() }}</div>
          </div>
        </div>
        
        <div class="results-content" v-if="currentAnalysis.detection_results">
          <div class="analysis-video-section">
            <el-card>
              <template #header>
                <div class="video-section-header">
                  <span>比赛录像回看</span>
                  <div class="video-section-actions">
                    <span class="video-section-hint">{{ getVideoSectionHint() }}</span>
                    <el-button
                      v-if="getOriginalVideoUrl()"
                      type="primary"
                      link
                      @click="openOriginalVideo()">
                      下载原视频
                    </el-button>
                  </div>
                </div>
              </template>
              <video
                v-if="canRenderBrowserVideo()"
                ref="analysisVideo"
                class="analysis-video-player"
                controls
                preload="metadata"
                :src="getCurrentPlaybackUrl()"
                @loadedmetadata="handleVideoMetadataLoaded">
              </video>
              <div v-else class="video-empty-state">
                <div class="video-empty-title">当前视频暂不可在线播放</div>
                <div>{{ getCurrentPlaybackMessage() }}</div>
                <div v-if="getCurrentVideoFormat()" class="video-empty-meta">
                  当前文件格式：{{ getCurrentVideoFormat().toUpperCase() }}
                </div>
              </div>
            </el-card>
          </div>

          <div class="clip-analysis-section">
            <el-card>
              <template #header>
                <div class="clip-analysis-header">
                  <span>片段分析</span>
                  <span class="clip-analysis-hint">
                    整场视频更适合作为素材使用，建议选择 15–60 秒关键片段进行 AI 分析。
                  </span>
                </div>
              </template>

              <div class="clip-analysis-form">
                <el-row :gutter="12">
                  <el-col :span="6">
                    <el-input-number v-model="clipForm.start_time" :min="0" :step="1" label="开始秒数" style="width: 100%" />
                  </el-col>
                  <el-col :span="6">
                    <el-input-number v-model="clipForm.end_time" :min="0" :step="1" label="结束秒数" style="width: 100%" />
                  </el-col>
                  <el-col :span="4">
                    <div class="clip-duration-display">
                      片段时长：{{ Math.max(0, Number(clipForm.end_time || 0) - Number(clipForm.start_time || 0)) }} 秒
                    </div>
                  </el-col>
                  <el-col :span="8" class="clip-form-actions">
                    <el-button size="small" @click="setCurrentTimeAsClipStart">当前时间设为开始</el-button>
                    <el-button size="small" @click="setCurrentTimeAsClipEnd">当前时间设为结束</el-button>
                    <el-button type="primary" :loading="clipSubmitting" @click="analyzeCurrentClip">分析该片段</el-button>
                  </el-col>
                </el-row>
                <div v-if="getCurrentPlaybackMessage() && !canRenderBrowserVideo()" class="clip-analysis-notice">
                  整场视频较大或格式复杂，建议直接输入片段时间进行分析。
                </div>
              </div>

              <div class="clip-analysis-list" v-loading="clipAnalysisLoading">
                <div v-if="!clipAnalysisList.length" class="clip-analysis-empty">
                  暂无片段分析记录
                </div>
                <div v-else class="clip-analysis-items">
                  <button
                    v-for="clip in clipAnalysisList"
                    :key="clip.id"
                    type="button"
                    class="clip-analysis-item"
                    @click="viewClipAnalysisDetail(clip.id)">
                    <div class="clip-analysis-item-title">
                      片段 {{ clip.start_time }}s - {{ clip.end_time }}s
                    </div>
                    <div class="clip-analysis-item-meta">
                      <el-tag size="small" :type="getClipStatusTagType(clip.status)">{{ clip.status_display || clip.status }}</el-tag>
                      <span>{{ clip.duration }} 秒</span>
                    </div>
                  </button>
                </div>
              </div>

              <div v-if="selectedClipAnalysis" class="clip-analysis-detail">
                <el-divider>片段结果</el-divider>
                <div class="clip-analysis-detail-header">
                  <div>
                    <strong>{{ selectedClipAnalysis.start_time }}s - {{ selectedClipAnalysis.end_time }}s</strong>
                    <span class="clip-detail-subtext">（{{ selectedClipAnalysis.duration }} 秒）</span>
                  </div>
                  <el-tag :type="getClipStatusTagType(selectedClipAnalysis.status)">
                    {{ selectedClipAnalysis.status_display || selectedClipAnalysis.status }}
                  </el-tag>
                </div>

                <div v-if="selectedClipAnalysis.failure_reason" class="clip-analysis-error">
                  {{ selectedClipAnalysis.failure_reason }}
                </div>

                <video
                  v-if="canRenderClipVideo()"
                  ref="clipVideo"
                  class="analysis-video-player"
                  controls
                  preload="metadata"
                  :src="getSelectedClipVideoUrl()"
                  @loadedmetadata="handleClipVideoMetadataLoaded">
                </video>
                <div v-else class="video-empty-state">
                  <div class="video-empty-title">当前片段暂不可播放</div>
                  <div>{{ getSelectedClipPlaybackHint() }}</div>
                </div>

                <div v-if="selectedClipAnalysis.detection_results" class="clip-analysis-result-summary">
                  <el-row :gutter="12">
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">动作数：</span>
                          <span class="value">{{ selectedClipAnalysis.detection_results.action_count || 0 }}</span>
                        </div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">球员数：</span>
                          <span class="value">{{ selectedClipAnalysis.detection_results.player_count || 0 }}</span>
                        </div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">结果说明：</span>
                          <span class="value">短片段分析结果仅代表该片段</span>
                        </div>
                      </el-card>
                    </el-col>
                  </el-row>

                  <div v-if="getSelectedClipEventTimeline().length" class="clip-timeline-section">
                    <div class="analysis-section-title">片段事件时间轴</div>
                    <div class="event-timeline-list">
                      <button
                        v-for="event in getSelectedClipEventTimeline()"
                        :key="`clip-${event.kind}-${event.event_type}-${event.time_label}`"
                        type="button"
                        class="event-timeline-item"
                        :disabled="!canSeekToClipEvent(event)"
                        @click="seekToClipEvent(event)">
                        <div class="event-timeline-main">
                          <div class="event-timeline-title">
                            <el-tag :type="getEventTagType(event.kind)" size="small">
                              {{ event.kind === 'tactic' ? '战术' : '动作' }}
                            </el-tag>
                            <span>{{ event.label }}</span>
                          </div>
                          <div class="event-timeline-desc">{{ event.description }}</div>
                        </div>
                        <div class="event-timeline-meta">
                          <div class="event-timeline-time">{{ event.time_label }}</div>
                          <div class="event-timeline-seek">
                            {{ canSeekToClipEvent(event) ? '跳转回看' : '无法回看' }}
                          </div>
                        </div>
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </el-card>
          </div>

          <el-tabs v-model="activeTab">
            <el-tab-pane label="球员统计" name="player_stats">
              <div class="player-stats-hint">
                当前页优先展示基于识别结果更稳定的行为型指标；得分、助攻、篮板等传统统计在当前阶段仅作辅助参考。
              </div>
              <el-table :data="playerStats" border>
                <el-table-column prop="player_name" label="球员" width="150"></el-table-column>
                <el-table-column prop="team" label="球队" width="120"></el-table-column>
                <el-table-column prop="ball_advances" label="持球推进" width="110"></el-table-column>
                <el-table-column prop="pass_initiations" label="传球发起" width="110"></el-table-column>
                <el-table-column prop="shot_attempts" label="出手尝试" width="110"></el-table-column>
                <el-table-column prop="action_involvement" label="动作参与度" width="120"></el-table-column>
                <el-table-column prop="fast_break_involvement" label="快攻参与" width="110"></el-table-column>
                <el-table-column prop="points" label="得分参考" width="100"></el-table-column>
                <el-table-column prop="assists" label="助攻参考" width="100"></el-table-column>
                <el-table-column prop="rebounds" label="篮板参考" width="100"></el-table-column>
                <el-table-column prop="field_goal_percentage" label="命中率参考" width="120">
                  <template #default="{ row }">
                    {{ (row.field_goal_percentage * 100).toFixed(1) }}%
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
            
            <el-tab-pane label="比赛摘要" name="match_summary">
              <div class="summary-content">
                <el-row :gutter="20">
                  <el-col :span="12">
                    <el-card>
                      <template #header>
                        <div>比赛基本信息</div>
                      </template>
                      <div class="summary-item">
                        <span class="label">比赛时长：</span>
                        <span class="value">{{ currentAnalysis.duration || '--' }} 分钟</span>
                      </div>
                      <div class="summary-item">
                        <span class="label">视频分辨率：</span>
                        <span class="value">{{ currentAnalysis.resolution || '--' }}</span>
                      </div>
                      <div class="summary-item">
                        <span class="label">分析完成时间：</span>
                        <span class="value">{{ formatDateTime(currentAnalysis.completed_at) }}</span>
                      </div>
                      <div
                        v-if="isCurrentFallbackResult() && getCurrentFailureReason()"
                        class="summary-item source-reason">
                        <span class="label">回退原因：</span>
                        <span class="value">{{ getCurrentFailureReason() }}</span>
                      </div>
                      <div v-if="getCurrentSamplingFrameInterval()" class="summary-item">
                        <span class="label">采样间隔：</span>
                        <span class="value">每 {{ getCurrentSamplingFrameInterval() }} 帧采样一次</span>
                      </div>
                      <div v-if="getCurrentSampledFrameCount()" class="summary-item">
                        <span class="label">实际采样帧数：</span>
                        <span class="value">{{ getCurrentSampledFrameCount() }} 帧</span>
                      </div>
                      <div v-if="getCurrentResultReliabilityDescription()" class="summary-hint-block">
                        {{ getCurrentResultReliabilityDescription() }}
                      </div>
                      <div v-if="getCurrentInterpretationHint()" class="summary-hint-block">
                        {{ getCurrentInterpretationHint() }}
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="12">
                    <el-card>
                      <template #header>
                        <div>检测统计</div>
                      </template>
                      <div class="summary-item">
                        <span class="label">检测到的球员：</span>
                        <span class="value">{{ currentAnalysis.detection_results?.player_count || 0 }} 人</span>
                      </div>
                      <div class="summary-item">
                        <span class="label">检测到的动作：</span>
                        <span class="value">{{ currentAnalysis.detection_results?.action_count || 0 }} 次</span>
                      </div>
                      <div class="summary-item">
                        <span class="label">分析准确率：</span>
                        <span class="value">{{ (currentAnalysis.detection_results?.accuracy || 0) * 100 }}%</span>
                      </div>
                    </el-card>
                  </el-col>
                </el-row>

                <div v-if="hasAnalysisSummary()" class="analysis-summary-section">
                  <el-row :gutter="20">
                    <el-col :span="12">
                      <el-card>
                        <template #header>
                          <div>分析结论</div>
                        </template>
                        <ul class="analysis-summary-list">
                          <li
                            v-for="(item, index) in getAnalysisInsights()"
                            :key="`insight-${index}`">
                            {{ item }}
                          </li>
                        </ul>
                      </el-card>
                    </el-col>
                    <el-col :span="12">
                      <el-card>
                        <template #header>
                          <div>改进建议</div>
                        </template>
                        <ul class="analysis-summary-list">
                          <li
                            v-for="(item, index) in getAnalysisRecommendations()"
                            :key="`recommendation-${index}`">
                            {{ item }}
                          </li>
                        </ul>
                      </el-card>
                    </el-col>
                  </el-row>
                </div>

                <div v-if="hasAnalysisExplanations()" class="analysis-summary-section">
                  <el-row :gutter="20">
                    <el-col :span="12" v-if="getTacticExplanationItems().length">
                      <el-card>
                        <template #header>
                          <div>战术判断说明</div>
                        </template>
                        <div class="explanation-list">
                          <div
                            v-for="(item, index) in getTacticExplanationItems()"
                            :key="`tactic-reason-${index}`"
                            class="explanation-item">
                            <div class="explanation-label">{{ item.label }}</div>
                            <div class="explanation-text">{{ item.reason }}</div>
                          </div>
                        </div>
                      </el-card>
                    </el-col>
                    <el-col :span="12" v-if="getPlayerRoleExplanationItems().length">
                      <el-card>
                        <template #header>
                          <div>球员角色说明</div>
                        </template>
                        <div class="explanation-list">
                          <div
                            v-for="(item, index) in getPlayerRoleExplanationItems()"
                            :key="`player-role-reason-${index}`"
                            class="explanation-item">
                            <div class="explanation-label">{{ item.label }}</div>
                            <div class="explanation-text">{{ item.reason }}</div>
                          </div>
                        </div>
                      </el-card>
                    </el-col>
                  </el-row>
                </div>

                <div v-if="hasTeamComparison()" class="analysis-summary-section">
                  <el-card>
                    <template #header>
                      <div>球队对比</div>
                    </template>
                    <div class="team-comparison-overview">
                      <div class="comparison-badge">
                        {{ getTeamComparisonHeadline() }}
                      </div>
                    </div>
                    <el-row :gutter="16" class="team-comparison-metrics">
                      <el-col :span="8" v-for="item in getTeamComparisonItems()" :key="item.key">
                        <div class="comparison-item">
                          <div class="comparison-label">{{ item.label }}</div>
                          <div class="comparison-value">{{ item.value }}</div>
                        </div>
                      </el-col>
                    </el-row>
                    <ul class="analysis-summary-list team-comparison-summary">
                      <li
                        v-for="(item, index) in getTeamComparisonSummary()"
                        :key="`team-comparison-${index}`">
                        {{ item }}
                      </li>
                    </ul>
                  </el-card>
                </div>

                <div v-if="hasEventTimeline()" class="analysis-summary-section">
                  <el-card>
                    <template #header>
                      <div class="timeline-header">
                        <span>事件时间轴</span>
                        <span class="timeline-header-hint">{{ getTimelineInterpretationHint() }}</span>
                      </div>
                    </template>
                    <div class="event-timeline">
                      <button
                        v-for="event in getEventTimeline()"
                        :key="event.id"
                        type="button"
                        class="event-timeline-item"
                        :disabled="!canSeekToEvent(event)"
                        :title="getEventSeekHint(event)"
                        @click="seekToEvent(event)">
                        <div class="event-timeline-main">
                          <div class="event-timeline-title">
                            <el-tag :type="getEventTagType(event.kind)" size="small">
                              {{ event.kind === 'tactic' ? '战术' : '动作' }}
                            </el-tag>
                            <span>{{ event.label }}</span>
                          </div>
                          <div class="event-timeline-desc">{{ event.description }}</div>
                        </div>
                        <div class="event-timeline-meta">
                          <div class="event-timeline-time">{{ event.time_label }}</div>
                          <el-tag
                            size="small"
                            effect="plain"
                            :type="getReliabilityTagType(event.reliability_level)"
                            class="event-timeline-reliability">
                            可靠性{{ event.reliability_label || '低' }}
                          </el-tag>
                          <div class="event-timeline-seek">
                            {{ canSeekToEvent(event) ? '跳转回看' : getEventSeekActionText(event) }}
                          </div>
                        </div>
                      </button>
                    </div>
                  </el-card>
                </div>
              </div>
            </el-tab-pane>
            
            <el-tab-pane label="技术分析" name="technical_analysis">
              <div class="technical-analysis">
                <h4>关键表现指标</h4>
                <el-row :gutter="20">
                  <el-col :span="8" v-for="metric in keyMetrics" :key="metric.name">
                    <el-card shadow="hover">
                      <div class="metric-name">{{ metric.name }}</div>
                      <div class="metric-value">{{ metric.value }}</div>
                      <div class="metric-desc">{{ metric.description }}</div>
                    </el-card>
                  </el-col>
                </el-row>

                <div class="action-summary" v-if="getActionSummaryItems().length">
                  <h4>动作识别摘要</h4>
                  <el-row :gutter="16">
                    <el-col :span="6" v-for="item in getActionSummaryItems()" :key="item.key">
                      <el-card shadow="hover" class="action-card">
                        <div class="action-name">{{ item.label }}</div>
                        <div class="action-value">{{ item.value }}</div>
                      </el-card>
                    </el-col>
                  </el-row>
                </div>

                <div class="action-summary" v-if="getTacticSummaryItems().length">
                  <h4>战术识别摘要</h4>
                  <el-row :gutter="16">
                    <el-col :span="6" v-for="item in getTacticSummaryItems()" :key="item.key">
                      <el-card shadow="hover" class="action-card">
                        <div class="action-name">{{ item.label }}</div>
                        <div class="action-value">{{ item.value }}</div>
                      </el-card>
                    </el-col>
                  </el-row>
                </div>

                <div class="player-highlights" v-if="getPlayerHighlightItems().length">
                  <h4>球员亮点</h4>
                  <el-row :gutter="16">
                    <el-col :span="6" v-for="item in getPlayerHighlightItems()" :key="item.key">
                      <el-card shadow="hover" class="highlight-card">
                        <div class="highlight-label">{{ item.label }}</div>
                        <div class="highlight-player">{{ item.playerName }}</div>
                        <div class="highlight-value">{{ item.valueText }}</div>
                      </el-card>
                    </el-col>
                  </el-row>

                  <ul class="analysis-summary-list highlight-summary-list" v-if="getPlayerHighlightSummary().length">
                    <li
                      v-for="(item, index) in getPlayerHighlightSummary()"
                      :key="`highlight-summary-${index}`">
                      {{ item }}
                    </li>
                  </ul>
                </div>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>
        
        <div v-else class="no-results">
          <el-empty description="暂无分析结果"></el-empty>
        </div>
      </div>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="resultsDialogVisible = false">关闭</el-button>
          <el-button type="primary" @click="exportResults" v-if="currentAnalysis?.detection_results">
            导出报告
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script>
import { getMatches } from '@/api'
import { 
  getCoachVideoAnalyses, 
  retryVideoAnalysis, 
  getVideoAnalysisResults,
  getVideoAnalysisStatus,
  analyzeVideoClip,
  getVideoClipAnalyses,
  getVideoClipAnalysisDetail,
  initChunkedUpload,
  uploadChunk,
  completeChunkedUpload,
  cancelUpload
} from '@/api'

export default {
  name: 'VideoAnalysisPage',
  data() {
    return {
      uploadForm: {
        match_id: '',
        video_file: null
      },
      uploadRules: {
        match_id: [
          { required: true, message: '请选择比赛', trigger: 'change' }
        ]
      },
      matches: [],
      analysisList: [],
      loading: false,
      resultsDialogVisible: false,
      currentAnalysis: null,
      pendingSeekTime: null,
      pendingClipSeekTime: null,
      activeTab: 'player_stats',
      playerStats: [],
      keyMetrics: [],
      clipForm: {
        start_time: 0,
        end_time: 15
      },
      clipAnalysisList: [],
      clipAnalysisLoading: false,
      clipSubmitting: false,
      selectedClipAnalysis: null,
      clipPollingTimer: null,
      // 分片上传相关状态
      chunkedUpload: {
        isUploading: false,
        progress: 0,
        uploadId: null,
        fileName: '',
        fileSize: 0,
        totalChunks: 0,
        uploadedChunks: 0,
        uploadSpeed: 0,
        estimatedTime: 0
      },
      // 分析进度轮询相关
      pollingIntervals: {}
    }
  },
  computed: {
    uploadUrl() {
      return `${process.env.VUE_APP_API_BASE_URL || ''}/api/video-analysis/`
    },
    uploadHeaders() {
      const token = localStorage.getItem('access_token')
      return {
        'Authorization': `Bearer ${token}`
      }
    },
    uploadData() {
      return {
        match_id: this.uploadForm.match_id
      }
    }
  },
  created() {
    this.loadMatches()
    this.loadAnalysisList()
  },
  
  beforeUnmount() {
    // 清理轮询
    this.cleanupPolling()
    this.stopClipPolling()
  },
  methods: {
    async loadMatches() {
      try {
        const response = await getMatches({ page_size: 100 })
        // request拦截器已经处理了响应，直接使用response
        this.matches = response.results || response
      } catch (error) {
        console.error('加载比赛列表失败:', error)
        this.$message.error('加载比赛列表失败')
      }
    },
    
    async loadAnalysisList() {
      this.loading = true
      try {
        const response = await getCoachVideoAnalyses()
        // request拦截器已经处理了响应，直接使用response
        this.analysisList = response.results || response
        
        // 为正在处理的分析任务启动轮询
        this.analysisList.forEach(item => {
          if (item.status === 'processing') {
            this.startPolling(item.id)
          }
        })
      } catch (error) {
        console.error('加载分析记录失败:', error)
        this.$message.error('加载分析记录失败')
      } finally {
        this.loading = false
      }
    },
    
    beforeUpload(file) {
      const isVideo = file.type.startsWith('video/')
      const isLt500M = file.size / 1024 / 1024 < 500
      
      if (!isVideo) {
        this.$message.error('请上传视频文件！')
        return false
      }
      
      // 如果文件大于500MB，使用分片上传
      if (!isLt500M) {
        // 检查是否选择了比赛
        if (!this.uploadForm.match_id) {
          this.$message.error('请先选择比赛')
          return false
        }
        
        // 使用分片上传
        this.handleChunkedUpload(file)
        return false // 阻止默认上传
      }
      
      return true
    },
    
    handleUploadSuccess(response) {
      if (response.code === 200) {
        this.$message.success('视频上传成功，分析任务已启动')
        this.loadAnalysisList()
      } else {
        this.$message.error(response.message || '上传失败')
      }
    },
    
    handleUploadError() {
      this.$message.error('视频上传失败')
    },
    
    async viewResults(row) {
      try {
        const response = await getVideoAnalysisResults(row.id)
        // request拦截器已经处理了响应，直接使用response
        this.currentAnalysis = response
        this.pendingSeekTime = null
        this.pendingClipSeekTime = null
        this.selectedClipAnalysis = null
        this.clipAnalysisList = []
        this.clipForm.start_time = 0
        this.clipForm.end_time = 15
        this.resultsDialogVisible = true
        
        // 解析球员统计数据
        if (this.currentAnalysis.detection_results?.player_stats) {
          this.playerStats = this.currentAnalysis.detection_results.player_stats
        }
        
        // 生成关键指标
        this.generateKeyMetrics()
        await this.loadClipAnalysisList()
      } catch (error) {
        console.error('获取分析结果失败:', error)
        this.$message.error('获取分析结果失败')
      }
    },
    async loadClipAnalysisList() {
      if (!this.currentAnalysis?.id) return
      this.clipAnalysisLoading = true
      try {
        const response = await getVideoClipAnalyses(this.currentAnalysis.id)
        this.clipAnalysisList = Array.isArray(response) ? response : (response.results || [])
      } catch (error) {
        console.error('??????????:', error)
        this.$message.error('??????????')
      } finally {
        this.clipAnalysisLoading = false
      }
    },

    startClipPolling(clipId) {
      this.stopClipPolling()
      if (!clipId || !this.currentAnalysis?.id) return

      this.clipPollingTimer = setInterval(async () => {
        try {
          const response = await getVideoClipAnalysisDetail(this.currentAnalysis.id, clipId)
          this.applyClipAnalysisDetail(response)
          await this.loadClipAnalysisList()

          if (response.status === 'completed' || response.status === 'failed') {
            this.stopClipPolling()
          }
        } catch (error) {
          console.error('??????????:', error)
          this.stopClipPolling()
        }
      }, 3000)
    },

    stopClipPolling() {
      if (this.clipPollingTimer) {
        clearInterval(this.clipPollingTimer)
        this.clipPollingTimer = null
      }
    },

    applyClipAnalysisDetail(detail) {
      if (!detail) return

      if (
        this.selectedClipAnalysis &&
        this.selectedClipAnalysis.id === detail.id
      ) {
        Object.assign(this.selectedClipAnalysis, detail)
        return
      }

      this.selectedClipAnalysis = detail
    },

    async analyzeCurrentClip() {
      if (!this.currentAnalysis?.id) return
      this.clipSubmitting = true
      try {
        const response = await analyzeVideoClip(this.currentAnalysis.id, {
          start_time: Number(this.clipForm.start_time),
          end_time: Number(this.clipForm.end_time)
        })
        this.$message.success(response.message || '?????????')
        await this.loadClipAnalysisList()
        if (response.clip_analysis_id) {
          await this.viewClipAnalysisDetail(response.clip_analysis_id)
          this.startClipPolling(response.clip_analysis_id)
        }
      } catch (error) {
        console.error('????????:', error)
        this.$message.error(error.message || '????????')
      } finally {
        this.clipSubmitting = false
      }
    },

    async viewClipAnalysisDetail(clipId) {
      if (!this.currentAnalysis?.id || !clipId) return
      try {
        const response = await getVideoClipAnalysisDetail(this.currentAnalysis.id, clipId)
        this.applyClipAnalysisDetail(response)
        this.pendingClipSeekTime = null
        if (response.status === 'processing' || response.status === 'pending') {
          this.startClipPolling(clipId)
        } else {
          this.stopClipPolling()
        }
      } catch (error) {
        console.error('??????????:', error)
        this.$message.error('??????????')
      }
    },

    setCurrentTimeAsClipStart() {
      const video = this.$refs.analysisVideo
      if (!video) {
        this.$message.warning('褰撳墠娌℃湁鍙敤鐨勬暣鍦鸿棰戞挱鏀惧櫒')
        return
      }
      this.clipForm.start_time = Math.floor(video.currentTime || 0)
    },

    setCurrentTimeAsClipEnd() {
      const video = this.$refs.analysisVideo
      if (!video) {
        this.$message.warning('褰撳墠娌℃湁鍙敤鐨勬暣鍦鸿棰戞挱鏀惧櫒')
        return
      }
      this.clipForm.end_time = Math.floor(video.currentTime || 0)
    },
    
    async retryAnalysis(row) {
      try {
        await retryVideoAnalysis(row.id)
        this.$message.success('重新分析任务已启动')
        this.loadAnalysisList()
      } catch (error) {
        console.error('重新分析失败:', error)
        this.$message.error('重新分析失败')
      }
    },
    
    async checkStatus(row) {
      try {
        const response = await getVideoAnalysisStatus(row.id)
        // 更新进度信息
        const index = this.analysisList.findIndex(item => item.id === row.id)
        if (index !== -1) {
          this.$set(this.analysisList[index], 'progress', response.progress || 0)
          this.$set(this.analysisList[index], 'status', response.status)
          this.$set(this.analysisList[index], 'status_display', response.status_display)
          
          // 如果状态变为completed，停止轮询
          if (response.status === 'completed' || response.status === 'failed') {
            this.stopPolling(row.id)
          }
        }
        
        this.$message.success(`分析进度: ${response.progress || 0}%`)
      } catch (error) {
        console.error('获取分析状态失败:', error)
        this.$message.error('获取分析状态失败')
      }
    },
    
    // 开始轮询分析状态
    startPolling(analysisId) {
      // 如果已经在轮询，先停止
      this.stopPolling(analysisId)
      
      // 开始新的轮询
      const intervalId = setInterval(async () => {
        try {
          const response = await getVideoAnalysisStatus(analysisId)
          const index = this.analysisList.findIndex(item => item.id === analysisId)
          if (index !== -1) {
            this.$set(this.analysisList[index], 'progress', response.progress || 0)
            this.$set(this.analysisList[index], 'status', response.status)
            this.$set(this.analysisList[index], 'status_display', response.status_display)
            
            // 如果状态变为completed或failed，停止轮询
            if (response.status === 'completed' || response.status === 'failed') {
              this.stopPolling(analysisId)
            }
          }
        } catch (error) {
          console.error(`轮询分析状态失败 (ID: ${analysisId}):`, error)
          this.stopPolling(analysisId)
        }
      }, 5000) // 每5秒轮询一次
      
      this.pollingIntervals[analysisId] = intervalId
    },
    
    // 停止轮询
    stopPolling(analysisId) {
      if (this.pollingIntervals[analysisId]) {
        clearInterval(this.pollingIntervals[analysisId])
        delete this.pollingIntervals[analysisId]
      }
    },
    
    // 清理所有轮询
    cleanupPolling() {
      Object.keys(this.pollingIntervals).forEach(analysisId => {
        clearInterval(this.pollingIntervals[analysisId])
      })
      this.pollingIntervals = {}
    },
    
    // 分片上传相关方法
    async handleChunkedUpload(file) {
      if (!this.uploadForm.match_id) {
        this.$message.error('请先选择比赛')
        return false
      }
      
      const CHUNK_SIZE = 5 * 1024 * 1024 // 5MB
      const totalChunks = Math.ceil(file.size / CHUNK_SIZE)
      
      try {
        // 初始化上传
        this.chunkedUpload.isUploading = true
        this.chunkedUpload.fileName = file.name
        this.chunkedUpload.fileSize = file.size
        this.chunkedUpload.totalChunks = totalChunks
        this.chunkedUpload.uploadedChunks = 0
        this.chunkedUpload.progress = 0
        this.chunkedUpload.startTime = Date.now()
        
        const initResponse = await initChunkedUpload({
          filename: file.name,
          file_size: file.size,
          total_chunks: totalChunks,
          chunk_size: CHUNK_SIZE,
          match_id: this.uploadForm.match_id
        })
        
        const uploadId = initResponse.upload_id
        this.chunkedUpload.uploadId = uploadId
        
        // 上传所有分片
        for (let chunkIndex = 0; chunkIndex < totalChunks; chunkIndex++) {
          const start = chunkIndex * CHUNK_SIZE
          const end = Math.min(start + CHUNK_SIZE, file.size)
          const chunk = file.slice(start, end)
          
          const formData = new FormData()
          formData.append('upload_id', uploadId)
          formData.append('chunk_index', chunkIndex)
          formData.append('chunk_data', chunk)
          formData.append('total_chunks', totalChunks)
          
          await uploadChunk(formData)
          
          this.chunkedUpload.uploadedChunks = chunkIndex + 1
          this.chunkedUpload.progress = Math.round(((chunkIndex + 1) / totalChunks) * 100)
          
          // 更新上传速度估计
          if (chunkIndex > 0) {
            const elapsedTime = (Date.now() - this.chunkedUpload.startTime) / 1000
            const uploadedBytes = (chunkIndex + 1) * CHUNK_SIZE
            this.chunkedUpload.uploadSpeed = Math.round(uploadedBytes / elapsedTime / 1024) // KB/s
            const remainingBytes = file.size - uploadedBytes
            this.chunkedUpload.estimatedTime = Math.round(remainingBytes / (this.chunkedUpload.uploadSpeed * 1024))
          }
        }
        
        // 完成上传
        await completeChunkedUpload({
          upload_id: uploadId,
          filename: file.name,
          match_id: this.uploadForm.match_id
        })
        
        this.$message.success('视频上传成功，分析任务已启动')
        this.loadAnalysisList()
        
      } catch (error) {
        console.error('分片上传失败:', error)
        this.$message.error('视频上传失败: ' + (error.message || '未知错误'))
      } finally {
        this.resetChunkedUpload()
      }
    },
    
    resetChunkedUpload() {
      this.chunkedUpload.isUploading = false
      this.chunkedUpload.progress = 0
      this.chunkedUpload.uploadId = null
      this.chunkedUpload.fileName = ''
      this.chunkedUpload.fileSize = 0
      this.chunkedUpload.totalChunks = 0
      this.chunkedUpload.uploadedChunks = 0
      this.chunkedUpload.uploadSpeed = 0
      this.chunkedUpload.estimatedTime = 0
    },
    
    cancelUpload() {
      if (this.chunkedUpload.uploadId) {
        cancelUpload(this.chunkedUpload.uploadId)
      }
      this.resetChunkedUpload()
      this.$message.info('上传已取消')
    },
    
    generateKeyMetrics() {
      if (!this.currentAnalysis?.detection_results) return
      
      const stats = this.currentAnalysis.detection_results
      const playerStats = stats.player_stats || []
      const totalShotAttempts = playerStats.reduce((sum, item) => sum + (item.shot_attempts || 0), 0)
      const topInvolvement = playerStats.reduce(
        (best, item) => ((item.action_involvement || 0) > (best.action_involvement || 0) ? item : best),
        {}
      )
      const fastBreakParticipants = playerStats.filter(item => (item.fast_break_involvement || 0) > 0).length
      const topPlaymaker = stats.player_highlights?.top_playmaker?.player_name || '--'
      const topFinisher = stats.player_highlights?.top_scorer?.player_name || '--'
      this.keyMetrics = [
        {
          name: '持球推进次数',
          value: stats.actions_recognized?.dribbling || 0,
          description: '当前片段识别到的持球推进总次数'
        },
        {
          name: '传球发起次数',
          value: stats.actions_recognized?.passing || 0,
          description: '当前片段识别到的传球发起总次数'
        },
        {
          name: '出手尝试次数',
          value: totalShotAttempts || stats.actions_recognized?.shooting || 0,
          description: '当前片段内识别到的主要出手尝试'
        },
        {
          name: '动作参与最高',
          value: topInvolvement.player_name || '--',
          description: topInvolvement.player_name
            ? `共参与 ${topInvolvement.action_involvement || 0} 次动作`
            : '当前片段暂无明显动作参与优势'
        },
        {
          name: '快攻参与人数',
          value: fastBreakParticipants || 0,
          description: '当前快攻事件中涉及的球员人数'
        },
        {
          name: '主要组织点 / 终结点',
          value: `${topPlaymaker} / ${topFinisher}`,
          description: '基于当前片段识别结果推断的核心角色'
        }
      ]
    },
    
    exportResults() {
      // 这里可以实现导出功能
      this.$message.info('导出功能开发中...')
    },
    
    refreshList() {
      this.loadAnalysisList()
    },
    
    formatDate(dateString) {
      if (!dateString) return '--'
      const date = new Date(dateString)
      return date.toLocaleDateString('zh-CN')
    },
    
    formatDateTime(dateTimeString) {
      if (!dateTimeString) return '--'
      const date = new Date(dateTimeString)
      return date.toLocaleString('zh-CN')
    },

    getDetectionResults(record) {
      return record?.detection_results || {}
    },

    getAnalysisResultSource(record) {
      const result = this.getDetectionResults(record)
      return result.source || result.metadata?.source || ''
    },

    getAnalysisFallbackUsed(record) {
      const result = this.getDetectionResults(record)
      return Boolean(result.fallback_used ?? result.metadata?.fallback_used)
    },

    getAnalysisFailureReason(record) {
      const result = this.getDetectionResults(record)
      return result.failure_reason || result.metadata?.failure_reason || ''
    },

    getAnalysisResultStage(record) {
      const result = this.getDetectionResults(record)
      return result.stage || result.metadata?.stage || ''
    },

    getAnalysisMetadata(record) {
      return this.getDetectionResults(record).metadata || {}
    },

    getAnalysisPipelineMetadata(record) {
      return this.getAnalysisMetadata(record).pipeline || {}
    },

    getAnalysisAnalyzerMetadata(record) {
      return this.getAnalysisMetadata(record).analyzer || {}
    },

    getCurrentResultSource() {
      return this.getAnalysisResultSource(this.currentAnalysis)
    },

    isCurrentFallbackResult() {
      return this.getAnalysisFallbackUsed(this.currentAnalysis)
    },

    getCurrentFailureReason() {
      return this.getAnalysisFailureReason(this.currentAnalysis)
    },

    getCurrentResultStage() {
      return this.getAnalysisResultStage(this.currentAnalysis)
    },

    getCurrentSamplingMode() {
      return this.getAnalysisPipelineMetadata(this.currentAnalysis).sampling_mode || ''
    },

    getCurrentSamplingFrameInterval() {
      return this.getAnalysisPipelineMetadata(this.currentAnalysis).frame_interval || 0
    },

    getCurrentSampledFrameCount() {
      return this.getAnalysisAnalyzerMetadata(this.currentAnalysis).sampling?.sampled_frame_count || 0
    },

    getCurrentVideoUrl() {
      const rawUrl = this.currentAnalysis?.playback_video_url || this.currentAnalysis?.video_url || this.currentAnalysis?.cloud_storage_url || this.currentAnalysis?.video_file || ''
      return this.normalizeMediaUrl(rawUrl)
    },

    getCurrentPlaybackUrl() {
      return this.normalizeMediaUrl(this.currentAnalysis?.playback_video_url || this.currentAnalysis?.video_url || '')
    },

    getOriginalVideoUrl() {
      const rawUrl = this.currentAnalysis?.original_video_url || this.currentAnalysis?.video_file || this.currentAnalysis?.cloud_storage_url || ''
      return this.normalizeMediaUrl(rawUrl)
    },

    hasCurrentVideoUrl() {
      return Boolean(this.getCurrentVideoUrl())
    },

    getCurrentVideoFormat() {
      const format = (this.currentAnalysis?.video_format || '').toLowerCase()
      if (format) return format

      const rawUrl = this.getCurrentVideoUrl()
      const cleanUrl = rawUrl.split('?')[0]
      const segments = cleanUrl.split('.')
      return segments.length > 1 ? segments.pop().toLowerCase() : ''
    },

    isCurrentVideoBrowserPlayable() {
      const explicitFlag = this.currentAnalysis?.is_browser_playable
      if (typeof explicitFlag === 'boolean') {
        return explicitFlag
      }

      return ['mp4', 'webm', 'ogg'].includes(this.getCurrentVideoFormat())
    },

    canRenderBrowserVideo() {
      return this.hasCurrentVideoUrl() && this.isCurrentVideoBrowserPlayable()
    },

    normalizeMediaUrl(rawUrl) {
      if (!rawUrl || typeof rawUrl !== 'string') return ''
      if (/^https?:\/\//i.test(rawUrl)) return rawUrl

      const baseUrl = (process.env.VUE_APP_API_BASE_URL || '').replace(/\/$/, '')
      if (rawUrl.startsWith('/')) {
        return baseUrl ? `${baseUrl}${rawUrl}` : rawUrl
      }
      return baseUrl ? `${baseUrl}/${rawUrl}` : rawUrl
    },

    getVideoSectionHint() {
      if (this.canRenderBrowserVideo()) {
        return '点击下方事件可直接跳转到对应时间点'
      }
      if (this.hasCurrentVideoUrl()) {
        return '当前视频格式可能不支持浏览器在线播放'
      }
      return '当前未拿到可播放视频地址，播放器将显示为提示信息'
    },

    getCurrentPlaybackMessage() {
      if (this.currentAnalysis?.playback_message) {
        return this.currentAnalysis.playback_message
      }
      if (!this.hasCurrentVideoUrl()) {
        return '当前分析记录没有可用的视频地址，暂时无法进行录像回看。'
      }
      return '当前视频格式可能不支持浏览器在线播放，建议上传 MP4（H.264）格式视频，或等待系统转码后播放。'
    },

    openOriginalVideo() {
      const originalUrl = this.getOriginalVideoUrl()
      if (!originalUrl) return
      window.open(originalUrl, '_blank')
    },

    getSelectedClipVideoUrl() {
      const rawUrl = this.selectedClipAnalysis?.clip_video_url || this.selectedClipAnalysis?.clip_file || ''
      return this.normalizeMediaUrl(rawUrl)
    },

    canRenderClipVideo() {
      const url = this.getSelectedClipVideoUrl()
      return Boolean(url && ['mp4', 'webm', 'ogg'].some(ext => url.toLowerCase().includes(`.${ext}`)))
    },

    getSelectedClipPlaybackHint() {
      if (this.selectedClipAnalysis?.failure_reason) {
        return this.selectedClipAnalysis.failure_reason
      }
      return '当前片段视频不可播放，请检查片段生成状态'
    },

    getSelectedClipEventTimeline() {
      return this.selectedClipAnalysis?.detection_results?.event_timeline || []
    },

    getClipStatusTagType(status) {
      if (status === 'completed') return 'success'
      if (status === 'processing') return 'warning'
      if (status === 'failed') return 'danger'
      return 'info'
    },

    getActionEvents() {
      return this.currentAnalysis?.detection_results?.action_events || []
    },

    getTacticEvents() {
      return this.currentAnalysis?.detection_results?.tactic_events || []
    },

    getEventTimeline() {
      return this.currentAnalysis?.detection_results?.event_timeline || []
    },

    hasEventTimeline() {
      return this.getEventTimeline().length > 0
    },

    getEventTagType(kind) {
      return kind === 'tactic' ? 'warning' : 'success'
    },

    getReliabilityTagType(level) {
      if (level === 'high') return 'success'
      if (level === 'medium') return 'warning'
      return 'info'
    },

    seekToEvent(event) {
      if (!this.canSeekToEvent(event)) return
      this.seekToTime(this.getEventSeekSeconds(event))
    },

    getEventSeekSeconds(event) {
      const directSeek = Number(event?.seek_seconds)
      if (Number.isFinite(directSeek) && directSeek >= 0) return directSeek

      const legacySeek = Number(event?.seek_time_seconds)
      if (Number.isFinite(legacySeek) && legacySeek >= 0) return legacySeek

      const startSeconds = Number(event?.start_time_seconds)
      if (Number.isFinite(startSeconds) && startSeconds >= 0) return startSeconds

      const timeLabel = typeof event?.time_label === 'string' ? event.time_label.split(' - ')[0] : ''
      return this.parseClockLabelToSeconds(timeLabel)
    },

    parseClockLabelToSeconds(label) {
      if (!label || typeof label !== 'string') return NaN
      const parts = label.split(':').map(item => Number(item))
      if (parts.some(item => !Number.isFinite(item))) return NaN

      if (parts.length === 2) {
        return parts[0] * 60 + parts[1]
      }
      if (parts.length === 3) {
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
      }
      return NaN
    },

    canSeekToEvent(event) {
      const seekSeconds = this.getEventSeekSeconds(event)
      return this.canRenderBrowserVideo() && Number.isFinite(seekSeconds) && seekSeconds >= 0
    },

    getEventSeekHint(event) {
      if (!this.hasCurrentVideoUrl()) {
        return '当前没有可播放视频地址，无法跳转回看'
      }
      if (!this.isCurrentVideoBrowserPlayable()) {
        return '当前视频格式不支持浏览器在线播放，无法在页面内跳转回看'
      }

      const seekSeconds = this.getEventSeekSeconds(event)
      if (!Number.isFinite(seekSeconds) || seekSeconds < 0) {
        return '当前事件缺少合法的跳转时间'
      }

      return '跳转到该事件对应时间点播放'
    },

    getEventSeekActionText(event) {
      if (!this.hasCurrentVideoUrl()) return '无法回看'
      if (!this.isCurrentVideoBrowserPlayable()) return '格式不支持'
      const seekSeconds = this.getEventSeekSeconds(event)
      if (!Number.isFinite(seekSeconds) || seekSeconds < 0) return '时间缺失'
      return '跳转回看'
    },

    seekToTime(seconds) {
      const video = this.$refs.analysisVideo
      const seekTime = Number(seconds || 0)
      if (!Number.isFinite(seekTime) || seekTime < 0) return
      if (!video) return

      if (Number.isFinite(video.duration) && video.duration > 0) {
        video.currentTime = Math.max(0, Math.min(seekTime, video.duration))
        video.play().catch(() => {})
        return
      }

      this.pendingSeekTime = seekTime
    },

    handleVideoMetadataLoaded() {
      if (this.pendingSeekTime === null) return
      const video = this.$refs.analysisVideo
      if (!video) return

      video.currentTime = Math.max(0, Math.min(this.pendingSeekTime, video.duration || this.pendingSeekTime))
      this.pendingSeekTime = null
    },

    canSeekToClipEvent(event) {
      const seekSeconds = this.getEventSeekSeconds(event)
      return this.canRenderClipVideo() && Number.isFinite(seekSeconds) && seekSeconds >= 0
    },

    seekToClipEvent(event) {
      if (!this.canSeekToClipEvent(event)) return
      const seekSeconds = this.getEventSeekSeconds(event)
      const video = this.$refs.clipVideo
      if (!video) return

      if (Number.isFinite(video.duration) && video.duration > 0) {
        video.currentTime = Math.max(0, Math.min(seekSeconds, video.duration))
        video.play().catch(() => {})
        return
      }

      this.pendingClipSeekTime = seekSeconds
    },

    handleClipVideoMetadataLoaded() {
      if (this.pendingClipSeekTime === null) return
      const video = this.$refs.clipVideo
      if (!video) return

      video.currentTime = Math.max(0, Math.min(this.pendingClipSeekTime, video.duration || this.pendingClipSeekTime))
      this.pendingClipSeekTime = null
    },

    getResultSourceLabel(source) {
      if (source === 'real') return '真实分析结果'
      if (source === 'fallback') return '回退模拟结果'
      return '未知结果来源'
    },

    getResultSourceShortLabel(source) {
      if (source === 'real') return '真实识别'
      if (source === 'fallback') return '模拟兜底'
      return '未知来源'
    },

    getResultSourceSubtext(record) {
      const source = this.getAnalysisResultSource(record)
      const samplingMode = this.getAnalysisPipelineMetadata(record).sampling_mode || ''
      const failureReason = this.getAnalysisFailureReason(record)

      if (source === 'fallback') {
        return failureReason ? '真实分析未稳定完成，当前为兜底结果' : '当前为模拟兜底结果'
      }

      if (source === 'real') {
        if (samplingMode === 'extreme_sampling' || samplingMode === 'very_large_video' || samplingMode === 'large_video') {
          return '已按采样策略生成真实识别结果'
        }
        return '已基于真实视频生成结果'
      }

      return '结果来源信息暂不可用'
    },

    getCurrentResultNotice() {
      const source = this.getCurrentResultSource()
      const samplingMode = this.getCurrentSamplingMode()
      const sampledFrames = this.getCurrentSampledFrameCount()
      const failureReason = this.getCurrentFailureReason()

      if (source === 'fallback') {
        const reasonText = failureReason ? `本次真实分析未能稳定完成，系统已自动回退到模拟结果以保证页面可查看。回退原因：${failureReason}。` : '本次真实分析未能稳定完成，系统已自动回退到模拟结果以保证页面可查看。'
        return `${reasonText} 当前页面中的时间轴、球员亮点和统计更适合用于演示系统流程，不建议按真实比赛结论解读。`
      }

      if (source === 'real') {
        if (samplingMode === 'extreme_sampling' || samplingMode === 'very_large_video') {
          return `本次结果来自真实视频识别，但由于视频体积较大，系统采用了 ${this.getSamplingModeLabel(samplingMode)}。当前结论更适合辅助回看片段和定位关键事件，动作与战术结果请结合时间轴可靠性一起解读。`
        }

        if (sampledFrames > 0) {
          return '本次结果来自真实视频识别，当前页面适合用于回看片段、查看动作事件和辅助判断球员角色。若某些传统技术统计偏少，请优先参考行为指标和事件时间轴。'
        }
      }

      return '当前结果可用于辅助回看视频、定位关键事件和理解球员角色，建议结合事件时间轴与可靠性标签一起解读。'
    },

    getCurrentResultStatusItems() {
      const items = [
        {
          key: 'source',
          label: '结果类型',
          value: this.getResultSourceLabel(this.getCurrentResultSource())
        },
        {
          key: 'stage',
          label: '处理阶段',
          value: this.getCurrentResultStage() ? this.getResultStageLabel(this.getCurrentResultStage()) : ''
        },
        {
          key: 'sampling',
          label: '分析策略',
          value: this.getCurrentSamplingMode() ? this.getSamplingModeLabel(this.getCurrentSamplingMode()) : ''
        },
        {
          key: 'reliability',
          label: '整体可靠性',
          value: this.getCurrentResultReliabilityLabel()
        }
      ]

      return items.filter(item => item.value)
    },

    getCurrentInterpretationHint() {
      const source = this.getCurrentResultSource()
      if (source === 'fallback') {
        return '提示：当前为模拟兜底结果，适合演示系统流程与页面联动，不建议作为真实比赛分析结论。'
      }

      if (this.getCurrentSamplingMode()) {
        return '提示：当前结果已结合采样分析策略生成。采样越保守，越适合用于事件定位、片段回看和角色判断，不宜过度解读为完整技术统计。'
      }

      return '提示：当前结果更适合用于辅助回看视频和理解事件脉络，传统得分、助攻、篮板等字段仅作参考。'
    },

    getCurrentResultReliability() {
      return this.currentAnalysis?.detection_results?.result_reliability || {}
    },

    getCurrentResultReliabilityLabel() {
      return this.getCurrentResultReliability().label
        ? `可靠性${this.getCurrentResultReliability().label}`
        : ''
    },

    getCurrentResultReliabilityDescription() {
      return this.getCurrentResultReliability().description || ''
    },

    getTimelineInterpretationHint() {
      if (this.isCurrentFallbackResult()) {
        return '当前时间轴来自兜底结果，适合演示播放定位流程。'
      }
      return '可靠性标签基于当前识别置信度，建议结合视频回看一起判断。'
    },

    getResultStageLabel(stage) {
      if (stage === 'completed') return '真实分析完成'
      if (stage === 'fallback_completed') return '已回退并完成'
      return stage || '--'
    },

    getSamplingModeLabel(mode) {
      if (mode === 'full_frame') return '全帧分析'
      if (mode === 'medium_video') return '中视频保守采样'
      if (mode === 'large_video') return '大视频采样分析'
      if (mode === 'very_large_video') return '超大视频强采样'
      if (mode === 'extreme_sampling') return '极限采样分析'
      return mode || '--'
    },

    getResultSourceTagType(source) {
      if (source === 'real') return 'success'
      if (source === 'fallback') return 'warning'
      return 'info'
    },

    getActionSummaryItems() {
      const summary = this.currentAnalysis?.detection_results?.actions_recognized || {}
      const actionMap = [
        { key: 'passing', label: '传球识别' },
        { key: 'shooting', label: '投篮识别' },
        { key: 'dribbling', label: '运球识别' },
        { key: 'rebound', label: '篮板识别' },
        { key: 'steal', label: '抢断识别' },
        { key: 'block', label: '盖帽识别' }
      ]

      return actionMap
        .map(item => ({
          ...item,
          value: summary[item.key] || 0
        }))
        .filter(item => item.value > 0)
    },

    getTacticSummaryItems() {
      const summary = this.currentAnalysis?.detection_results?.tactics_recognized || {}
      const tacticMap = [
        { key: 'pick_and_roll', label: '挡拆识别' },
        { key: 'fast_break', label: '快攻识别' },
        { key: 'zone_defense', label: '区域联防' },
        { key: 'man_to_man', label: '人盯人' },
        { key: 'isolation', label: '单打识别' }
      ]

      return tacticMap
        .map(item => ({
          ...item,
          value: summary[item.key] || 0
        }))
        .filter(item => item.value > 0)
    },

    getPlayerHighlights() {
      return this.currentAnalysis?.detection_results?.player_highlights || {}
    },

    getPlayerHighlightItems() {
      const highlights = this.getPlayerHighlights()
      const items = [
        { key: 'top_scorer', label: '主要得分点' },
        { key: 'top_playmaker', label: '组织核心' },
        { key: 'top_ball_handler', label: '持球推进点' },
        { key: 'top_rebounder', label: '篮板支点' },
        { key: 'top_defender', label: '防守亮点' }
      ]

      return items
        .map(item => {
          const entry = highlights[item.key] || {}
          const metric = entry.metric || ''
          const value = entry.value ?? 0
          const secondaryMetric = entry.secondary_metric || ''
          const secondaryValue = entry.secondary_value ?? 0

          return {
            ...item,
            label: this.resolveHighlightLabel(item.key, item.label, metric),
            playerName: entry.player_name || '--',
            valueText: this.formatHighlightValue(metric, value, secondaryMetric, secondaryValue)
          }
        })
        .filter(item => item.playerName !== '--')
    },

    resolveHighlightLabel(key, defaultLabel, metric) {
      if (key === 'top_scorer' && metric === 'field_goal_attempted') {
        return '主要终结点'
      }
      return defaultLabel
    },

    getPlayerHighlightSummary() {
      return this.getPlayerHighlights().summary || []
    },

    formatHighlightValue(metric, value, secondaryMetric, secondaryValue) {
      const metricLabelMap = {
        points: '分',
        assists: '次助攻',
        passes: '次传球发起',
        rebounds: '个篮板',
        steals: '次抢断',
        dribbles: '次运球',
        field_goal_attempted: '次出手'
      }

      if (metric === 'steals' && secondaryMetric === 'blocks') {
        return `${value}次抢断 / ${secondaryValue}次盖帽`
      }

      const suffix = metricLabelMap[metric] || ''
      return suffix ? `${value}${suffix}` : `${value}`
    },

    hasAnalysisSummary() {
      return this.getAnalysisInsights().length > 0 || this.getAnalysisRecommendations().length > 0
    },

    getAnalysisInsights() {
      return this.currentAnalysis?.detection_results?.analysis_summary?.key_insights || []
    },

    getAnalysisRecommendations() {
      return this.currentAnalysis?.detection_results?.analysis_summary?.recommendations || []
    },

    getAnalysisExplanations() {
      return this.currentAnalysis?.detection_results?.analysis_explanations || {}
    },

    getTacticExplanationItems() {
      return this.getAnalysisExplanations().tactic_reasons || []
    },

    getPlayerRoleExplanationItems() {
      return this.getAnalysisExplanations().player_role_reasons || []
    },

    hasAnalysisExplanations() {
      return this.getTacticExplanationItems().length > 0 || this.getPlayerRoleExplanationItems().length > 0
    },

    hasTeamComparison() {
      return this.getTeamComparisonSummary().length > 0
    },

    getTeamComparison() {
      return this.currentAnalysis?.detection_results?.team_comparison || {}
    },

    getTeamComparisonHeadline() {
      const comparison = this.getTeamComparison()
      if (comparison.leading_team === 'team_a') {
        return `A队当前片段领先 ${comparison.score_gap || 0} 分`
      }
      if (comparison.leading_team === 'team_b') {
        return `B队当前片段领先 ${comparison.score_gap || 0} 分`
      }
      return '双方当前片段整体势均力敌'
    },

    getTeamComparisonSummary() {
      return this.getTeamComparison().summary || []
    },

    getTeamComparisonItems() {
      const leaders = this.getTeamComparison().leaders || {}
      const metrics = [
        { key: 'points', label: '得分优势' },
        { key: 'field_goal_percentage', label: '命中率优势' },
        { key: 'assists', label: '助攻优势' },
        { key: 'rebounds', label: '篮板优势' },
        { key: 'turnovers', label: '控球稳定性' },
        { key: 'three_point_percentage', label: '三分效率' }
      ]

      return metrics.map(item => ({
        ...item,
        value: this.getTeamLeaderLabel(leaders[item.key]?.leader)
      }))
    },

    getTeamLeaderLabel(teamKey) {
      if (teamKey === 'team_a') return 'A队'
      if (teamKey === 'team_b') return 'B队'
      return '持平'
    },
    
    formatFileSize(bytes) {
      if (bytes === 0) return '0 B'
      const k = 1024
      const sizes = ['B', 'KB', 'MB', 'GB']
      const i = Math.floor(Math.log(bytes) / Math.log(k))
      return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
    },
    
    truncateFilename(filename) {
      if (!filename) return '--'
      if (filename.length > 20) {
        return filename.substring(0, 10) + '...' + filename.substring(filename.length - 10)
      }
      return filename
    },
    
    getStatusType(status) {
      const typeMap = {
        'uploaded': 'info',
        'processing': 'warning',
        'completed': 'success',
        'failed': 'danger'
      }
      return typeMap[status] || 'info'
    },
    
    formatProgressText(percentage) {
      return `上传进度: ${percentage}%`
    },
    
    // 获取进度条状态
    getProgressStatus(progress) {
      if (progress >= 100) return 'success'
      if (progress >= 70) return 'warning'
      if (progress >= 30) return ''
      return 'exception'
    },
    
    // 格式化进度显示
    formatProgress(progress) {
      if (progress === undefined || progress === null) return '0%'
      return `${Math.round(progress)}%`
    }
  }
}
</script>

<style scoped>
.video-analysis-page {
  padding: 20px;
}

.page-header {
  margin-bottom: 30px;
}

.page-header h2 {
  margin: 0;
  font-size: 24px;
  color: #303133;
}

.subtitle {
  margin: 10px 0 0;
  color: #909399;
  font-size: 14px;
}

.content-container {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.upload-card {
  margin-bottom: 20px;
}

.video-upload {
  width: 100%;
}

.analysis-list {
  margin-top: 20px;
}

.filename {
  display: inline-block;
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.text-muted {
  color: #909399;
  font-size: 12px;
}

.results-header {
  margin-bottom: 20px;
}

.results-header h3 {
  margin: 0 0 10px 0;
  font-size: 20px;
  color: #303133;
}

.results-header p {
  margin: 5px 0;
  color: #606266;
}

.result-source-row {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.result-source-hint {
  font-size: 12px;
  color: #909399;
}

.result-source-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.result-source-cell-hint {
  font-size: 12px;
  color: #909399;
  line-height: 1.4;
}

.result-notice-card {
  margin-top: 12px;
  padding: 12px 14px;
  background: #f4f8ff;
  border: 1px solid #d9ecff;
  border-radius: 10px;
}

.result-notice-title {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}

.result-notice-text {
  font-size: 13px;
  line-height: 1.7;
  color: #606266;
}

.result-status-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 10px;
  margin-bottom: 10px;
}

.result-status-item {
  padding: 10px 12px;
  background: #ffffff;
  border-radius: 8px;
  border: 1px solid #e4ecf7;
}

.result-status-label {
  display: block;
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}

.result-status-value {
  display: block;
  font-size: 13px;
  color: #303133;
  font-weight: 600;
}

.summary-content {
  padding: 10px 0;
}

.analysis-video-section {
  margin-bottom: 20px;
}

.clip-analysis-section {
  margin-bottom: 20px;
}

.clip-analysis-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.clip-analysis-hint {
  font-size: 12px;
  color: #909399;
}

.clip-analysis-form {
  margin-bottom: 16px;
}

.clip-form-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.clip-duration-display {
  line-height: 32px;
  color: #606266;
  font-size: 13px;
}

.clip-analysis-notice {
  margin-top: 10px;
  padding: 10px 12px;
  background: #fdf6ec;
  color: #8a5a00;
  border-radius: 8px;
  font-size: 13px;
}

.clip-analysis-list {
  margin-top: 12px;
}

.clip-analysis-empty {
  color: #909399;
  font-size: 13px;
}

.clip-analysis-items {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}

.clip-analysis-item {
  text-align: left;
  border: 1px solid #ebeef5;
  background: #fff;
  border-radius: 10px;
  padding: 12px;
  cursor: pointer;
}

.clip-analysis-item-title {
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.clip-analysis-item-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  color: #909399;
}

.clip-analysis-detail {
  margin-top: 20px;
}

.clip-analysis-detail-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.clip-detail-subtext {
  margin-left: 8px;
  color: #909399;
  font-size: 12px;
}

.clip-analysis-error {
  margin-bottom: 12px;
  padding: 10px 12px;
  background: #fef0f0;
  color: #c45656;
  border-radius: 8px;
  font-size: 13px;
}

.clip-analysis-result-summary {
  margin-top: 16px;
}

.clip-timeline-section {
  margin-top: 16px;
}

.video-section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.video-section-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.video-section-hint {
  font-size: 12px;
  color: #909399;
}

.analysis-video-player {
  width: 100%;
  max-height: 420px;
  border-radius: 10px;
  background: #000;
}

.video-empty-state {
  padding: 16px 18px;
  border-radius: 10px;
  background: #fafafa;
  border: 1px dashed #dcdfe6;
  color: #606266;
  line-height: 1.7;
  font-size: 13px;
}

.video-empty-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}

.video-empty-meta {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.player-stats-hint {
  margin-bottom: 12px;
  padding: 12px 14px;
  border-radius: 8px;
  background: #f4f8ff;
  color: #606266;
  font-size: 13px;
  line-height: 1.6;
}

.analysis-summary-section {
  margin-top: 20px;
}

.team-comparison-overview {
  margin-bottom: 16px;
}

.comparison-badge {
  display: inline-block;
  padding: 8px 14px;
  border-radius: 999px;
  background: #ecf5ff;
  color: #409eff;
  font-weight: 600;
}

.team-comparison-metrics {
  margin-bottom: 8px;
}

.comparison-item {
  padding: 12px;
  border-radius: 8px;
  background: #f7f9fc;
  text-align: center;
  margin-bottom: 12px;
}

.comparison-label {
  font-size: 13px;
  color: #606266;
  margin-bottom: 6px;
}

.comparison-value {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.analysis-summary-list {
  margin: 0;
  padding-left: 18px;
  color: #606266;
  line-height: 1.8;
}

.analysis-summary-list li + li {
  margin-top: 8px;
}

.explanation-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.explanation-item {
  padding: 12px 14px;
  border-radius: 8px;
  background: #f8fafc;
}

.explanation-label {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}

.explanation-text {
  font-size: 13px;
  line-height: 1.7;
  color: #606266;
}

.team-comparison-summary {
  margin-top: 10px;
}

.event-timeline {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.timeline-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.timeline-header-hint {
  font-size: 12px;
  color: #909399;
  font-weight: 400;
}

.event-timeline-item {
  width: 100%;
  border: 1px solid #ebeef5;
  border-radius: 10px;
  background: #fff;
  padding: 14px 16px;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.event-timeline-item:hover {
  border-color: #409eff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.12);
}

.event-timeline-item:disabled {
  cursor: not-allowed;
  opacity: 0.65;
  box-shadow: none;
}

.event-timeline-item:disabled:hover {
  border-color: #ebeef5;
  box-shadow: none;
}

.event-timeline-main {
  flex: 1;
  min-width: 0;
}

.event-timeline-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
  font-weight: 600;
  color: #303133;
  flex-wrap: wrap;
}

.event-timeline-desc {
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
}

.event-timeline-meta {
  min-width: 110px;
  text-align: right;
}

.event-timeline-time {
  font-size: 13px;
  font-weight: 600;
  color: #409eff;
  margin-bottom: 4px;
}

.event-timeline-reliability {
  margin-bottom: 6px;
}

.event-timeline-seek {
  font-size: 12px;
  color: #909399;
}

.summary-item {
  margin-bottom: 10px;
  display: flex;
  justify-content: space-between;
}

.summary-item .label {
  color: #606266;
  font-weight: 500;
}

.summary-item .value {
  color: #303133;
  font-weight: 600;
}

.source-reason {
  align-items: flex-start;
}

.source-reason .value {
  max-width: 70%;
  text-align: right;
  white-space: normal;
  word-break: break-word;
}

.summary-hint-block {
  margin-top: 14px;
  padding: 10px 12px;
  background: #fafafa;
  border-radius: 8px;
  color: #606266;
  font-size: 13px;
  line-height: 1.7;
}

.technical-analysis {
  padding: 20px 0;
}

.technical-analysis h4 {
  margin: 0 0 20px 0;
  font-size: 18px;
  color: #303133;
}

.action-summary {
  margin-top: 28px;
}

.action-card {
  text-align: center;
}

.player-highlights {
  margin-top: 28px;
}

.highlight-card {
  text-align: center;
}

.highlight-label {
  font-size: 14px;
  color: #606266;
  margin-bottom: 8px;
}

.highlight-player {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}

.highlight-value {
  font-size: 13px;
  color: #67c23a;
}

.highlight-summary-list {
  margin-top: 14px;
}

.action-name {
  font-size: 14px;
  color: #606266;
  margin-bottom: 8px;
}

.action-value {
  font-size: 22px;
  font-weight: 600;
  color: #67c23a;
}

.metric-name {
  font-size: 14px;
  color: #606266;
  margin-bottom: 5px;
}

.metric-value {
  font-size: 24px;
  font-weight: 600;
  color: #409EFF;
  margin-bottom: 5px;
}

.metric-desc {
  font-size: 12px;
  color: #909399;
}

@media (max-width: 768px) {
  .event-timeline-item {
    flex-direction: column;
  }

  .event-timeline-meta {
    min-width: 0;
    text-align: left;
  }
}

.no-results {
  text-align: center;
  padding: 40px 0;
}

/* 分片上传样式 */
.chunked-upload-progress {
  margin-top: 20px;
  padding: 15px;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  background-color: #f5f7fa;
}

.progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.progress-header span {
  font-weight: 600;
  color: #303133;
}

.upload-progress-bar {
  margin-bottom: 10px;
}

.progress-details {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #909399;
}

.progress-details span {
  margin-right: 15px;
}

/* 分析进度样式 */
.progress-text {
  font-size: 12px;
  color: #606266;
  text-align: center;
}
</style>
