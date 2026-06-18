<template>
    <div class="alarm-container">
        <!-- 统计卡片 -->
        <n-grid :cols="4" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card hoverable class="stat-card total">
                    <div class="label">总告警数</div>
                    <div class="value">
                        <n-number-animation
                            :from="prevStats.total"
                            :to="stats.total"
                            :duration="600"
                            :active="true"
                            :precision="0"
                            show-separator
                        />
                    </div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card hoverable class="stat-card high">
                    <div class="label">高危告警</div>
                    <div class="value">
                        <n-number-animation
                            :from="prevStats.high"
                            :to="stats.high"
                            :duration="600"
                            :active="true"
                            :precision="0"
                            show-separator
                        />
                    </div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card hoverable class="stat-card medium">
                    <div class="label">中危告警</div>
                    <div class="value">
                        <n-number-animation
                            :from="prevStats.medium"
                            :to="stats.medium"
                            :duration="600"
                            :active="true"
                            :precision="0"
                            show-separator
                        />
                    </div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card hoverable class="stat-card low">
                    <div class="label">低危告警</div>
                    <div class="value">
                        <n-number-animation
                            :from="prevStats.low"
                            :to="stats.low"
                            :duration="600"
                            :active="true"
                            :precision="0"
                            show-separator
                        />
                    </div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 筛选区域 -->
        <n-card style="margin-bottom: 20px">
            <n-space vertical size="medium">
                <!-- 第一行：模型选择 + 危险等级 -->
                <n-space align="center">
                    <span style="font-weight: 500; width: 80px">检测模型：</span>
                    <n-select 
                        v-model:value="filterModel" 
                        :options="modelOptions" 
                        style="width: 200px"
                        @update:value="handleFilterChange"
                    />
                    <span style="font-weight: 500; margin-left: 20px; width: 80px">危险等级：</span>
                    <n-select 
                        v-model:value="filterSeverity" 
                        :options="severityOptions" 
                        style="width: 150px"
                        clearable
                        placeholder="全部等级"
                        @update:value="handleFilterChange"
                    />
                </n-space>
                
                <!-- 第二行：时间范围 + IP搜索 -->
                <n-space align="center">
                    <span style="font-weight: 500; width: 80px">时间范围：</span>
                    <n-date-picker 
                        v-model:value="dateRange" 
                        type="datetimerange" 
                        value-format="yyyy-MM-dd HH:mm:ss"
                        clearable
                        format="yyyy-MM-dd HH:mm"
                        placeholder="选择时间范围"
                        style="width: 340px"
                        @update:value="handleFilterChange"
                    />
                    <span style="font-weight: 500; margin-left: 20px; width: 80px">源IP：</span>
                    <n-input 
                        v-model:value="filterSrcIP" 
                        placeholder="输入源IP" 
                        style="width: 150px"
                        clearable
                        @keydown.enter="handleFilterChange"
                    />
                    <span style="font-weight: 500; width: 80px">目的IP：</span>
                    <n-input 
                        v-model:value="filterDestIP" 
                        placeholder="输入目的IP" 
                        style="width: 150px"
                        clearable
                        @keydown.enter="handleFilterChange"
                    />
                    <n-button type="primary" @click="handleFilterChange">
                        <template #icon><n-icon><SearchOutline /></n-icon></template>
                        搜索
                    </n-button>
                    <n-button @click="handleResetFilter">
                        <template #icon><n-icon><RefreshOutline /></n-icon></template>
                        重置
                    </n-button>
                    <n-button type="info" @click="exportAlarms" :loading="exporting">
                        <template #icon><n-icon><DownloadOutline /></n-icon></template>
                        导出告警
                    </n-button>
                </n-space>
            </n-space>
        </n-card>

        <!-- 告警列表表格 -->
        <n-card>
            <n-data-table
                :columns="columns"
                :data="alarmList"
                :loading="loading"
                :pagination="paginationConfig"
                :row-key="(row) => row.id"
                :row-class-name="rowClassName"
                bordered
                remote
                @update:page="handlePageChange"
                @update:page-size="handlePageSizeChange"
                @update:sorter="handleSorterChange"
            />
        </n-card>

        <!-- 告警详情抽屉 -->
        <n-drawer v-model:show="showDetail" width="500" placement="right">
            <n-drawer-content title="告警详情" closable>
                <n-descriptions v-if="currentAlarm" :column="1" bordered>
                    <n-descriptions-item label="告警ID">{{ currentAlarm.id }}</n-descriptions-item>
                    <n-descriptions-item label="告警时间">{{ currentAlarm.time }}</n-descriptions-item>
                    <n-descriptions-item label="源IP">{{ currentAlarm.src_ip }}</n-descriptions-item>
                    <n-descriptions-item label="目的IP">{{ currentAlarm.dest_ip }}</n-descriptions-item>
                    <n-descriptions-item label="目的端口">{{ currentAlarm.dest_port }}</n-descriptions-item>
                    <n-descriptions-item label="协议">{{ currentAlarm.proto }}</n-descriptions-item>
                    <n-descriptions-item label="服务">{{ currentAlarm.service }}</n-descriptions-item>
                    <n-descriptions-item label="连接时长">{{ formatDuration(currentAlarm.duration) }}</n-descriptions-item>
                    <n-descriptions-item label="上传字节">{{ currentAlarm.orig_bytes }}</n-descriptions-item>
                    <n-descriptions-item label="下载字节">{{ currentAlarm.resp_bytes }}</n-descriptions-item>
                    <n-descriptions-item label="上传包数">{{ currentAlarm.orig_pkts }}</n-descriptions-item>
                    <n-descriptions-item label="下载包数">{{ currentAlarm.resp_pkts }}</n-descriptions-item>
                    <n-descriptions-item label="检测模型">{{ getModelName(currentAlarm.model) }}</n-descriptions-item>
                    <n-descriptions-item label="异常分数">{{ currentAlarm.score }}</n-descriptions-item>
                    <n-descriptions-item label="危险等级">
                        <n-tag :type="getSeverityType(currentAlarm.severity)">
                            {{ getSeverityText(currentAlarm.severity) }}
                        </n-tag>
                    </n-descriptions-item>
                    <n-descriptions-item label="模型预测">
                        <n-tag :type="currentAlarm.is_anomaly ? 'error' : 'success'">
                            {{ currentAlarm.is_anomaly ? '异常' : '正常' }}
                        </n-tag>
                    </n-descriptions-item>
                    <n-descriptions-item label="真实标签">
                        <n-tag :type="currentAlarm.real_label === 1 ? 'error' : 'success'">
                            {{ currentAlarm.real_label === 1 ? '攻击' : '正常' }}
                        </n-tag>
                    </n-descriptions-item>
                    <n-descriptions-item label="预测结果">
                        <n-tag :type="currentAlarm.is_anomaly == currentAlarm.real_label ? 'success' : 'warning'">
                            {{ currentAlarm.is_anomaly == currentAlarm.real_label ? '正确' : 
                               (currentAlarm.is_anomaly ? '误报' : '漏报') }}
                        </n-tag>
                    </n-descriptions-item>
                </n-descriptions>
            </n-drawer-content>
        </n-drawer>
    </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed, h } from 'vue'
import { 
    NCard, NGrid, NGi, NDataTable, NText, NTag, NSelect, 
    NInput, NButton, NSpace, NDatePicker, NDrawer, NDrawerContent,
    NDescriptions, NDescriptionsItem, NIcon, useMessage, NNumberAnimation
} from 'naive-ui'
import { SearchOutline, RefreshOutline, DownloadOutline, EyeOutline } from '@vicons/ionicons5'
import { Alova } from '@/utils/http/alova'


const message = useMessage()
const currentModel = ref('rf')

// 状态管理
const loading = ref(false)
const alarmList = ref([])
const showDetail = ref(false)
const currentAlarm = ref(null)
const exporting = ref(false)

// 筛选条件
const filterModel = ref('rf')
const filterSeverity = ref('all')
const filterSrcIP = ref('')
const filterDestIP = ref('')
const dateRange = ref(null)

// 排序状态
const currentSorter = ref(null)

// 分页状态
const currentPage = ref(1)
const pageSize = ref(20)
const totalItems = ref(0)

// 统计数据
const stats = reactive({
    total: 0,
    high: 0,
    medium: 0,
    low: 0
})

// 上次统计数据
const prevStats = reactive({
    total: 0,
    high: 0,
    medium: 0,
    low: 0
})

// 模型选项
const modelOptions = [
    { label: '孤立森林', value: 'if' },
    { label: 'One-Class SVM', value: 'svm' },
    { label: 'XGBoost', value: 'xgb' },
    { label: '随机森林', value: 'rf' },
    { label: 'LightGBM', value: 'lgb' }
]

// 危险等级选项
const severityOptions = [
    { label: '全部等级', value: 'all' },
    { label: '高危', value: 'high' },
    { label: '中危', value: 'medium' },
    { label: '低危', value: 'low' }
]

// 分页配置
const paginationConfig = reactive({
    page: currentPage.value,
    pageSize: pageSize.value,
    itemCount: totalItems.value,
    showSizePicker: true,
    pageSizes: [10, 20, 50, 100],
    showQuickJumper: true,
    prefix: ({ itemCount }) => `共 ${itemCount} 条`
})


const getSeverityType = (severity) => {
    const map = { high: 'error', medium: 'warning', low: 'info' }
    return map[severity] || 'default'
}

const getSeverityText = (severity) => {
    const map = { high: '高危', medium: '中危', low: '低危' }
    return map[severity] || '未知'
}

const getModelName = (modelKey) => {
    const map = {
        'if': '孤立森林',
        'svm': 'OC-SVM',
        'xgb': 'XGBoost',
        'rf': '随机森林',
        'lgb': 'LightGBM'
    }
    return map[modelKey] || modelKey
}

// 行样式
const rowClassName = (row) => {
    if (row.severity === 'high') return 'alarm-row-high'
    if (row.severity === 'medium') return 'alarm-row-medium'
    if (row.severity === 'low') return 'alarm-row-low'
    return ''
}

// 表格列配置 
const columns = [
    { title: '序号', key: 'index', width: 80,
        render: (_, index) => (currentPage.value - 1) * pageSize.value + index + 1
    },
    { title: '告警时间', key: 'time', width: 170, 
        render: (row) => row.time || '-'
    },
    { title: '源IP', key: 'src_ip', width: 120 },
    { title: '目的IP', key: 'dest_ip', width: 120 },
    { title: '端口', key: 'dest_port', width: 60 },
    { title: '协议', key: 'proto', width: 60 },
    { title: '服务', key: 'service', width: 90 },
    { title: '时长', key: 'duration', width: 70, 
        render: (row) => formatDuration(row.duration)
    },
    { 
        title: '上传字节', key: 'orig_bytes', width: 90,
        render: (row) => formatBytes(row.orig_bytes)
    },
    { 
        title: '下载字节', key: 'resp_bytes', width: 90,
        render: (row) => formatBytes(row.resp_bytes)
    },
    {
        title: '上传包数', key: 'orig_pkts', width: 80,
    },
    {
        title: '下载包数', key: 'resp_pkts', width: 80,
    },
    {
        title: '危险等级',
        key: 'severity',
        width: 90,
        render: (row) => h(NTag, { type: getSeverityType(row.severity), round: true }, 
            { default: () => getSeverityText(row.severity) }
        )
    },
    {
        title: '异常分数',
        key: 'score',
        width: 100,
        sorter: true,
        render: (row) => typeof row.score === 'number' ? row.score.toFixed(4) : '-'
    },
    {
        title: '检测模型',
        key: 'model',
        width: 95,
        render: (row) => getModelName(row.model)
    },
    {
        title: '模型预测',
        key: 'is_anomaly',
        width: 80,
        render: (row) => row.is_anomaly 
        ? h(NTag, { type: 'error', round: true }, { default: () => '异常' })
        : h(NTag, { type: 'success', round: true }, { default: () => '正常' })
    },
    {
        title: '真实标签',
        key: 'real_label',
        width: 80,
        render: (row) => {
            if (row.real_label === 1) {
                return h(NTag, { type: 'error', round: true }, { default: () => '攻击' })
            } else if (row.real_label === 0) {
                return h(NTag, { type: 'success', round: true }, { default: () => '正常' })
            } else {
                return h(NTag, { type: 'default', round: true }, { default: () => '未知' })
            }
        }
    },
    {
        title: '预测结果',
        key: 'result',
        width: 80,
        render: (row) => {
            if (row.real_label === undefined || row.real_label === null) {
                return h(NTag, { type: 'default', round: true }, { default: () => '无标签' })
            }
            if (row.is_anomaly == row.real_label) {
                return h(NTag, { type: 'success', round: true }, { default: () => '✓ 正确' })
            } else {
                if (row.is_anomaly && !row.real_label) {
                    return h(NTag, { type: 'warning', round: true }, { default: () => '误报' })
                } else if (!row.is_anomaly && row.real_label) {
                    return h(NTag, { type: 'warning', round: true }, { default: () => '漏报' })
                }
                return h(NTag, { type: 'default', round: true }, { default: () => '-' })
            }
        }
    },
    {
        title: '操作',
        key: 'action',
        width: 80,
        fixed: 'right',
        render: (row) => h(NButton, { 
            size: 'small', 
            quaternary: true,
            onClick: () => showAlarmDetail(row)
        }, {
            icon: () => h(NIcon, null, { default: () => h(EyeOutline) }),
            default: () => '详情'
        })
    }
]

// 格式化字节
const formatBytes = (bytes) => {
    if (bytes == null) return '-' 
    
    if (bytes === 0) return '0 B'
    
    const units = ['B', 'KB', 'MB', 'GB', 'TB']
    let size = bytes
    let unitIndex = 0
    
    while (size >= 1024 && unitIndex < units.length - 1) {
        size /= 1024
        unitIndex++
    }
    
    return size.toFixed(2) + ' ' + units[unitIndex]
}

const formatDuration = (duration) => {
    if (duration === null || duration === undefined) return '-' 
    if (duration < 0.01) return '<0.01s'
    return duration.toFixed(2) + 's'
}

// 数据加载 
async function loadStats() {
    try {
        const res = await Alova.Get('/api/alarm/list/stats/', {
            params: {
                model: currentModel.value,
                ...buildFilterParams(),
            }
        })
        
        if (res && res.code === 200) {
            prevStats.total = stats.total
            prevStats.high = stats.high
            prevStats.medium = stats.medium
            prevStats.low = stats.low
            
            stats.total = res.data.total || 0
            stats.high = res.data.high || 0
            stats.medium = res.data.medium || 0
            stats.low = res.data.low || 0
        }
    } catch (e) {
        console.error('加载统计失败:', e)
    }
}

async function loadAlarms() {
    loading.value = true
    try {
        const params = {
            ...buildFilterParams(),
            page: currentPage.value,
            page_size: pageSize.value
        }
        
        if (currentSorter.value && currentSorter.value.order) {
            const order = currentSorter.value.order === 'ascend' ? '' : '-'
            const columnKey = currentSorter.value.columnKey
            
            if (columnKey === 'score') {
                params.ordering = `${order}score`
            }
        } else {
            // 无序时，显示默认时间排序
            params.ordering = '-simulated_at'
        }
        
        const res = await Alova.Get('/api/alarm/list/list/', { params })
        
        if (res && res.code === 200) {
            alarmList.value = res.data.data || []
            totalItems.value = res.data.count || 0

            paginationConfig.itemCount = totalItems.value
            paginationConfig.page = currentPage.value
            paginationConfig.pageSize = pageSize.value
        }
    } catch (e) {
        console.error('加载告警列表失败:', e)
    } finally {
        loading.value = false
    }
}

function buildFilterParams() {
    const params = {}
    
    if (filterModel.value) params.model = filterModel.value
    if (filterSeverity.value) params.severity = filterSeverity.value
    if (filterSrcIP.value) params.src_ip = filterSrcIP.value
    if (filterDestIP.value) params.dest_ip = filterDestIP.value

    if (dateRange.value && dateRange.value.length === 2) {
        params.start_time = dateRange.value[0]
        params.end_time = dateRange.value[1]
    }
    return params
}

// 事件处理
const handleFilterChange = () => {
    prevStats.total = 0
    prevStats.high = 0
    prevStats.medium = 0
    prevStats.low = 0

    currentPage.value = 1
    loadStats()
    loadAlarms()
}

const handleResetFilter = () => {
    filterModel.value = 'rf'
    filterSeverity.value = 'all'
    filterSrcIP.value = ''
    filterDestIP.value = ''
    dateRange.value = null
    currentPage.value = 1

    prevStats.total = 0
    prevStats.high = 0
    prevStats.medium = 0
    prevStats.low = 0

    loadStats()
    loadAlarms()
}

const handlePageChange = (page) => {
    currentPage.value = page
    loadAlarms()
}

const handlePageSizeChange = (size) => {
    pageSize.value = size
    currentPage.value = 1
    loadAlarms()
}

const handleSorterChange = (sorter) => {
    if (sorter && sorter.order) {
        currentSorter.value = sorter
    } else {
        currentSorter.value = null
    }
    
    currentPage.value = 1
    loadAlarms()
}

const showAlarmDetail = (row) => {
    currentAlarm.value = row
    showDetail.value = true
}

const exportAlarms = async () => {
    exporting.value = true
    
    message.loading('正在生成导出告警列表文件...')
    try {
        const res = await Alova.Get('/api/alarm/list/export/', {
            params: buildFilterParams()
        })
        
        if (res && res.code === 200) {
            const { filename, count, url, file_size_mb } = res.data
            
            if (count === 0) {
                message.warning('没有符合条件的告警数据')
                return
            }
            // 显示详细信息
            message.success(`✅ 文件已生成！共 ${count} 条告警数据，文件大小 ${file_size_mb} MB`)
            
            // 下载xlsx文件
            setTimeout(() => {
                window.location.href = url
            }, 800)
           
        } else {
            message.error('导出失败')
        }
    } catch (e) {
        message.error('导出失败')
    } finally {
        exporting.value = false
    }
}

// 生命周期
onMounted(() => {
    loadStats()
    loadAlarms()
})
</script>

<style scoped>
.alarm-container {
    padding: 20px;
}

.page-header {
    margin-bottom: 20px;
}

.page-header h2 {
    margin: 0 0 8px 0;
    font-size: 24px;
    font-weight: 600;
}

.stat-card {
    padding: 20px 24px;
    border-radius: 10px;
}

.stat-card.total { border-top: 4px solid #3370FF; }
.stat-card.high { border-top: 4px solid #F53F3F; }
.stat-card.medium { border-top: 4px solid #FF7D00; }
.stat-card.low { border-top: 4px solid #00C48C; }

.label {
    font-size: 16px;
    color: #666;
    margin-bottom: 8px;
}

.value {
    font-size: 28px;
    font-weight: 600;
    color: #1F2329;
}

:deep(.alarm-row-high) {
    background-color: #fff2f2 !important;
}
:deep(.alarm-row-high td) {
    color: #fa3939 !important;
    font-weight: 500;
}

:deep(.alarm-row-medium) {
    background-color: #fff7e6 !important;
}
:deep(.alarm-row-medium td) {
    color: #FF7D00 !important;
    font-weight: 500;
}
:deep(.alarm-row-low) {
    background-color: #e6f7ff !important;
}
</style>