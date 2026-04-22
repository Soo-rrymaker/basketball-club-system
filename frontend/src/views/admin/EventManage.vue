<template>
  <div class="event-manage">
    <!-- 标签页切换 -->
    <el-tabs v-model="activeTab" @tab-click="handleTabClick">
      <!-- 赛事列表 -->
      <el-tab-pane label="赛事列表" name="event">
        <div class="page-header">
          <h2>赛事管理</h2>
          <el-button type="primary" @click="handleAddEvent">+ 新增赛事</el-button>
        </div>

        <div class="search-bar">
          <el-input 
            v-model="eventSearch" 
            placeholder="搜索赛事名称" 
            clearable 
            style="width: 250px"
            @clear="fetchEvents"
            @keyup.enter="fetchEvents"
          />
          <el-button type="primary" @click="fetchEvents">搜索</el-button>
          <el-button @click="resetEventSearch">重置</el-button>
        </div>

        <el-table :data="eventList" border stripe v-loading="eventLoading">
          <el-table-column label="序号" width="80" type="index" :index="rowIndex" />
          <el-table-column prop="name" label="赛事名称" width="180" />
          <el-table-column prop="type" label="类型" width="100">
            <template #default="{ row }">
              <el-tag>{{ getEventTypeText(row.type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="start_date" label="开始日期" width="120" />
          <el-table-column prop="end_date" label="结束日期" width="120" />
          <el-table-column prop="location" label="地点" width="150" />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="getEventStatusType(row.status)">
                {{ getEventStatusText(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" fixed="right" width="280">
            <template #default="{ row }">
              <el-button link type="primary" @click="handleEditEvent(row)">编辑</el-button>
              <el-button link type="primary" @click="handleViewMatches(row)">赛程</el-button>
              <el-button link type="primary" @click="handleViewRegistrations(row)">报名</el-button>
              <el-button link type="danger" @click="handleDeleteEvent(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="pagination">
          <el-pagination
            v-model:current-page="eventPage"
            v-model:page-size="eventPageSize"
            :total="eventTotal"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="fetchEvents"
            @current-change="fetchEvents"
          />
        </div>
      </el-tab-pane>

      <!-- 赛程管理 -->
      <el-tab-pane label="赛程管理" name="match">
        <div class="page-header">
          <h2>赛程管理</h2>
          <el-button type="primary" @click="handleAddMatch">+ 新增赛程</el-button>
        </div>

        <div class="search-bar">
          <el-select v-model="matchEventFilter" placeholder="选择赛事" clearable style="width: 200px" @change="fetchMatches">
            <el-option v-for="e in eventList" :key="e.id" :label="e.name" :value="e.id" />
          </el-select>
        </div>

        <el-table :data="matchList" border stripe v-loading="matchLoading">
          <el-table-column prop="id" label="ID" width="80" />
          <el-table-column prop="event_name" label="赛事" width="150" />
          <el-table-column prop="round" label="轮次" width="100">
            <template #default="{ row }">{{ getRoundText(row.round) }}</template>
          </el-table-column>
          <el-table-column prop="team_a" label="A队" width="120" />
          <el-table-column prop="team_b" label="B队" width="120" />
          <el-table-column label="比分" width="120">
            <template #default="{ row }">
              <span v-if="row.score_a !== null">{{ row.score_a }} : {{ row.score_b }}</span>
              <span v-else>-</span>
            </template>
          </el-table-column>
          <el-table-column prop="match_time" label="比赛时间" width="160" />
          <el-table-column prop="venue" label="场地" width="120" />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="getMatchStatusType(row.status)">
                {{ getMatchStatusText(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" fixed="right" width="200">
            <template #default="{ row }">
              <el-button link type="primary" @click="handleEditMatch(row)">编辑</el-button>
              <el-button link type="primary" @click="handleEnterScore(row)">录入比分</el-button>
              <el-button link type="danger" @click="handleDeleteMatch(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="pagination">
          <el-pagination
            v-model:current-page="matchPage"
            v-model:page-size="matchPageSize"
            :total="matchTotal"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="fetchMatches"
            @current-change="fetchMatches"
          />
        </div>
      </el-tab-pane>

      <!-- 赛事报名 -->
      <el-tab-pane label="赛事报名" name="registration">
        <div class="page-header">
          <h2>赛事报名</h2>
        </div>

        <div class="search-bar">
          <el-select v-model="regEventFilter" placeholder="选择赛事" clearable style="width: 200px" @change="fetchRegistrations">
            <el-option v-for="e in eventList" :key="e.id" :label="e.name" :value="e.id" />
          </el-select>
        </div>

        <el-table :data="registrationList" border stripe v-loading="regLoading">
          <el-table-column prop="id" label="ID" width="80" />
          <el-table-column prop="team_name" label="队伍名称" width="150" />
          <el-table-column prop="captain_name" label="队长" width="120" />
          <el-table-column prop="member_count" label="队员数" width="80" />
          <el-table-column prop="payment_status" label="支付状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.payment_status === 'paid' ? 'success' : 'danger'">
                {{ row.payment_status === 'paid' ? '已支付' : '未支付' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'registered' ? 'success' : 'info'">
                {{ row.status === 'registered' ? '已报名' : '已退赛' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="registration_time" label="报名时间" width="160" />
        </el-table>

        <div class="pagination">
          <el-pagination
            v-model:current-page="regPage"
            v-model:page-size="regPageSize"
            :total="regTotal"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="fetchRegistrations"
            @current-change="fetchRegistrations"
          />
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 赛事新增/编辑弹窗 -->
    <el-dialog v-model="eventDialogVisible" :title="eventDialogTitle" width="500px">
      <el-form :model="eventForm" :rules="eventRules" ref="eventFormRef" label-width="100px">
        <el-form-item label="赛事名称" prop="name">
          <el-input v-model="eventForm.name" />
        </el-form-item>
        <el-form-item label="赛事类型" prop="type">
          <el-select v-model="eventForm.type" style="width: 100%">
            <el-option label="3v3篮球赛" value="3v3" />
            <el-option label="5v5篮球赛" value="5v5" />
            <el-option label="技巧挑战赛" value="skill" />
          </el-select>
        </el-form-item>

        <el-form-item label="开始日期" prop="start_date">
            <el-date-picker 
            v-model="eventForm.start_date" 
            type="date" 
            value-format="YYYY-MM-DD"
            style="width: 100%" 
            />
        </el-form-item>

        <el-form-item label="结束日期" prop="end_date">
        <el-date-picker 
            v-model="eventForm.end_date" 
            type="date" 
            value-format="YYYY-MM-DD"
            style="width: 100%" 
        />
        </el-form-item>

        <el-form-item label="比赛地点" prop="location">
          <el-input v-model="eventForm.location" />
        </el-form-item>
        <el-form-item label="最多队伍数" prop="max_teams">
          <el-input-number v-model="eventForm.max_teams" :min="2" :max="32" style="width: 100%" />
        </el-form-item>
        <el-form-item label="报名费" prop="entry_fee">
          <el-input-number v-model="eventForm.entry_fee" :min="0" :step="50" style="width: 100%" />
        </el-form-item>
        <el-form-item label="赛事描述" prop="description">
          <el-input v-model="eventForm.description" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-select v-model="eventForm.status" style="width: 100%">
            <el-option label="报名中" value="registering" />
            <el-option label="进行中" value="ongoing" />
            <el-option label="已结束" value="ended" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="eventDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitEvent" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 赛程新增/编辑弹窗 -->
    <el-dialog v-model="matchDialogVisible" :title="matchDialogTitle" width="500px">
      <el-form :model="matchForm" :rules="matchRules" ref="matchFormRef" label-width="100px">
        <el-form-item label="所属赛事" prop="event">
          <el-select v-model="matchForm.event" style="width: 100%">
            <el-option v-for="e in eventList" :key="e.id" :label="e.name" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="轮次" prop="round">
          <el-select v-model="matchForm.round" style="width: 100%">
            <el-option label="小组赛" value="group" />
            <el-option label="四分之一决赛" value="quarter" />
            <el-option label="半决赛" value="semi" />
            <el-option label="决赛" value="final" />
          </el-select>
        </el-form-item>
        <el-form-item label="A队" prop="team_a">
          <el-input v-model="matchForm.team_a" />
        </el-form-item>
        <el-form-item label="B队" prop="team_b">
          <el-input v-model="matchForm.team_b" />
        </el-form-item>
        <el-form-item label="比赛时间" prop="match_time">
          <el-date-picker 
            v-model="matchForm.match_time" 
            type="datetime" 
            value-format="YYYY-MM-DD HH:mm:ss"
            style="width: 100%" 
          />
        </el-form-item>
        <el-form-item label="比赛场地" prop="venue">
          <el-input v-model="matchForm.venue" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-select v-model="matchForm.status" style="width: 100%">
            <el-option label="未开始" value="pending" />
            <el-option label="进行中" value="ongoing" />
            <el-option label="已结束" value="ended" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="matchDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitMatch" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 录入比分弹窗 -->
    <el-dialog v-model="scoreDialogVisible" title="录入比分" width="400px">
      <el-form :model="scoreForm" label-width="100px">
        <el-form-item label="A队">
          <span>{{ currentMatch?.team_a }}</span>
        </el-form-item>
        <el-form-item label="A队得分">
          <el-input-number v-model="scoreForm.score_a" :min="0" :max="200" />
        </el-form-item>
        <el-form-item label="B队">
          <span>{{ currentMatch?.team_b }}</span>
        </el-form-item>
        <el-form-item label="B队得分">
          <el-input-number v-model="scoreForm.score_b" :min="0" :max="200" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="scoreDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveScore" :loading="submitting">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { 
  getEvents, createEvent, updateEvent, deleteEvent,
  getMatches, createMatch, updateMatch, deleteMatch,
  getEventMatches
} from '@/api'

// ==================== 赛事管理 ====================
const eventList = ref([])
const eventLoading = ref(false)
const eventTotal = ref(0)
const eventPage = ref(1)
const eventPageSize = ref(10)
const eventSearch = ref('')
const currentPage = ref(1)
const pageSize = ref(10)
const rowIndex = (index) => {
  return (currentPage.value - 1) * pageSize.value + index + 1
}

const eventDialogVisible = ref(false)
const eventDialogTitle = ref('新增赛事')
const editingEventId = ref(null)
const eventFormRef = ref()

const eventForm = reactive({
  name: '',
  type: '3v3',
  start_date: '',
  end_date: '',
  location: '',
  max_teams: 16,
  entry_fee: 0,
  description: '',
  status: 'registering'
})

const eventRules = {
  name: [{ required: true, message: '请输入赛事名称', trigger: 'blur' }],
  type: [{ required: true, message: '请选择赛事类型', trigger: 'change' }],
  start_date: [{ required: true, message: '请选择开始日期', trigger: 'change' }],
  end_date: [{ required: true, message: '请选择结束日期', trigger: 'change' }],
  location: [{ required: true, message: '请输入比赛地点', trigger: 'blur' }]
}

const getEventTypeText = (type) => {
  const map = { '3v3': '3v3篮球赛', '5v5': '5v5篮球赛', skill: '技巧挑战赛' }
  return map[type] || type
}

const getEventStatusText = (status) => {
  const map = { registering: '报名中', ongoing: '进行中', ended: '已结束' }
  return map[status] || status
}

const getEventStatusType = (status) => {
  const map = { registering: 'warning', ongoing: 'primary', ended: 'info' }
  return map[status] || 'info'
}

const fetchEvents = async () => {
  eventLoading.value = true
  try {
    const params = { page: eventPage.value, page_size: eventPageSize.value, search: eventSearch.value }
    const res = await getEvents(params)
    eventList.value = res.results || res || []
    eventTotal.value = res.count || 0
  } catch (error) {
    ElMessage.error('获取赛事列表失败')
  } finally {
    eventLoading.value = false
  }
}

const resetEventSearch = () => {
  eventSearch.value = ''
  eventPage.value = 1
  fetchEvents()
}

const handleAddEvent = () => {
  editingEventId.value = null
  eventDialogTitle.value = '新增赛事'
  Object.assign(eventForm, {
    name: '', type: '3v3', start_date: '', end_date: '', location: '',
    max_teams: 16, entry_fee: 0, description: '', status: 'registering'
  })
  eventDialogVisible.value = true
}

const handleEditEvent = (row) => {
  editingEventId.value = row.id
  eventDialogTitle.value = '编辑赛事'
  Object.assign(eventForm, row)
  eventDialogVisible.value = true
}

const handleSubmitEvent = async () => {
  if (!eventFormRef.value) return
  await eventFormRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (editingEventId.value) {
        await updateEvent(editingEventId.value, eventForm)
        ElMessage.success('编辑成功')
      } else {
        await createEvent(eventForm)
        ElMessage.success('新增成功')
      }
      eventDialogVisible.value = false
      fetchEvents()
    } catch (error) {
      ElMessage.error('操作失败')
    } finally {
      submitting.value = false
    }
  })
}

const handleDeleteEvent = (row) => {
  ElMessageBox.confirm(`确定删除赛事"${row.name}"吗？`, '提示', { type: 'warning' })
    .then(async () => {
      await deleteEvent(row.id)
      ElMessage.success('删除成功')
      fetchEvents()
    })
    .catch(() => {})
}

// ==================== 赛程管理 ====================
const matchList = ref([])
const matchLoading = ref(false)
const matchTotal = ref(0)
const matchPage = ref(1)
const matchPageSize = ref(10)
const matchEventFilter = ref(null)

const matchDialogVisible = ref(false)
const matchDialogTitle = ref('新增赛程')
const editingMatchId = ref(null)
const matchFormRef = ref()

const matchForm = reactive({
  event: null,
  round: 'group',
  team_a: '',
  team_b: '',
  match_time: '',
  venue: '',
  status: 'pending'
})

const matchRules = {
  event: [{ required: true, message: '请选择赛事', trigger: 'change' }],
  round: [{ required: true, message: '请选择轮次', trigger: 'change' }],
  team_a: [{ required: true, message: '请输入A队名称', trigger: 'blur' }],
  team_b: [{ required: true, message: '请输入B队名称', trigger: 'blur' }],
  match_time: [{ required: true, message: '请选择比赛时间', trigger: 'change' }],
  venue: [{ required: true, message: '请输入比赛场地', trigger: 'blur' }]
}

const getRoundText = (round) => {
  const map = { group: '小组赛', quarter: '四分之一决赛', semi: '半决赛', final: '决赛' }
  return map[round] || round
}

const getMatchStatusText = (status) => {
  const map = { pending: '未开始', ongoing: '进行中', ended: '已结束' }
  return map[status] || status
}

const getMatchStatusType = (status) => {
  const map = { pending: 'info', ongoing: 'warning', ended: 'success' }
  return map[status] || 'info'
}

const fetchMatches = async () => {
  matchLoading.value = true
  try {
    const params = { page: matchPage.value, page_size: matchPageSize.value }
    if (matchEventFilter.value) {
      params.event = matchEventFilter.value
    }
    const res = await getMatches(params)
    matchList.value = res.results || res || []
    matchTotal.value = res.count || 0
  } catch (error) {
    ElMessage.error('获取赛程失败')
  } finally {
    matchLoading.value = false
  }
}

const handleAddMatch = () => {
  editingMatchId.value = null
  matchDialogTitle.value = '新增赛程'
  Object.assign(matchForm, {
    event: null, round: 'group', team_a: '', team_b: '', match_time: '', venue: '', status: 'pending'
  })
  matchDialogVisible.value = true
}

const handleEditMatch = (row) => {
  editingMatchId.value = row.id
  matchDialogTitle.value = '编辑赛程'
  Object.assign(matchForm, row)
  matchDialogVisible.value = true
}

const handleSubmitMatch = async () => {
  if (!matchFormRef.value) return
  await matchFormRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      // 转换字段名以匹配后端
      const submitData = {
        event: matchForm.event,
        round: matchForm.round,
        team_a: matchForm.team_a,
        team_b: matchForm.team_b,
        // 将日期时间格式从 "YYYY-MM-DD HH:mm:ss" 转换为 ISO 格式 "YYYY-MM-DDTHH:mm:ss"
        match_time: matchForm.match_time ? matchForm.match_time.replace(' ', 'T') : '',
        venue: matchForm.venue,
        status: matchForm.status
      }
      
      if (editingMatchId.value) {
        await updateMatch(editingMatchId.value, submitData)
        ElMessage.success('编辑成功')
      } else {
        await createMatch(submitData)
        ElMessage.success('新增成功')
      }
      matchDialogVisible.value = false
      fetchMatches()
    } catch (error) {
      console.error('提交失败:', error.response?.data)
      ElMessage.error('操作失败')
    } finally {
      submitting.value = false
    }
  })
}

const handleDeleteMatch = (row) => {
  ElMessageBox.confirm(`确定删除该赛程吗？`, '提示', { type: 'warning' })
    .then(async () => {
      await deleteMatch(row.id)
      ElMessage.success('删除成功')
      fetchMatches()
    })
    .catch(() => {})
}

// 录入比分
const scoreDialogVisible = ref(false)
const scoreForm = reactive({ score_a: 0, score_b: 0 })
const currentMatch = ref(null)

const handleEnterScore = (row) => {
  currentMatch.value = row
  scoreForm.score_a = row.score_a || 0
  scoreForm.score_b = row.score_b || 0
  scoreDialogVisible.value = true
}

const handleSaveScore = async () => {
  submitting.value = true
  try {
    await updateMatch(currentMatch.value.id, {
      ...currentMatch.value,
      score_a: scoreForm.score_a,
      score_b: scoreForm.score_b,
      status: 'ended'
    })
    ElMessage.success('比分录入成功')
    scoreDialogVisible.value = false
    fetchMatches()
  } catch (error) {
    ElMessage.error('保存失败')
  } finally {
    submitting.value = false
  }
}

// ==================== 赛事报名 ====================
const registrationList = ref([])
const regLoading = ref(false)
const regTotal = ref(0)
const regPage = ref(1)
const regPageSize = ref(10)
const regEventFilter = ref(null)

const fetchRegistrations = async () => {
  if (!regEventFilter.value) {
    registrationList.value = []
    regTotal.value = 0
    return
  }
  regLoading.value = true
  try {
    const res = await getEventMatches(regEventFilter.value)
    // 报名数据需要通过其他接口，这里先显示赛程
    registrationList.value = res.results || res || []
    regTotal.value = res.count || 0
  } catch (error) {
    ElMessage.error('获取报名记录失败')
  } finally {
    regLoading.value = false
  }
}

// ==================== 通用 ====================
const activeTab = ref('event')
const submitting = ref(false)

const handleTabClick = () => {
  if (activeTab.value === 'event') {
    fetchEvents()
  } else if (activeTab.value === 'match') {
    fetchMatches()
  } else if (activeTab.value === 'registration') {
    fetchRegistrations()
  }
}

const handleViewMatches = (row) => {
  matchEventFilter.value = row.id
  activeTab.value = 'match'
  fetchMatches()
}

const handleViewRegistrations = (row) => {
  regEventFilter.value = row.id
  activeTab.value = 'registration'
  fetchRegistrations()
}

onMounted(() => {
  fetchEvents()
  fetchMatches()
})
</script>

<script>
export default {
  name: 'EventManage'
}
</script>

<style scoped>
.event-manage {
  padding: 20px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  margin-top: 10px;
}
.search-bar {
  display: flex;
  gap: 10px;
  margin-bottom: 20px;
}
.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>