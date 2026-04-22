<template>
  <div class="player-manage">
    <div class="page-header">
      <h2>球员管理</h2>
      <el-button type="primary" @click="handleAdd">+ 新增球员</el-button>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <el-select v-model="filterTeam" placeholder="选择球队" clearable style="width: 180px" @change="fetchPlayers">
        <el-option v-for="team in teamList" :key="team.id" :label="team.name" :value="team.id" />
      </el-select>
      <el-input 
        v-model="searchKeyword" 
        placeholder="搜索球员姓名" 
        clearable 
        style="width: 200px"
        @clear="fetchPlayers"
        @keyup.enter="fetchPlayers"
      />
      <el-button type="primary" @click="fetchPlayers">搜索</el-button>
      <el-button @click="resetSearch">重置</el-button>
    </div>

    <!-- 球员列表 -->
    <el-table :data="playerList" border stripe v-loading="loading">
      <el-table-column label="序号" width="80" type="index" :index="rowIndex" />
      <el-table-column prop="name" label="姓名" width="100" />
      <el-table-column prop="team_name" label="所属球队" width="120" />
      <el-table-column prop="member_name" label="关联会员" width="120">
        <template #default="{ row }">
          <span>{{ row.member_name || '未关联' }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="jersey_number" label="球衣号码" width="100" />
      <el-table-column prop="position_name" label="位置" width="100" />
      <el-table-column prop="height" label="身高(cm)" width="80" />
      <el-table-column prop="weight" label="体重(kg)" width="80" />
      <el-table-column prop="is_active" label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'">
            {{ row.is_active ? '活跃' : '退役' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" fixed="right" width="200">
        <template #default="{ row }">
          <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="handleViewStats(row)">数据统计</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="pagination">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="fetchPlayers"
        @current-change="fetchPlayers"
      />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="500px">
      <el-form :model="formData" :rules="formRules" ref="formRef" label-width="100px">
        <el-form-item label="球员姓名" prop="name">
          <el-input 
            v-model="formData.name" 
            :disabled="!!formData.member"
            placeholder="关联会员后自动填充"
          />
        </el-form-item>
        <el-form-item label="关联会员" prop="member">
          <el-select v-model="formData.member" clearable style="width: 100%" placeholder="可选，关联后可登录会员端">
            <el-option 
              v-for="member in memberList" 
              :key="member.id" 
              :label="`${member.username} (${member.phone})`" 
              :value="member.id" 
            />
          </el-select>
          <div style="font-size: 12px; color: #909399; margin-top: 4px;">
            关联后，该会员可在会员端查看自己的比赛数据
          </div>
        </el-form-item>
        <el-form-item label="所属球队" prop="team">
          <el-select v-model="formData.team" style="width: 100%">
            <el-option v-for="team in teamList" :key="team.id" :label="team.name" :value="team.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="球衣号码" prop="jersey_number">
          <el-input-number v-model="formData.jersey_number" :min="0" :max="99" style="width: 100%" />
        </el-form-item>
        <el-form-item label="位置" prop="position">
          <el-select v-model="formData.position" style="width: 100%">
            <el-option label="控球后卫 (PG)" value="PG" />
            <el-option label="得分后卫 (SG)" value="SG" />
            <el-option label="小前锋 (SF)" value="SF" />
            <el-option label="大前锋 (PF)" value="PF" />
            <el-option label="中锋 (C)" value="C" />
          </el-select>
        </el-form-item>
        <el-form-item label="身高(cm)" prop="height">
          <el-input-number v-model="formData.height" :min="100" :max="230" style="width: 100%" />
        </el-form-item>
        <el-form-item label="体重(kg)" prop="weight">
          <el-input-number v-model="formData.weight" :min="40" :max="150" style="width: 100%" />
        </el-form-item>
        <el-form-item label="状态" prop="is_active">
          <el-radio-group v-model="formData.is_active">
            <el-radio :value="true">活跃</el-radio>
            <el-radio :value="false">退役</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 球员数据统计弹窗 -->
    <el-dialog v-model="statsDialogVisible" :title="`${currentPlayer?.name} - 数据统计`" width="800px">
      <el-table :data="playerStatsList" border stripe v-loading="statsLoading">
        <el-table-column prop="match_info" label="比赛" width="200" />
        <el-table-column prop="points" label="得分" width="80" />
        <el-table-column prop="rebounds" label="篮板" width="80" />
        <el-table-column prop="assists" label="助攻" width="80" />
        <el-table-column prop="steals" label="抢断" width="80" />
        <el-table-column prop="blocks" label="盖帽" width="80" />
        <el-table-column prop="turnovers" label="失误" width="80" />
        <el-table-column prop="minutes" label="时间" width="80" />
      </el-table>
      <template #footer>
        <el-button @click="statsDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="handleAddStat">+ 录入比赛数据</el-button>
      </template>
    </el-dialog>

    <!-- 录入比赛数据弹窗 -->
    <el-dialog v-model="statDialogVisible" title="录入比赛数据" width="500px">
      <el-form :model="statForm" :rules="statRules" ref="statFormRef" label-width="100px">
        <el-form-item label="比赛" prop="match">
          <el-select v-model="statForm.match" style="width: 100%">
            <el-option v-for="match in matchList" :key="match.id" :label="`${match.team_a} vs ${match.team_b}`" :value="match.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="得分" prop="points">
          <el-input-number v-model="statForm.points" :min="0" :max="100" style="width: 100%" />
        </el-form-item>
        <el-form-item label="篮板" prop="rebounds">
          <el-input-number v-model="statForm.rebounds" :min="0" :max="50" style="width: 100%" />
        </el-form-item>
        <el-form-item label="助攻" prop="assists">
          <el-input-number v-model="statForm.assists" :min="0" :max="30" style="width: 100%" />
        </el-form-item>
        <el-form-item label="抢断" prop="steals">
          <el-input-number v-model="statForm.steals" :min="0" :max="20" style="width: 100%" />
        </el-form-item>
        <el-form-item label="盖帽" prop="blocks">
          <el-input-number v-model="statForm.blocks" :min="0" :max="20" style="width: 100%" />
        </el-form-item>
        <el-form-item label="失误" prop="turnovers">
          <el-input-number v-model="statForm.turnovers" :min="0" :max="20" style="width: 100%" />
        </el-form-item>
        <el-form-item label="上场时间(分钟)" prop="minutes">
          <el-input-number v-model="statForm.minutes" :min="0" :max="48" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="statDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitStat" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { 
  getPlayers, createPlayer, updatePlayer, deletePlayer, 
  getTeams, getPlayerStats, createPlayerStat, getMatches,
  getMembers
} from '@/api'
import { watch } from 'vue'


// 会员列表
const memberList = ref([])

// 球队列表
const teamList = ref([])

// 球员列表
const playerList = ref([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)
const searchKeyword = ref('')
const filterTeam = ref(null)
const rowIndex = (index) => {
  return (currentPage.value - 1) * pageSize.value + index + 1
}

// 弹窗
const dialogVisible = ref(false)
const dialogTitle = ref('新增球员')
const editingId = ref(null)
const submitting = ref(false)
const formRef = ref()

// 表单数据
const formData = reactive({
  name: '',
  member: null,
  team: null,
  jersey_number: 0,
  position: 'PG',
  height: 180,
  weight: 75,
  is_active: true
})

// 表单校验
const formRules = {
  name: [{ required: true, message: '请输入球员姓名', trigger: 'blur' }],
  team: [{ required: true, message: '请选择所属球队', trigger: 'change' }],
  jersey_number: [{ required: true, message: '请输入球衣号码', trigger: 'blur' }],
  position: [{ required: true, message: '请选择位置', trigger: 'change' }]
}

// 数据统计弹窗
const statsDialogVisible = ref(false)
const playerStatsList = ref([])
const statsLoading = ref(false)
const currentPlayer = ref(null)

// 录入数据弹窗
const statDialogVisible = ref(false)
const statFormRef = ref()
const matchList = ref([])
const statForm = reactive({
  match: null,
  points: 0,
  rebounds: 0,
  assists: 0,
  steals: 0,
  blocks: 0,
  turnovers: 0,
  minutes: 0
})

const statRules = {
  match: [{ required: true, message: '请选择比赛', trigger: 'change' }]
}

// 获取会员列表
const fetchMembers = async () => {
  try {
    const res = await getMembers({ page_size: 100 })
    memberList.value = res.results || res || []
  } catch (error) {
    console.error('获取会员失败', error)
  }
}

// 获取球队列表
const fetchTeams = async () => {
  try {
    const res = await getTeams({ page_size: 100 })
    teamList.value = res.results || res || []
  } catch (error) {
    console.error('获取球队失败', error)
  }
}

// 获取球员列表
const fetchPlayers = async () => {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value,
      search: searchKeyword.value
    }
    if (filterTeam.value) {
      params.team = filterTeam.value
    }
    const res = await getPlayers(params)
    playerList.value = res.results || res || []
    total.value = res.count || 0
  } catch (error) {
    ElMessage.error('获取球员列表失败')
  } finally {
    loading.value = false
  }
}

// 重置搜索
const resetSearch = () => {
  searchKeyword.value = ''
  filterTeam.value = null
  currentPage.value = 1
  fetchPlayers()
}

// 新增球员
const handleAdd = () => {
  editingId.value = null
  dialogTitle.value = '新增球员'
  Object.assign(formData, {
    name: '', member: null, team: null, jersey_number: 0, position: 'PG',
    height: 180, weight: 75, is_active: true
  })
  dialogVisible.value = true
}

// 编辑球员
const handleEdit = (row) => {
  editingId.value = row.id
  dialogTitle.value = '编辑球员'
  Object.assign(formData, {
    name: row.name,
    member: row.member,
    team: row.team,
    jersey_number: row.jersey_number,
    position: row.position,
    height: row.height,
    weight: row.weight,
    is_active: row.is_active
  })
  dialogVisible.value = true
}

// 提交表单
const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      const submitData = {
        name: formData.name,
        team: formData.team,
        jersey_number: formData.jersey_number,
        position: formData.position,
        height: formData.height,
        weight: formData.weight,
        is_active: formData.is_active
      }
      // 只有选择了会员才传 member
      if (formData.member) {
        submitData.member = formData.member
      }
      
      if (editingId.value) {
        await updatePlayer(editingId.value, submitData)
        ElMessage.success('编辑成功')
      } else {
        await createPlayer(submitData)
        ElMessage.success('新增成功')
      }
      dialogVisible.value = false
      fetchPlayers()
    } catch (error) {
      console.error('提交失败', error)
      ElMessage.error('操作失败')
    } finally {
      submitting.value = false
    }
  })
}

// 删除球员
const handleDelete = (row) => {
  ElMessageBox.confirm(`确定删除球员"${row.name}"吗？`, '提示', { type: 'warning' })
    .then(async () => {
      await deletePlayer(row.id)
      ElMessage.success('删除成功')
      fetchPlayers()
    })
    .catch(() => {})
}

// 监听会员选择，自动填充球员姓名
watch(() => formData.member, (newMemberId) => {
  if (newMemberId && memberList.value.length > 0) {
    const selectedMember = memberList.value.find(m => m.id === newMemberId)
    if (selectedMember && selectedMember.username) {
      formData.name = selectedMember.username
    }
  } else if (newMemberId === null) {
    formData.name = ''
  }
})

// 查看球员数据统计
const handleViewStats = async (row) => {
  currentPlayer.value = row
  statsDialogVisible.value = true
  statsLoading.value = true
  try {
    const res = await getPlayerStats({ player: row.id })
    playerStatsList.value = res.results || res || []
  } catch (error) {
    ElMessage.error('获取数据失败')
  } finally {
    statsLoading.value = false
  }
}

// 获取比赛列表
const fetchMatches = async () => {
  try {
    const res = await getMatches({ page_size: 100 })
    matchList.value = res.results || res || []
  } catch (error) {
    console.error('获取比赛失败', error)
  }
}

// 录入比赛数据
const handleAddStat = () => {
  statForm.match = null
  statForm.points = 0
  statForm.rebounds = 0
  statForm.assists = 0
  statForm.steals = 0
  statForm.blocks = 0
  statForm.turnovers = 0
  statForm.minutes = 0
  statDialogVisible.value = true
}

// 提交比赛数据
const handleSubmitStat = async () => {
  if (!statFormRef.value) return
  await statFormRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      await createPlayerStat({
        player: currentPlayer.value.id,
        ...statForm
      })
      ElMessage.success('数据录入成功')
      statDialogVisible.value = false
      // 刷新数据统计
      await handleViewStats(currentPlayer.value)
    } catch (error) {
      ElMessage.error('录入失败')
    } finally {
      submitting.value = false
    }
  })
}

onMounted(() => {
  fetchMembers()
  fetchTeams()
  fetchPlayers()
  fetchMatches()
})
</script>

<script>
export default {
  name: 'PlayerManage'
}
</script>

<style scoped>
.player-manage { padding: 20px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.filter-bar { display: flex; gap: 10px; margin-bottom: 20px; }
.pagination { margin-top: 20px; display: flex; justify-content: flex-end; }
</style>