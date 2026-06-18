<template>
    <div class="alarm-container">
        <!-- 告警统计 -->
        <n-grid :cols="4" x-gap="16" y-gap="16">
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
                    :precision="0"
                    show-separator
                />
            </div>
            </n-card>
        </n-gi>
        <n-gi>
            <n-card hoverable class="stat-card model">
            <div class="label">检测模型</div>
            <div class="value">
                <n-select 
                    v-model:value="currentModel" 
                    :options="modelOptions" 
                    @update:value="handleModelChange" 
                />
            </div>
            </n-card>
        </n-gi>
        </n-grid>

        <!-- 图表区域 -->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-top: 20px">
            <n-gi>
                <n-card>
                <template #header>
                    <div class="flex justify-between items-center chart-header">
                    <span>告警级别分布</span>
                    <n-select 
                        v-model:value="timeRange" 
                        :options="timeOptions" size="small" 
                        @update:value="handleTimeRangeChange"
                    />
                    </div>
                </template>
                <div ref="pieChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>

            <n-gi>
                <n-card>
                    <template #header>
                        <div class="flex justify-between items-center chart-header">
                        <span>告警趋势</span>
                        <n-select 
                            v-model:value="chartType" 
                            :options="chartOptions" size="small" 
                            @update:value="handleChartTypeChange"
                        />
                        </div>
                    </template>
                    <div ref="lineChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 告警列表 -->
        <n-card class="table-card" style="margin-top: 20px">
            <template #header>
                <div class="flex items-center">
                <span style="font-size: 16px; font-weight: 500">🚨 实时告警列表</span>
                <n-text type="success" style="margin-left: 10px; font-size: 13px">自动刷新 · 5秒/次</n-text>
                </div>
            </template>

            <n-data-table
                :columns="columns" 
                :data="alarmList" 
                :pagination="{ pageSize: 10 }" 
                :row-class-name="rowClassName" 
                bordered 
                single-line 
                empty-text="暂无告警信息"
            />
        </n-card>
    </div>
</template>
  
<script setup>
import { ref, reactive, onMounted, onUnmounted, h } from 'vue'
import { NCard, NGrid, NGi, NDataTable, NText, NTag, NSelect, NNumberAnimation, useMessage } from 'naive-ui'
import * as echarts from 'echarts'
import { Alova } from '@/utils/http/alova'

const message = useMessage();

// 统计数据
const stats = reactive({
    total: 0,
    high: 0,
    medium: 0,
    low: 0,
})

// 上次统计数据
const prevStats = reactive({
    total: 0,
    high: 0,
    medium: 0,
    low: 0,
})


// 告警列表
const alarmList = ref([])

// 图表引用
const pieChartRef = ref(null)
const lineChartRef = ref(null)
let pieChart = null
let lineChart = null

// 图表配置
const timeRange = ref('24h')
const chartType = ref('hour')
const currentModel = ref('rf')

const timeOptions = [
    { label: '最近1小时', value: '1h' },
    { label: '最近6小时', value: '6h' },
    { label: '最近24小时', value: '24h' },
    { label: '最近7天', value: '7d' }
]

const chartOptions = [
    { label: '按小时', value: 'hour' },
    { label: '按天', value: 'day' },
]

const modelOptions = [
    { label: '模型1-孤立森林', value: 'if' },
    { label: '模型2-OneClass SVM', value: 'svm' },
    { label: '模型3-XGBoost', value: 'xgb' },
    { label: '模型4-随机森林', value: 'rf' },
    { label: '模型5-LightGBM', value: 'lgb' }
]


// 模型切换
const handleModelChange = () => {
    prevStats.total = stats.total
    prevStats.high = stats.high
    prevStats.medium = stats.medium
    prevStats.low = stats.low

    loadPieChartData()  // 饼图
    loadLineChartData() // 折线图
    loadAlarms() // 告警列表
}

// 告警级别标签
const getLevelTag = (level) => {
    const props = {
        high: { type: 'error', round: true },
        medium: { type: 'warning', round: true },
        low: { type: 'info', round: true }
    }[level] || { type: 'default', round: true }
    
    const labels = {
        high: '高危',
        medium: '中危',
        low: '低危'
    }
    
    return h(NTag, props, { default: () => labels[level] || '未知' })
}

// 表格列
const columns = [
    { title: '告警时间', key: 'time', width: 170, render: (row) => row.time || '-' },
    { title: '源IP', key: 'src_ip', width: 120 },
    { title: '目的IP', key: 'dest_ip', width: 120 },
    { title: '端口', key: 'dest_port', width: 60 },
    { title: '协议', key: 'proto', width: 60 },
    { title: '服务', key: 'service', width: 90 },
    { title: '时长', key: 'duration', width: 70, 
        render: (row) => {
            if (row.duration === null || row.duration === undefined) return '-'
            if (row.duration < 0.01) return '<0.01s'
            return row.duration.toFixed(2) + 's'
        }
    },
    { 
        title: '上传字节', key: 'orig_bytes', width: 80,
        render: (row) => formatBytes(row.orig_bytes)
     },
    { 
        title: '下载字节', key: 'resp_bytes', width: 80,
        render: (row) => formatBytes(row.resp_bytes)
     },
    {
        title: '告警级别',
        key: 'level',
        width: 80,
        render: (row) => getLevelTag(row.level)
    },
    {
        title: '异常分数',
        key: 'score',
        width: 80,
        render: (row) => typeof row.score === 'number' ? row.score.toFixed(4) : '-'
    },
    {
        title: '检测模型',
        key: 'model',
        width: 80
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
    
    return size.toFixed(1) + ' ' + units[unitIndex]
}

// 异常行高亮
const rowClassName = (row) => {
    if (row.level) {
        return `alarm-row-${row.level}`
    }
    return ''
}

// 初始化饼图
const initPieChart = () => {
    if (!pieChartRef.value) return
    
    pieChart = echarts.init(pieChartRef.value)
    
    const option = {
        tooltip: {
            trigger: 'item',
            formatter: '{b}: {c} ({d}%)'
        },
        legend: {
            orient: 'vertical',
            right: 10,
            top: 'center'
        },
        series: [
            {
                name: '告警级别',
                type: 'pie',
                radius: ['40%', '70%'],
                avoidLabelOverlap: false,
                itemStyle: {
                    borderRadius: 10,
                    borderColor: '#fff',
                    borderWidth: 2
                },
                label: {
                    show: false,
                    position: 'center'
                },
                emphasis: {
                    label: {
                        show: true,
                        fontSize: '18',
                        fontWeight: 'bold'
                    }
                },
                labelLine: {
                    show: false
                },
                data: [
                    { value: 0, name: '高危', itemStyle: { color: '#F53F3F' } },
                    { value: 0, name: '中危', itemStyle: { color: '#FF7D00' } },
                    { value: 0, name: '低危', itemStyle: { color: '#165DFF' } }
                ]
            }
        ]
    }
    
    pieChart.setOption(option)
}

// 初始化折线图
const initLineChart = () => {
    if (!lineChartRef.value) return
    
    lineChart = echarts.init(lineChartRef.value)
    
    const option = {
        tooltip: {
            trigger: 'axis'
        },
        legend: {
            data: ['高危', '中危', '低危'],
            top: 0
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            boundaryGap: false,
            data: []
        },
        yAxis: {
            type: 'value',
            name: '告警数量'
        },
        series: [
            {
                name: '高危',
                type: 'line',
                data: [],
                smooth: true,
                itemStyle: { color: '#F53F3F' },
                areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1,
                    [{ offset: 0, color: 'rgba(245, 63, 63, 0.5)' }, 
                    { offset: 1, color: 'rgba(245, 63, 63, 0.1)' }]) 
                }
            },
            {
                name: '中危',
                type: 'line',
                data: [],
                smooth: true,
                itemStyle: { color: '#FF7D00' },
                areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, 
                    [{ offset: 0, color: 'rgba(255, 125, 0, 0.5)' }, 
                    { offset: 1, color: 'rgba(255, 125, 0, 0.1)' }]) 
                }
            },
            {
                name: '低危',
                type: 'line',
                data: [],
                smooth: true,
                itemStyle: { color: '#165DFF' },
                areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, 
                    [{ offset: 0, color: 'rgba(22, 93, 255, 0.5)' }, 
                    { offset: 1, color: 'rgba(22, 93, 255, 0.1)' }]) 
                }
            }
        ]
    }
    
    lineChart.setOption(option)
}

// 更新饼图数据
const updatePieChart = (high, medium, low) => {
    if (!pieChart) return
    
    pieChart.setOption({
        series: [{
            data: [
                { value: high, name: '高危', itemStyle: { color: '#F53F3F' } },
                { value: medium, name: '中危', itemStyle: { color: '#FF7D00' } },
                { value: low, name: '低危', itemStyle: { color: '#165DFF' } }
            ],

        }]
    })
}

// 更新折线图数据
const updateLineChart = (timeLabels, highData, mediumData, lowData) => {
    if (!lineChart) return
    
    if (!timeLabels || timeLabels.length === 0) {
        lineChart.setOption({
            xAxis: { data: [] },
            series: [
                { data: [] },
                { data: [] },
                { data: [] }
            ]
        })
        return  
    }
    
    lineChart.setOption({
        xAxis: {
            data: timeLabels
        },
        series: [
            { name: '高危', data: highData || [] },
            { name: '中危', data: mediumData || [] },
            { name: '低危', data: lowData || [] }
        ]
    })
}

// 加载饼图数据
async function loadPieChartData() {
    try {
        const res = await Alova.Get('/api/monitor/realtime/alarm_leval_distribution/', {
            params: {
                model: currentModel.value,
                time_range: timeRange.value
            }
        })

        if (res && res.code === 200 && res.data) {
            const { high, medium, low, total } = res.data

            // 保存当前值
            prevStats.total = stats.total
            prevStats.high = stats.high
            prevStats.medium = stats.medium
            
            // 更新值
            stats.total = total || 0
            stats.high = high
            stats.medium = medium
            stats.low = low
            
            updatePieChart(high, medium, low)
        }
    } catch (e) {
        console.error('饼图加载失败:', e)
        message.error('饼图加载失败，请稍后刷新')
    }
}

// 加载折线图数据
async function loadLineChartData() {
    try {
        const res = await Alova.Get('/api/monitor/realtime/alarm_chart_trend/', {
            params: {
                model: currentModel.value,
                chart_type: chartType.value,
            }
        })

        if (res && res.code === 200 && res.data) {
            const { time_labels, high_data, medium_data, low_data } = res.data
            // 确保数据存在
            if (time_labels && time_labels.length > 0) {
                updateLineChart(time_labels, high_data, medium_data, low_data)
            } else {
                // 清空图表
                updateLineChart([], [], [], [])
            }
        } else {
            console.error('加载图表数据失败:', res)
            message.error('加载图表数据失败，请稍后尝试刷新')
        }
    } catch (e) {
        console.error('加载图表数据失败:', e)
        message.error('加载图表数据失败，请稍后尝试刷新')
    }
}


// 加载告警列表
async function loadAlarms() {
    try {
        const res = await Alova.Get('/api/monitor/realtime/alarms/', {
            params: { model: currentModel.value }
        })

        if (res && res.code === 200 && res.data) {
            alarmList.value = res.data || []
        } else {
            console.error('Alarms API error:', res)
        }
    } catch (e) {
        console.error('Failed to load alarms:', e)
    }
}

// 处理饼图时间范围变化
const handleTimeRangeChange = () => {
    loadPieChartData()
}

// 处理折线图表类型变化
const handleChartTypeChange = () => {
    loadLineChartData()
}

// 处理窗口大小变化
const handleResize = () => {
    if (pieChart) pieChart.resize()
    if (lineChart) lineChart.resize()
}

// 自动刷新
let timer = null
onMounted(() => {
    // 初始化图表
    initPieChart()
    initLineChart()
    
    // 加载数据
    loadPieChartData()
    loadLineChartData()
    loadAlarms()

    // 设置定时器
    timer = setInterval(() => {
        loadPieChartData()
        loadLineChartData()
        loadAlarms()
    }, 5000)
    
    // 监听窗口大小变化
    window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
    // 清理资源
    if (pieChart) pieChart.dispose()
    if (lineChart) lineChart.dispose()
    if (timer) clearInterval(timer)
    window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.alarm-container {
    padding: 10px;
}

.stat-card {
    padding: 22px 24px;
    border-radius: 10px;
    height: 180px;
    display: flex;
    flex-direction: column;
    justify-content: flex-start; 
}

.stat-card.total {
    border-top: 4px solid #165DFF;
}
.stat-card.high {
    border-top: 4px solid #F53F3F;
}
.stat-card.medium {
    border-top: 4px solid #FF7D00;
}
.stat-card.model {
    border-top: 4px solid #722ed1;
}

.label {
    font-size: 16px;
    color: #666;
    margin-bottom: 8px;
}

.value {
    font-size: 28px;
    font-weight: 600;
    color: #1f2329;
    margin-bottom: 4px;
}

.table-card {
    border-radius: 10px;
}

.chart-header {
    gap: 10px; 
}

:deep(.chart-header .n-select) {
    max-width: 120px;
    flex-shrink: 0;
}

:deep(.alarm-row-high) {
    background-color: #fff2f2 !important;
}
:deep(.alarm-row-high td) {
    color: #f73131 !important;
    font-weight: 500;
}

:deep(.alarm-row-medium) {
    background-color: #fff7e6 !important;
}
:deep(.alarm-row-medium td) {
    color: #FF7D00 !important;
    font-weight: 500;
}

</style>