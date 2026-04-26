<template>
  <div class="video-analysis-page">
    <div class="page-header">
      <h2>视频素材复盘</h2>
      <p class="subtitle">上传比赛视频素材，截取关键回合，并完成教练复盘场景下的 AI 辅助分析。</p>
    </div>

    <div class="content-container">
      <!-- 上传区域 -->
      <div class="upload-section">
        <el-card class="upload-card">
          <template #header>
            <div class="clearfix">
              <span>上传比赛视频素材</span>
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
                <div class="el-upload__text">将视频文件拖到此处，或 <em>点击上传</em></div>
                <template #tip>
                  <div class="el-upload__tip">支持 MP4、AVI、MOV 等格式，最大 500MB</div>
                </template>
              </el-upload>
              
              <!-- 分片上传进度显示 -->
              <div v-if="chunkedUpload.isUploading" class="chunked-upload-progress">
                <div class="progress-header">
                  <span>正在上传大文件：{{ chunkedUpload.fileName }}</span>
                  <el-button type="text" @click="cancelUpload" size="small">取消</el-button>
                </div>
                <el-progress 
                  :percentage="chunkedUpload.progress" 
                  :stroke-width="8"
                  :format="formatProgressText"
                  status="success"
                  class="upload-progress-bar" />
                <div class="progress-details">
                  <span>进度：{{ chunkedUpload.uploadedChunks }}/{{ chunkedUpload.totalChunks }} 分片</span>
                  <span v-if="chunkedUpload.uploadSpeed > 0">速度：{{ chunkedUpload.uploadSpeed }} KB/s</span>
                  <span v-if="chunkedUpload.estimatedTime > 0">预计剩余时间: {{ chunkedUpload.estimatedTime }} 秒</span>
                </div>
              </div>
            </el-form-item>
          </el-form>
        </el-card>
      </div>

      <!-- 素材记录列表 -->
      <div class="analysis-list">
        <el-card>
          <template #header>
            <div class="clearfix">
              <span>视频素材记录</span>
              <el-button type="primary" size="small" @click="refreshList" style="float: right">
                <i class="el-icon-refresh"></i> 刷新列表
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
                  进入复盘
                </el-button>
                <el-button
                  v-if="row.status === 'failed'"
                  type="warning"
                  size="small"
                  @click="retryAnalysis(row)">
                  重新处理
                </el-button>
                <el-button
                  v-if="row.status === 'processing'"
                  type="info"
                  size="small"
                  @click="checkStatus(row)">
                  查看进度
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </div>
    </div>

    <!-- 素材查看对话框 -->
    <el-dialog
      title="比赛视频素材"
      v-model="resultsDialogVisible"
      width="80%"
      top="5vh">
      <div v-if="currentAnalysis">
        <div class="results-header">
          <h3>{{ currentAnalysis.match_info.event_name }}</h3>
          <p>{{ currentAnalysis.match_info.team_a }} vs {{ currentAnalysis.match_info.team_b }}</p>
          <p class="text-muted">{{ formatDateTime(currentAnalysis.match_info.match_time) }}</p>
          <p class="text-muted">片段复盘工作台</p>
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
          <div v-if="getCurrentMaterialNotice()" class="result-notice-card">
            <div class="result-notice-title">素材说明</div>
            <div v-if="getCurrentMaterialStatusItems().length" class="result-status-grid">
              <div
                v-for="item in getCurrentMaterialStatusItems()"
                :key="item.key"
                class="result-status-item">
                <span class="result-status-label">{{ item.label }}</span>
                <span class="result-status-value">{{ item.value }}</span>
              </div>
            </div>
            <div class="result-notice-text">{{ getCurrentMaterialNotice() }}</div>
          </div>
        </div>
        
        <div class="results-content">
          <div class="analysis-video-section">
            <el-card>
              <template #header>
                <div class="video-section-header">
                  <span>比赛视频素材</span>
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
                  <div>
                    <div class="clip-analysis-title">片段复盘</div>
                    <div class="clip-analysis-subtitle">从整场素材中选择单个回合或关键连续片段，发起回合分析与片段复盘。</div>
                  </div>
                  <span class="clip-analysis-hint">建议优先分析 10–60 秒的活球片段。</span>
                </div>
              </template>

              <div class="clip-analysis-form">
                <div class="clip-workflow-banner">
                  <div class="clip-workflow-title">片段复盘主流程</div>
                  <div class="clip-workflow-text">定位关键回合，截取短片段，结合关键事件和 AI 辅助建议完成教练复盘。</div>
                </div>
                <div class="clip-guidance-grid">
                  <div class="clip-guidance-card">
                    <div class="clip-guidance-title">推荐片段</div>
                    <div class="clip-guidance-text">快攻、传切配合、挡拆、投篮终结、攻防转换等连续回合。</div>
                  </div>
                  <div class="clip-guidance-card">
                    <div class="clip-guidance-title">谨慎选择</div>
                    <div class="clip-guidance-text">暂停、热身、死球等待等片段可能无法形成有效回合分析。</div>
                  </div>
                </div>
                <el-row :gutter="12">
                  <el-col :span="6">
                    <div class="clip-field-label">开始时间</div>
                    <el-input-number v-model="clipForm.start_time" :min="0" :step="1" label="开始秒数" style="width: 100%" />
                  </el-col>
                  <el-col :span="6">
                    <div class="clip-field-label">结束时间</div>
                    <el-input-number v-model="clipForm.end_time" :min="0" :step="1" label="结束秒数" style="width: 100%" />
                  </el-col>
                  <el-col :span="4">
                    <div class="clip-duration-display">
                      <div class="clip-field-label">片段时长</div>
                      <div class="clip-duration-value">{{ getCurrentClipDuration() }} 秒</div>
                    </div>
                  </el-col>
                  <el-col :span="8" class="clip-form-actions">
                    <el-button size="small" @click="setCurrentTimeAsClipStart">当前播放时间设为开始</el-button>
                    <el-button size="small" @click="setCurrentTimeAsClipEnd">当前播放时间设为结束</el-button>
                    <el-button type="primary" :loading="clipSubmitting" @click="analyzeCurrentClip">开始回合分析</el-button>
                  </el-col>
                </el-row>
                <div v-if="getCurrentPlaybackMessage() && !canRenderBrowserVideo()" class="clip-analysis-notice">
                  整场素材当前不可直接回看时，仍可手动输入开始与结束时间发起片段复盘。
                </div>
                <div class="clip-analysis-tip-list">
                  <div class="clip-analysis-tip-item">建议优先选择 <strong>10–60 秒</strong> 的活球片段。</div>
                  <div class="clip-analysis-tip-item">若目标是回合复盘，优先挑选快攻、传切、挡拆、投篮终结、攻防转换等连续片段。</div>
                </div>
              </div>

              <div class="clip-analysis-list" v-loading="clipAnalysisLoading">
                <div class="clip-list-header">
                  <div class="analysis-section-title">片段复盘列表</div>
                  <div class="clip-list-hint">优先查看“有效片段”，再结合“结果较少”片段做人工回看判断。</div>
                </div>
                <div v-if="!clipAnalysisList.length" class="clip-analysis-empty">
                  暂无片段复盘记录，可先选择一个关键回合开始回合分析。
                </div>
                <div v-else class="clip-analysis-items">
                  <button
                    v-for="clip in clipAnalysisList"
                    :key="clip.id"
                    type="button"
                    class="clip-analysis-item"
                    @click="viewClipAnalysisDetail(clip.id)">
                    <div class="clip-analysis-item-title">
                      回合 {{ clip.start_time }}s - {{ clip.end_time }}s
                    </div>
                    <div class="clip-analysis-item-focus">{{ getClipFocusLabel(clip) }}</div>
                    <div class="clip-analysis-item-meta">
                      <el-tag size="small" :type="getClipStatusTagType(clip.status)">{{ clip.status_display || clip.status }}</el-tag>
                      <span>{{ clip.duration }} 秒</span>
                      <span>动作 {{ getClipActionCount(clip) }}</span>
                      <span>战术 {{ getClipTacticCount(clip) }}</span>
                    </div>
                    <div class="clip-analysis-item-meta clip-analysis-item-meta-secondary">
                      <el-tag size="small" effect="plain" :type="getClipValidityTagType(clip)">
                        {{ getClipValidityLabel(clip) }}
                      </el-tag>
                      <span>{{ getClipSummaryLine(clip) }}</span>
                    </div>
                    <div class="clip-analysis-item-action">点击查看回合分析</div>
                  </button>
                </div>
              </div>

              <div v-if="selectedClipAnalysis" class="clip-analysis-detail">
                <el-divider>回合分析</el-divider>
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

                <div
                  v-if="getSelectedClipEffectivenessFeedback()"
                  :class="['clip-effectiveness-card', { 'is-low-value': isSelectedClipLowValue() }]">
                  <div class="clip-effectiveness-title">
                    <span>片段有效性：{{ getSelectedClipEffectivenessLabel() }}</span>
                    <el-tag size="small" :type="getSelectedClipEffectivenessTagType()">
                      {{ isSelectedClipLowValue() ? '建议重新选段' : '可继续复盘' }}
                    </el-tag>
                  </div>
                  <div class="clip-effectiveness-text">{{ getSelectedClipEffectivenessFeedback() }}</div>
                  <div v-if="getSelectedClipSuggestedNextStep()" class="clip-effectiveness-text clip-effectiveness-next">
                    下一步建议：{{ getSelectedClipSuggestedNextStep() }}
                  </div>
                </div>

                <div v-if="hasSelectedClipDiagnostics()" class="clip-explanation-section">
                  <div class="analysis-section-title">分析诊断</div>
                  <el-row :gutter="12" class="clip-overview-grid">
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">采样密度：</span>
                          <span class="value">{{ getSelectedClipSamplingLabel() }}</span>
                        </div>
                        <div class="clip-summary-note">{{ getSelectedClipProcessedFramesSummary() }}</div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">检测结果：</span>
                          <span class="value">{{ getSelectedClipDetectionSummary() }}</span>
                        </div>
                        <div class="clip-summary-note">球员检测 {{ getSelectedClipDiagnostics().player_detections || 0 }} 次，篮球检测 {{ getSelectedClipDiagnostics().ball_detections || 0 }} 次。</div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">稳定轨迹：</span>
                          <span class="value">{{ getSelectedClipDiagnostics().stable_tracks || 0 }}</span>
                        </div>
                        <div class="clip-summary-note">{{ getSelectedClipConfidenceSummaryLine() }}</div>
                      </el-card>
                    </el-col>
                  </el-row>

                  <div class="clip-bullet-list">
                    <div class="clip-bullet-item">
                      动作候选 {{ getSelectedClipDiagnostics().action_candidates || 0 }} 个，战术候选 {{ getSelectedClipDiagnostics().tactic_candidates || 0 }} 个。
                    </div>
                    <div v-if="getSelectedClipLowValueReason()" class="clip-bullet-item">
                      为什么结果少：{{ getSelectedClipLowValueReason() }}
                    </div>
                    <div v-else class="clip-bullet-item">
                      {{ getSelectedClipConfidenceSummaryLine() }}
                    </div>
                  </div>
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
                  <div class="analysis-section-title">回合分析</div>
                  <el-row :gutter="12" class="clip-overview-grid">
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">回合状态：</span>
                          <span class="value">{{ getClipValidityLabel(selectedClipAnalysis) }}</span>
                        </div>
                        <div class="clip-summary-note">{{ getClipSummaryLine(selectedClipAnalysis) }}</div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">动作数量：</span>
                          <span class="value">{{ getClipActionCount(selectedClipAnalysis) }}</span>
                        </div>
                        <div class="clip-summary-note">{{ getSelectedClipActionSummaryLine() }}</div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">战术数量：</span>
                          <span class="value">{{ getClipTacticCount(selectedClipAnalysis) }}</span>
                        </div>
                        <div class="clip-summary-note">{{ getSelectedClipTacticSummaryLine() }}</div>
                      </el-card>
                    </el-col>
                  </el-row>

                  <el-row :gutter="12">
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">持球推进：</span>
                          <span class="value">{{ getSelectedClipMetricValue('ball_advances') }}</span>
                        </div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">传球发起：</span>
                          <span class="value">{{ getSelectedClipMetricValue('pass_initiations') }}</span>
                        </div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">出手尝试：</span>
                          <span class="value">{{ getSelectedClipMetricValue('shot_attempts') }}</span>
                        </div>
                      </el-card>
                    </el-col>
                  </el-row>

                  <el-row :gutter="12" class="clip-insight-grid">
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">主要组织点：</span>
                          <span class="value">{{ getSelectedClipHighlightName('top_playmaker') }}</span>
                        </div>
                        <div class="clip-summary-note">{{ getSelectedClipHighlightText('top_playmaker') }}</div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">主要终结点：</span>
                          <span class="value">{{ getSelectedClipHighlightName('top_scorer') }}</span>
                        </div>
                        <div class="clip-summary-note">{{ getSelectedClipHighlightText('top_scorer') }}</div>
                      </el-card>
                    </el-col>
                    <el-col :span="8">
                      <el-card shadow="never">
                        <div class="summary-item">
                          <span class="label">快攻参与：</span>
                          <span class="value">{{ getSelectedClipMetricValue('fast_break_involvement') }}</span>
                        </div>
                        <div class="clip-summary-note">{{ getSelectedClipFastBreakHint() }}</div>
                      </el-card>
                    </el-col>
                  </el-row>

                  <div v-if="getSelectedClipActionSummaryItems().length" class="clip-explanation-section">
                    <div class="analysis-section-title">关键动作</div>
                    <div class="clip-tag-list">
                      <div
                        v-for="item in getSelectedClipActionSummaryItems()"
                        :key="`action-${item.key}`"
                        class="clip-tag-item">
                        <span class="clip-tag-label">{{ item.label }}</span>
                        <span class="clip-tag-value">{{ item.value }}</span>
                      </div>
                    </div>
                  </div>

                  <div v-if="getSelectedClipTacticSummaryItems().length" class="clip-explanation-section">
                    <div class="analysis-section-title">战术摘要</div>
                    <div class="clip-tag-list">
                      <div
                        v-for="item in getSelectedClipTacticSummaryItems()"
                        :key="`tactic-summary-${item.key}`"
                        class="clip-tag-item">
                        <span class="clip-tag-label">{{ item.label }}</span>
                        <span class="clip-tag-value">{{ item.value }}</span>
                      </div>
                    </div>
                  </div>

                  <div v-if="getSelectedClipRoleReasons().length" class="clip-explanation-section">
                    <div class="analysis-section-title">角色判断</div>
                    <div class="clip-bullet-list">
                      <div
                        v-for="item in getSelectedClipRoleReasons()"
                        :key="`role-${item.key}`"
                        class="clip-bullet-item">
                        {{ item.text }}
                      </div>
                    </div>
                  </div>

                  <div
                    v-if="getSelectedClipTacticExplanations().length && !isSelectedClipLowValue()"
                    class="clip-explanation-section">
                    <div class="analysis-section-title">战术解释</div>
                    <div class="clip-bullet-list">
                      <div
                        v-for="item in getSelectedClipTacticExplanations()"
                        :key="`tactic-${item.key}`"
                        class="clip-bullet-item">
                        {{ item.text }}
                      </div>
                    </div>
                  </div>

                  <div
                    v-if="getSelectedClipAdvice().length && !isSelectedClipLowValue()"
                    class="clip-explanation-section">
                    <div class="analysis-section-title">AI 辅助建议</div>
                    <div class="clip-bullet-list">
                      <div
                        v-for="(item, index) in getSelectedClipAdvice()"
                        :key="`advice-${index}`"
                        class="clip-bullet-item">
                        {{ item }}
                      </div>
                    </div>
                  </div>

                  <div v-else-if="isSelectedClipLowValue()" class="clip-explanation-section">
                    <div class="analysis-section-title">AI 辅助建议</div>
                    <div class="clip-bullet-list">
                      <div class="clip-bullet-item">
                        当前片段更适合作为素材回看，不建议直接据此形成完整战术结论。
                      </div>
                      <div class="clip-bullet-item">
                        建议重新选择包含传球、突破、投篮或攻防转换的活球回合作为复盘对象。
                      </div>
                    </div>
                  </div>

                  <div v-if="getSelectedClipEventTimeline().length" class="clip-timeline-section">
                    <div class="analysis-section-title">关键事件</div>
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

          <div class="analysis-overview-section">
            <el-card>
              <template #header>
                <div>视频概览</div>
              </template>
              <el-row :gutter="20">
                <el-col :span="12">
                  <div class="summary-item">
                    <span class="label">文件名：</span>
                    <span class="value">{{ currentAnalysis.original_filename || '--' }}</span>
                  </div>
                  <div class="summary-item">
                    <span class="label">视频时长：</span>
                    <span class="value">{{ formatDurationSeconds(currentAnalysis.duration) }}</span>
                  </div>
                  <div class="summary-item">
                    <span class="label">分辨率：</span>
                    <span class="value">{{ currentAnalysis.resolution || '--' }}</span>
                  </div>
                  <div class="summary-item">
                    <span class="label">上传时间：</span>
                    <span class="value">{{ formatDateTime(currentAnalysis.created_at) }}</span>
                  </div>
                </el-col>
                <el-col :span="12">
                  <div class="summary-item">
                    <span class="label">素材处理状态：</span>
                    <span class="value">{{ currentAnalysis.status_display || currentAnalysis.status || '--' }}</span>
                  </div>
                  <div class="summary-item">
                    <span class="label">整场回看：</span>
                    <span class="value">{{ canRenderBrowserVideo() ? '支持' : '暂不支持' }}</span>
                  </div>
                  <div class="summary-item">
                    <span class="label">回看提示：</span>
                    <span class="value">{{ getCurrentPlaybackMessage() || '--' }}</span>
                  </div>
                  <div class="summary-item">
                    <span class="label">片段复盘数量：</span>
                    <span class="value">{{ getClipAnalysisCount() }} 个</span>
                  </div>
                </el-col>
              </el-row>
            </el-card>
          </div>
        </div>
        
        <div class="no-results" v-if="!currentAnalysis">
          <el-empty description="暂无素材结果"></el-empty>
        </div>
      </div>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="resultsDialogVisible = false">关闭</el-button>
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
      clipForm: {
        start_time: 0,
        end_time: 15
      },
      clipAnalysisList: [],
      clipAnalysisLoading: false,
      clipSubmitting: false,
      selectedClipAnalysis: null,
      clipPollingTimer: null,
      // 分片上传状态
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
    // 娓呯悊杞
    this.cleanupPolling()
    this.stopClipPolling()
  },
  methods: {
    async loadMatches() {
      try {
        const response = await getMatches({ page_size: 100 })
        // request 拦截器已处理响应，这里直接使用 response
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
        // request 拦截器已处理响应，这里直接使用 response
        this.analysisList = response.results || response
        
        // 为正在处理的分析任务启动轮询
        this.analysisList.forEach(item => {
          if (item.status === 'processing') {
            this.startPolling(item.id)
          }
        })
      } catch (error) {
        console.error('加载素材记录失败:', error)
        this.$message.error('加载素材记录失败')
      } finally {
        this.loading = false
      }
    },
    
    beforeUpload(file) {
      const isVideo = file.type.startsWith('video/')
      const isLt500M = file.size / 1024 / 1024 < 500
      
      if (!isVideo) {
        this.$message.error('请上传视频文件')
        return false
      }
      
      // 如果文件大于 500MB，则使用分片上传
      if (!isLt500M) {
        // 检查是否已经选择比赛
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
        // request鎷︽埅鍣ㄥ凡缁忓鐞嗕簡鍝嶅簲锛岀洿鎺ヤ娇鐢╮esponse
        this.currentAnalysis = response
        this.pendingSeekTime = null
        this.pendingClipSeekTime = null
        this.selectedClipAnalysis = null
        this.clipAnalysisList = []
        this.clipForm.start_time = 0
        this.clipForm.end_time = 15
        this.resultsDialogVisible = true
        await this.loadClipAnalysisList()
      } catch (error) {
        console.error('获取素材结果失败:', error)
        this.$message.error('获取素材结果失败')
      }
    },
    async loadClipAnalysisList() {
      if (!this.currentAnalysis?.id) return
      this.clipAnalysisLoading = true
      try {
        const response = await getVideoClipAnalyses(this.currentAnalysis.id)
        this.clipAnalysisList = Array.isArray(response) ? response : (response.results || [])
      } catch (error) {
        console.error('加载片段分析列表失败:', error)
        this.$message.error('加载片段分析列表失败')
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
          console.error('轮询片段分析状态失败:', error)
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
        this.$message.success(response.message || '回合分析任务已启动')
        await this.loadClipAnalysisList()
        if (response.clip_analysis_id) {
          await this.viewClipAnalysisDetail(response.clip_analysis_id)
          this.startClipPolling(response.clip_analysis_id)
        }
      } catch (error) {
        console.error('创建片段复盘失败:', error)
        this.$message.error(error.message || '创建片段复盘失败')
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
        console.error('获取片段分析详情失败:', error)
        this.$message.error('获取片段分析详情失败')
      }
    },

    setCurrentTimeAsClipStart() {
      const video = this.$refs.analysisVideo
      if (!video) {
        this.$message.warning('当前整场素材不可播放，无法读取当前时间')
        return
      }
      this.clipForm.start_time = Math.floor(video.currentTime || 0)
    },

    setCurrentTimeAsClipEnd() {
      const video = this.$refs.analysisVideo
      if (!video) {
        this.$message.warning('当前整场素材不可播放，无法读取当前时间')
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
          
          // 如果状态变为 completed 或 failed，则停止轮询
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
            
            // 如果状态变为 completed 或 failed，则停止轮询
            if (response.status === 'completed' || response.status === 'failed') {
              this.stopPolling(analysisId)
            }
          }
        } catch (error) {
          console.error(`轮询分析状态失败 (ID: ${analysisId}):`, error)
          this.stopPolling(analysisId)
        }
      }, 5000) // 每 5 秒轮询一次
      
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
          
          // 鏇存柊涓婁紶閫熷害浼拌
          if (chunkIndex > 0) {
            const elapsedTime = (Date.now() - this.chunkedUpload.startTime) / 1000
            const uploadedBytes = (chunkIndex + 1) * CHUNK_SIZE
            this.chunkedUpload.uploadSpeed = Math.round(uploadedBytes / elapsedTime / 1024) // KB/s
            const remainingBytes = file.size - uploadedBytes
            this.chunkedUpload.estimatedTime = Math.round(remainingBytes / (this.chunkedUpload.uploadSpeed * 1024))
          }
        }
        
        // 瀹屾垚涓婁紶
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
    
    
    formatDurationSeconds(seconds) {
      const totalSeconds = Number(seconds || 0)
      if (!Number.isFinite(totalSeconds) || totalSeconds <= 0) return '--'

      const hours = Math.floor(totalSeconds / 3600)
      const minutes = Math.floor((totalSeconds % 3600) / 60)
      const remainSeconds = Math.floor(totalSeconds % 60)

      if (hours > 0) return `${hours}小时 ${minutes}分 ${remainSeconds}秒`
      if (minutes > 0) return `${minutes}分 ${remainSeconds}秒`
      return `${remainSeconds}秒`
    },

    getClipAnalysisCount() {
      if (Number.isFinite(Number(this.currentAnalysis?.clip_analysis_count))) {
        return Number(this.currentAnalysis.clip_analysis_count)
      }
      return this.clipAnalysisList.length
    },

    exportResults() {
      // 这里可以实现导出功能
      this.$message.info('当前页面以片段复盘为主，整场导出功能暂未开放。')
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
        return '可结合下方片段选择与事件定位进行回看'
      }
      if (this.hasCurrentVideoUrl()) {
        return '当前视频格式可能不支持浏览器在线播放'
      }
      return '当前未获取到可播放视频地址，将显示为提示信息'
    },

    getCurrentPlaybackMessage() {
      if (this.currentAnalysis?.playback_message) {
        return this.currentAnalysis.playback_message
      }
      if (!this.hasCurrentVideoUrl()) {
        return '当前分析记录没有可用的视频地址，暂时无法进行录像回看。'
      }
      return '当前视频格式可能不支持浏览器在线播放，建议使用 MP4（H.264）格式，或等待系统生成可播放版本。'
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
      return '当前片段视频不可播放，请检查片段生成状态。'
    },

    getCurrentClipDuration() {
      return Math.max(0, Number(this.clipForm.end_time || 0) - Number(this.clipForm.start_time || 0))
    },

    getSelectedClipEventTimeline() {
      return this.selectedClipAnalysis?.detection_results?.event_timeline || []
    },

    getClipDetectionResults(clip) {
      return clip?.detection_results || {}
    },

    getClipActionCount(clip) {
      return Number(this.getClipDetectionResults(clip).action_count || 0)
    },

    getClipTacticCount(clip) {
      const result = this.getClipDetectionResults(clip)
      const tacticMap = result.tactics_recognized || {}
      const directCount = Object.values(tacticMap).reduce((sum, value) => sum + Number(value || 0), 0)
      if (directCount > 0) return directCount
      return (result.event_timeline || []).filter(event => event.kind === 'tactic').length
    },

    isEffectiveClip(clip) {
      if (clip?.status !== 'completed') return false
      return this.getClipActionCount(clip) > 0 || this.getClipTacticCount(clip) > 0
    },

    getClipValidityLabel(clip) {
      if (clip?.status === 'failed') return '分析失败'
      if (clip?.status === 'processing' || clip?.status === 'pending') return '分析中'
      return this.isEffectiveClip(clip) ? '有效片段' : '结果较少'
    },

    getClipValidityTagType(clip) {
      if (clip?.status === 'failed') return 'danger'
      if (clip?.status === 'processing' || clip?.status === 'pending') return 'warning'
      return this.isEffectiveClip(clip) ? 'success' : 'info'
    },

    getClipSummaryLine(clip) {
      if (clip?.status === 'failed') {
        return clip.failure_reason || '片段分析未完成'
      }
      if (clip?.status === 'processing' || clip?.status === 'pending') {
        return '系统正在生成回合分析结果'
      }
      if (this.isEffectiveClip(clip)) {
        return '可用于回合分析与关键事件复盘'
      }
      return '可回看片段，但当前识别结果较少'
    },

    getClipFocusLabel(clip) {
      if (clip?.status === 'failed') return '片段分析失败'
      if (clip?.status === 'processing' || clip?.status === 'pending') return '正在生成回合分析'
      if (this.getClipTacticCount(clip) > 0) return '已识别关键战术线索'
      if (this.getClipActionCount(clip) > 0) return '已识别关键动作事件'
      return '可回看但识别结果较少'
    },

    getSelectedClipDetectionResults() {
      return this.selectedClipAnalysis?.detection_results || {}
    },

    getSelectedClipEffectiveness() {
      return this.getSelectedClipDetectionResults().clip_effectiveness || 'medium'
    },

    isSelectedClipLowValue() {
      return Boolean(this.getSelectedClipDetectionResults().is_low_value_clip)
    },

    getSelectedClipEffectivenessLabel() {
      return {
        high: '高',
        medium: '中',
        low: '低'
      }[this.getSelectedClipEffectiveness()] || '中'
    },

    getSelectedClipEffectivenessTagType() {
      return {
        high: 'success',
        medium: 'warning',
        low: 'danger'
      }[this.getSelectedClipEffectiveness()] || 'info'
    },

    getSelectedClipEffectivenessFeedback() {
      return this.getSelectedClipDetectionResults().clip_feedback || ''
    },

    getSelectedClipSuggestedNextStep() {
      return this.getSelectedClipDetectionResults().suggested_next_step || ''
    },

    getSelectedClipDiagnostics() {
      const diagnostics = this.getSelectedClipDetectionResults().diagnostics
      return diagnostics && typeof diagnostics === 'object' ? diagnostics : {}
    },

    hasSelectedClipDiagnostics() {
      const diagnostics = this.getSelectedClipDiagnostics()
      return Object.keys(diagnostics).length > 0
    },

    getSelectedClipSamplingLabel() {
      const interval = Number(this.getSelectedClipDiagnostics().sampling_interval || 1)
      if (interval <= 1) return '逐帧/极高'
      if (interval <= 2) return '高密度'
      if (interval <= 3) return '较高'
      if (interval <= 5) return '中等'
      return `间隔 ${interval} 帧`
    },

    getSelectedClipProcessedFramesSummary() {
      const diagnostics = this.getSelectedClipDiagnostics()
      const processed = Number(diagnostics.processed_frames || 0)
      const total = Number(diagnostics.total_frames || 0)
      if (processed > 0 && total > 0) {
        return `本次分析处理了 ${processed}/${total} 帧。`
      }
      if (processed > 0) {
        return `本次分析处理了 ${processed} 帧。`
      }
      return '当前未记录处理帧统计。'
    },

    getSelectedClipDetectionSummary() {
      const diagnostics = this.getSelectedClipDiagnostics()
      const players = Number(diagnostics.player_detections || 0)
      const ball = Number(diagnostics.ball_detections || 0)
      if (players <= 0 && ball <= 0) return '检测较少'
      if (players > 0 && ball <= 0) return '以球员检测为主'
      if (players > 0 && ball > 0) return '球员与篮球均有检测'
      return '基础检测可用'
    },

    getSelectedClipConfidenceSummaryLine() {
      const confidenceSummary = this.getSelectedClipDiagnostics().confidence_summary || {}
      return confidenceSummary.summary || '当前片段可结合关键事件和视频回看继续判断。'
    },

    getSelectedClipLowValueReason() {
      return this.getSelectedClipDiagnostics().low_value_reason || ''
    },

    getSelectedClipActionMap() {
      return this.getSelectedClipDetectionResults().actions_recognized || {}
    },

    getSelectedClipTacticMap() {
      return this.getSelectedClipDetectionResults().tactics_recognized || {}
    },

    getSelectedClipPlayerStats() {
      const playerStats = this.getSelectedClipDetectionResults().player_stats
      return Array.isArray(playerStats) ? playerStats : []
    },

    getSelectedClipMetricValue(key) {
      const total = this.getSelectedClipPlayerStats()
        .reduce((sum, player) => sum + Number(player?.[key] || 0), 0)
      return total
    },

    getSelectedClipHighlight(field) {
      return this.getSelectedClipDetectionResults().player_highlights?.[field] || {}
    },

    getSelectedClipHighlightName(field) {
      const item = this.getSelectedClipHighlight(field)
      return item?.name || '--'
    },

    getSelectedClipHighlightText(field) {
      const item = this.getSelectedClipHighlight(field)
      if (!item?.name) {
        if (field === 'top_playmaker') return '当前片段中暂未形成明确的组织核心。'
        if (field === 'top_scorer') return '当前片段中暂未形成明确的终结点。'
        return '当前片段暂无明确角色亮点。'
      }

      const metricMap = {
        pass_initiations: '次传球发起',
        assists: '次助攻',
        field_goal_attempted: '次出手尝试',
        points: '分',
        ball_advances: '次持球推进',
      }
      const metricLabel = metricMap[item.metric] || item.metric || '项贡献'
      return `${item.name}贡献 ${item.value ?? 0} ${metricLabel}`
    },

    getSelectedClipFastBreakHint() {
      const count = this.getSelectedClipMetricValue('fast_break_involvement')
      if (count > 0) {
        return '该片段中存在较明显的快攻或攻防转换参与。'
      }
      return '当前片段未形成明显的快攻参与迹象。'
    },

    getSelectedClipActionSummaryItems() {
      const actionMap = this.getSelectedClipActionMap()
      const labelMap = {
        dribbling: '持球推进',
        passing: '传球发起',
        shooting: '出手尝试',
        rebounding: '篮板参与',
        stealing: '抢断参与',
        blocking: '封盖参与'
      }

      return Object.entries(actionMap)
        .map(([key, value]) => ({
          key,
          label: labelMap[key] || key,
          value: Number(value || 0)
        }))
        .filter(item => item.value > 0)
    },

    getSelectedClipActionSummaryLine() {
      const items = this.getSelectedClipActionSummaryItems()
      if (!items.length) return '当前片段动作识别结果较少，建议优先查看关键事件时间轴。'
      return `已识别 ${items.map(item => `${item.label}${item.value}次`).join('、')}。`
    },

    getSelectedClipTacticSummaryItems() {
      const tacticMap = this.getSelectedClipTacticMap()
      const labelMap = {
        fast_break: '快攻',
        pick_and_roll: '挡拆',
        zone_defense: '区域联防',
        isolation: '单打',
        man_to_man: '人盯人'
      }

      return Object.entries(tacticMap)
        .map(([key, value]) => ({
          key,
          label: labelMap[key] || key,
          value: Number(value || 0)
        }))
        .filter(item => item.value > 0)
    },

    getSelectedClipTacticSummaryLine() {
      const items = this.getSelectedClipTacticSummaryItems()
      if (!items.length) return '当前片段暂未形成明确战术识别，可结合动作时间轴和视频回看判断。'
      return `当前片段识别到 ${items.map(item => `${item.label}${item.value}次`).join('、')}。`
    },

    getSelectedClipRoleReasons() {
      const items = this.getSelectedClipDetectionResults().analysis_explanations?.player_role_reasons
      if (!Array.isArray(items)) return []
      return items
        .map((item, index) => {
          if (typeof item === 'string') {
            return { key: `text-${index}`, text: item }
          }
          return {
            key: item?.key || item?.role || `role-${index}`,
            text: item?.text || item?.reason || item?.description || ''
          }
        })
        .filter(item => item.text)
    },

    getSelectedClipTacticExplanations() {
      const items = this.getSelectedClipDetectionResults().analysis_explanations?.tactic_reasons
      if (!Array.isArray(items)) return []
      return items
        .map((item, index) => {
          if (typeof item === 'string') {
            return { key: `text-${index}`, text: item }
          }
          return {
            key: item?.key || item?.type || `item-${index}`,
            text: item?.text || item?.reason || item?.description || ''
          }
        })
        .filter(item => item.text)
    },

    getSelectedClipAdvice() {
      const advice = this.getSelectedClipDetectionResults().analysis_summary?.recommendations
      return Array.isArray(advice) ? advice : []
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

    getEventTagType(kind) {
      return kind === 'tactic' ? 'warning' : 'success'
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

    getResultSourceTagType(source) {
      if (source === 'real') return 'success'
      if (source === 'fallback') return 'warning'
      return 'info'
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

    
    getCurrentMaterialNotice() {
      const source = this.getCurrentResultSource()
      const failureReason = this.getCurrentFailureReason()

      if (source === 'fallback') {
        return failureReason
          ? `当前整场分析未稳定完成，页面保留该视频作为素材入口。建议优先选择关键片段进行 AI 辅助复盘。失败原因：${failureReason}`
          : '当前整场分析未稳定完成，页面保留该视频作为素材入口。建议优先选择关键片段进行 AI 辅助复盘。'
      }

      if (this.getCurrentSamplingMode()) {
        return '当前整场视频主要作为素材与片段选择来源使用。若整场回看受限或整场分析信息较弱，建议直接选择 15 到 60 秒关键片段进行 AI 辅助复盘。'
      }

      return '当前页面以比赛视频素材和片段分析为主。整场视频用于回看、定位关键时间点和创建片段，不再作为整场 AI 结论展示。'
    },

    getCurrentMaterialStatusItems() {
      const items = [
        {
          key: 'source',
          label: '素材类型',
          value: '比赛视频素材'
        },
        {
          key: 'stage',
          label: '分析状态',
          value: this.currentAnalysis?.status_display || this.currentAnalysis?.status || ''
        },
        {
          key: 'playback',
          label: '回看状态',
          value: this.canRenderBrowserVideo() ? '支持在线播放' : '暂不支持在线播放'
        },
        {
          key: 'clips',
          label: '片段分析数量',
          value: `${this.getClipAnalysisCount()} 个`
        }
      ]

      return items.filter(item => item.value)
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
  line-height: 1.3;
  word-break: keep-all;
}

.subtitle {
  margin: 10px 0 0;
  color: #909399;
  font-size: 14px;
  line-height: 1.6;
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

.clip-analysis-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 4px;
}

.clip-analysis-subtitle {
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
}

.clip-analysis-hint {
  font-size: 12px;
  color: #909399;
}

.clip-analysis-form {
  margin-bottom: 16px;
}

.clip-workflow-banner {
  margin-bottom: 14px;
  padding: 12px 14px;
  border-radius: 10px;
  background: linear-gradient(135deg, #f5f9ff 0%, #eef5ff 100%);
  border: 1px solid #dce8ff;
}

.clip-workflow-title {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}

.clip-workflow-text {
  font-size: 13px;
  line-height: 1.7;
  color: #606266;
}

.clip-guidance-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.clip-guidance-card {
  padding: 12px 14px;
  border-radius: 10px;
  background: #f7f9fc;
  border: 1px solid #e8edf5;
}

.clip-guidance-title {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}

.clip-guidance-text {
  font-size: 13px;
  line-height: 1.7;
  color: #606266;
}

.clip-field-label {
  margin-bottom: 6px;
  font-size: 12px;
  color: #909399;
}

.clip-form-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.clip-duration-display {
  color: #606266;
  font-size: 13px;
  min-height: 32px;
}

.clip-duration-value {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.clip-analysis-notice {
  margin-top: 10px;
  padding: 10px 12px;
  background: #fdf6ec;
  color: #8a5a00;
  border-radius: 8px;
  font-size: 13px;
}

.clip-analysis-tip-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.clip-analysis-tip-item {
  font-size: 12px;
  line-height: 1.6;
  color: #606266;
}

.clip-analysis-list {
  margin-top: 12px;
}

.clip-list-header {
  margin-bottom: 10px;
}

.clip-list-hint {
  font-size: 12px;
  line-height: 1.6;
  color: #909399;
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
  margin-bottom: 6px;
}

.clip-analysis-item-focus {
  font-size: 12px;
  color: #409eff;
  margin-bottom: 8px;
}

.clip-analysis-item-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  color: #909399;
  gap: 8px;
  flex-wrap: wrap;
}

.clip-analysis-item-meta-secondary {
  margin-top: 8px;
  justify-content: flex-start;
}

.clip-analysis-item-action {
  margin-top: 10px;
  font-size: 12px;
  color: #67c23a;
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

.clip-effectiveness-card {
  margin-bottom: 14px;
  padding: 12px 14px;
  border-radius: 10px;
  background: #f7f9fc;
  border: 1px solid #e8edf5;
}

.clip-effectiveness-card.is-low-value {
  background: #fff8f2;
  border-color: #f3d19e;
}

.clip-effectiveness-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.clip-effectiveness-text {
  font-size: 13px;
  line-height: 1.7;
  color: #606266;
}

.clip-effectiveness-next {
  margin-top: 6px;
}

.clip-analysis-result-summary {
  margin-top: 16px;
}

.clip-overview-grid {
  margin-bottom: 12px;
}

.clip-insight-grid {
  margin-top: 12px;
}

.clip-summary-note {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.6;
  color: #606266;
}

.clip-explanation-section {
  margin-top: 16px;
}

.clip-bullet-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.clip-bullet-item {
  padding: 10px 12px;
  border-radius: 8px;
  background: #f7f9fc;
  color: #606266;
  line-height: 1.7;
  font-size: 13px;
}

.clip-tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.clip-tag-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 999px;
  background: #f4f8ff;
  color: #303133;
  font-size: 13px;
}

.clip-tag-label {
  color: #606266;
}

.clip-tag-value {
  font-weight: 600;
  color: #409eff;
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
  .video-analysis-page {
    padding: 14px;
    overflow-x: auto;
  }

  .page-header {
    margin-bottom: 20px;
  }

  .page-header h2 {
    font-size: 20px;
  }

  .subtitle {
    font-size: 13px;
  }

  .content-container,
  .results-content {
    min-width: 320px;
  }

  .analysis-list {
    overflow-x: auto;
  }

  .video-section-header,
  .clip-analysis-header,
  .clip-analysis-detail-header {
    align-items: flex-start;
  }

  .summary-item {
    flex-direction: column;
    gap: 4px;
  }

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

/* 鍒嗙墖涓婁紶鏍峰紡 */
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

/* 鍒嗘瀽杩涘害鏍峰紡 */
.progress-text {
  font-size: 12px;
  color: #606266;
  text-align: center;
}
</style>
