<template>
    <div class="analysis-container">
        <n-space style="margin-bottom: 10px">
            <n-button @click="exportCharts">
                <template #icon><n-icon>
                        <DownloadOutline />
                    </n-icon></template>
                导出图表
            </n-button>
            <n-button type="primary" @click="generateReport">
                <template #icon><n-icon>
                        <DocumentTextOutline />
                    </n-icon></template>
                生成分析报告
            </n-button>
        </n-space>

        <!-- 时间范围和模型选择 -->
        <n-card style="margin-bottom: 20px">
            <n-space align="center" justify="space-between">
                <n-space align="center">
                    <span style="font-weight: 500">时间范围：</span>
                    <n-select v-model:value="timeRange" :options="timeOptions" style="width: 140px"
                        @update:value="handleTimeRangeChange" />
                </n-space>
                <n-space align="center">
                    <span style="font-weight: 500">检测模型：</span>
                    <n-select v-model:value="currentModel" :options="modelOptions" style="width: 180px"
                        @update:value="handleModelChange" />
                    <n-button type="primary" @click="refreshAllCharts" :loading="loading">
                        <template #icon><n-icon>
                                <RefreshOutline />
                            </n-icon></template>
                        刷新
                    </n-button>
                </n-space>
            </n-space>
        </n-card>

        <!-- 统计卡片 -->
        <n-grid :cols="4" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card hoverable class="stat-card total">
                    <div class="label">累计告警</div>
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
                    <div class="sub-value">{{ timeRangeLabel }}</div>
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
                    <div class="sub-value">{{ highPercent }}%</div>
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
                    <div class="sub-value">{{ mediumPercent }}%</div>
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
                    <div class="sub-value">{{ lowPercent }}%</div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 第一行：告警趋势 + 告警等级分布 -->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card>
                    <template #header>
                        <div class="chart-header">
                            <span>告警趋势分析</span>
                            <n-radio-group v-model:value="trendType" size="small" @update:value="loadTrendChart">
                                <n-radio-button value="hour">按小时</n-radio-button>
                                <n-radio-button value="day">按天</n-radio-button>
                            </n-radio-group>
                        </div>
                    </template>
                    <div ref="trendChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>

            <n-gi>
                <n-card>
                    <template #header>
                        <div class="chart-header">
                            <span>告警等级分布</span>
                            <n-radio-group v-model:value="chartType" size="small" @update:value="loadLevelDistribution">
                                <n-radio-button value="pie">饼图</n-radio-button>
                                <n-radio-button value="bar">柱状图</n-radio-button>
                            </n-radio-group>
                        </div>
                    </template>
                    <div ref="levelChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
        </n-grid>

        <!--- 第二行：时间分布热力图 + 内网IP风险排行-->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card>
                    <template #header>
                        <span>告警时间分布热力图</span>
                    </template>
                    <div ref="heatmapChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card>
                    <template #header>
                        <div class="chart-header">
                            <span>内网IP风险排行 Top10</span>
                            <n-switch v-model:value="showHighOnly" @update:value="loadRiskIPChart">
                                <template #checked>仅高危</template>
                                <template #unchecked>全部</template>
                            </n-switch>
                        </div>
                    </template>
                    <div ref="riskIPChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 第三行：协议分布 + 服务分布 -->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card>
                    <template #header>
                        <span>告警协议分布</span>
                    </template>
                    <div ref="protoChartRef" style="height: 280px"></div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card>
                    <template #header>
                        <span>告警服务分布</span>
                    </template>
                    <div ref="serviceChartRef" style="height: 280px"></div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 详细统计表格 -->
        <n-card class="table-card" style="margin-bottom: 20px">
            <template #header>
                <div class="flex justify-between items-center">
                    <span>每日详细统计数据</span>
                    <n-button type="primary" size="small" @click="exportDetailData">
                        <template #icon><n-icon>
                                <DownloadOutline />
                            </n-icon></template>
                        导出数据
                    </n-button>
                </div>
            </template>
            <n-data-table 
                :columns="columns" :data="detailData" :pagination="paginationConfig" :loading="tableLoading"
                bordered single-line striped remote @update:page="handlePageChange"
                @update:page-size="handlePageSizeChange" />
        </n-card>
    </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, computed } from 'vue'
import { NCard, NGrid, NGi, NSelect, NButton, NSpace, NText, NIcon, 
    NRadioGroup, NRadioButton, NSwitch, NDataTable, useMessage, NNumberAnimation
} from 'naive-ui'
import { RefreshOutline, DownloadOutline, DocumentTextOutline } from '@vicons/ionicons5'
import * as echarts from 'echarts'
import { Alova } from '@/utils/http/alova'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'


const message = useMessage()

// 统计数据
const stats = reactive({
    total: 0,
    high: 0,
    medium: 0,
    low: 0
})

// 卡片旧数据
const prevStats = reactive({
    total: 0,
    high: 0,
    medium: 0,
    low: 0
})

// 状态管理
const loading = ref(false)
const tableLoading = ref(false)
const currentModel = ref('rf')
const timeRange = ref('7d')
const trendType = ref('hour')
const chartType = ref('pie')
const showHighOnly = ref(false)

// 分页状态
const currentPage = ref(1)
const pageSize = ref(10)
const totalItems = ref(0)

// 图表引用
const trendChartRef = ref(null)
const levelChartRef = ref(null)
const heatmapChartRef = ref(null)
const riskIPChartRef = ref(null)
const protoChartRef = ref(null)
const serviceChartRef = ref(null)

let trendChart = null
let levelChart = null
let heatmapChart = null
let riskIPChart = null
let protoChart = null
let serviceChart = null

// 时间选项
const timeOptions = [
    { label: '最近30分钟', value: '30m' }, 
    { label: '最近1小时', value: '1h' },
    { label: '最近3小时', value: '3h' },
    { label: '最近6小时', value: '6h' },
    { label: '最近24小时', value: '24h' },
    { label: '最近7天', value: '7d' },
    { label: '最近30天', value: '30d' },
    { label: '最近90天', value: '90d' },
    { label: '最近半年', value: '180d' },
    { label: '最近一年', value: '365d' }
]

// 模型选择
const modelOptions = [
    { label: '模型1-孤立森林', value: 'if' },
    { label: '模型2-One-Class SVM', value: 'svm' },
    { label: '模型3-XGBoost', value: 'xgb' },
    { label: '模型4-随机森林', value: 'rf' },
    { label: '模型5-LightGBM', value: 'lgb' }
]

// 时间范围标签
const timeRangeLabel = computed(() => {
    const option = timeOptions.find(t => t.value === timeRange.value)
    return option ? option.label : '最近7天'
})

// 计算百分比
const highPercent = computed(() => {
    if (stats.total === 0) return '0.0'
    return ((stats.high / stats.total) * 100).toFixed(1)
})

const mediumPercent = computed(() => {
    if (stats.total === 0) return '0.0'
    return ((stats.medium / stats.total) * 100).toFixed(1)
})

const lowPercent = computed(() => {
    if (stats.total === 0) return '0.0'
    return ((stats.low / stats.total) * 100).toFixed(1)
})


// 详细数据
const detailData = ref([])

// 分页配置
const paginationConfig = computed(() => ({
    page: currentPage.value,
    pageSize: pageSize.value,
    itemCount: totalItems.value,
    showSizePicker: true,
    pageSizes: [10, 20, 50, 100],
    showQuickJumper: true,
    prefix: ({ itemCount }) => `共 ${itemCount} 条记录`
}))

// 表格列
const columns = [
    { title: '日期', key: 'date', width: 120 },
    { title: '总告警数', key: 'total', width: 100 },
    { title: '高危', key: 'high', width: 80 },
    { title: '中危', key: 'medium', width: 80 },
    { title: '低危', key: 'low', width: 80 },
    {
        title: '高危占比', key: 'highPercent', width: 100, render: (row) => {
            if (!row.total) return '-'
            return ((row.high / row.total) * 100).toFixed(1) + '%'
        }
    },
    {
        title: '中危占比', key: 'mediumPercent', width: 100, render: (row) => {
            if (!row.total) return '-'
            return ((row.medium / row.total) * 100).toFixed(1) + '%'
        }
    },
    {
        title: '低危占比', key: 'lowPercent', width: 100, render: (row) => {
            if (!row.total) return '-'
            return ((row.low / row.total) * 100).toFixed(1) + '%'
        }
    }
]

// 初始化图表
const initChart = () => {
    // 趋势图
    if (trendChartRef.value) {
        trendChart = echarts.init(trendChartRef.value)
        trendChart.setOption({
            tooltip: { trigger: 'axis' },
            legend: { data: ['高危', '中危', '低危'], top: 0 },
            grid: { left: '6%', right: '3%', bottom: '10%', containLabel: true },
            xAxis: { type: 'category', data: [], axisLabel: { rotate: 30 } },
            yAxis: { type: 'value', name: '告警数量' },
            series: [
                { name: '高危', type: 'line', data: [], smooth: true, color: '#F53F3F', areaStyle: { opacity: 0.3 } },
                { name: '中危', type: 'line', data: [], smooth: true, color: '#FF7D00', areaStyle: { opacity: 0.3 } },
                { name: '低危', type: 'line', data: [], smooth: true, color: '#165DFF', areaStyle: { opacity: 0.3 } }
            ]
        })
    }

    // 等级分布图
    if (levelChartRef.value) {
        levelChart = echarts.init(levelChartRef.value)

        levelChart.setOption({
            tooltip: { trigger: 'item', formatter: (params) => { return `${params.name}: ${params.value} (${params.percent.toFixed(2)}%)`} },
            legend: { orient: 'vertical', right: 10, top: 'center', itemGap: 10, textStyle: { fontSize: 12 } },
            series: [{
                type: 'pie',
                radius: ['40%', '70%'],
                center: ['35%', '50%'],
                data: [
                    { value: 0, name: '高危', itemStyle: { color: '#F53F3F' } },
                    { value: 0, name: '中危', itemStyle: { color: '#FF7D00' } },
                    { value: 0, name: '低危', itemStyle: { color: '#165DFF' } }
                ],
                label: { 
                    show: true,
                    position: 'outside',  
                    formatter: '{b}: {d}%'
                },
                labelLine: { show: true },
                emphasis: { label: { show: true, formatter: '{b}: {d}%' } }
            }]
        })
    }

    // 热力图
    if (heatmapChartRef.value) {
        heatmapChart = echarts.init(heatmapChartRef.value)
        const hours = Array.from({ length: 24 }, (_, i) => i + '时')
        const days = ['周日', '周六', '周五', '周四', '周三', '周二', '周一']
        heatmapChart.setOption({
            tooltip: { position: 'top' },
            grid: { left: '10%', right: '5%', top: '8%', bottom: '30%' },
            xAxis: { type: 'category', data: hours, splitArea: { show: true } },
            yAxis: { type: 'category', data: days, splitArea: { show: true } },
            visualMap: {
                min: 0, max: 100, calculable: true, orient: 'horizontal', left: 'center', bottom: 5,
                inRange: { color: ['#50a3ba', '#eac736', '#d94e5d'] }
            },
            series: [{
                type: 'heatmap', data: [], label: { show: false },
                emphasis: { itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' } }
            }]
        })
    }
    // 风险IP排行
    if (riskIPChartRef.value) {
        riskIPChart = echarts.init(riskIPChartRef.value)
        riskIPChart.setOption({
            tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
            grid: { left: '20%', right: '5%', bottom: '8%', top: '5%' },
            xAxis: { type: 'value', name: '风险告警数' },
            yAxis: { type: 'category', data: [] },
            series: [{
                type: 'bar',
                data: [],
                itemStyle: { color: '#F53F3F' },
                label: { show: true, position: 'right' }
            }]
        })
    }
    // 协议分布
    if (protoChartRef.value) {
        protoChart = echarts.init(protoChartRef.value)
        protoChart.setOption({
            tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
            legend: { orient: 'vertical', right: 10, top: 'center', itemGap: 8, textStyle: { fontSize: 11 } },
            series: [{
                type: 'pie',
                radius: ['40%', '70%'],
                center: ['35%', '50%'],
                data: [],
                label: { 
                    show: true,
                    position: 'outside',
                    formatter: '{b}: {d}%',
                    fontSize: 11
                },
                labelLine: { show: true },
                avoidLabelOverlap: true,
                labelLayout: {
                    hideOverlap: false,
                    moveOverlap: 'shiftY'
                },
                emphasis: { label: { show: true, formatter: '{b}: {d}%' } }
            }]
        })
    }
    // 服务分布
    if (serviceChartRef.value) {
        serviceChart = echarts.init(serviceChartRef.value)
        serviceChart.setOption({
            tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
            legend: { orient: 'vertical', right: 10, top: 'center', itemGap: 8, textStyle: { fontSize: 11 } },
            series: [{
                type: 'pie',
                radius: ['40%', '70%'],
                center: ['35%', '50%'],
                data: [],
                label: { 
                    show: true,
                    position: 'outside',
                    formatter: '{b}: {d}%',
                    fontSize: 11
                },
                labelLine: { show: true },
                avoidLabelOverlap: true,
                labelLayout: {
                    hideOverlap: false,
                    moveOverlap: 'shiftY'
                },
                emphasis: { label: { show: true, formatter: '{b}: {d}%' } }
            }]
        })
    }
}

// 数据加载
async function loadStats() {
    try {
        const res = await Alova.Get('/api/alarm/statistics/stats/', {
            params: { model: currentModel.value, time_range: timeRange.value }
        })
        if (res?.code === 200) {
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

async function loadTrendChart() {
    try {
        const res = await Alova.Get('/api/alarm/statistics/trend/', {
            params: { model: currentModel.value, trend_type: trendType.value, time_range: timeRange.value }
        })
        if (res?.code === 200 && trendChart) {
            const { time_labels, high_data, medium_data, low_data } = res.data
            trendChart.setOption({
                xAxis: { data: time_labels },
                series: [
                    { data: high_data },
                    { data: medium_data },
                    { data: low_data }
                ]
            })
        }
    } catch (e) {
        console.error('加载趋势图失败:', e)
    }
}

async function loadLevelDistribution() {
    const high = stats.high || 0
    const medium = stats.medium || 0
    const low = stats.low || 0

    if (chartType.value === 'pie') {
        levelChart?.setOption({
            animation: true,
            animationDuration: 800,
            xAxis: null, 
            yAxis: null,
            series: [{
                type: 'pie',
                radius: ['40%', '70%'],
                center: ['40%', '50%'],
                data: [
                    { value: high, name: '高危', itemStyle: { color: '#F53F3F' } },
                    { value: medium, name: '中危', itemStyle: { color: '#FF7D00' } },
                    { value: low, name: '低危', itemStyle: { color: '#165DFF' } }
                ],
                label: { 
                    show: true,
                    position: 'outside',
                    formatter: '{b}: {d}%',
                },
                labelLine: { show: true },
                avoidLabelOverlap: true,
                labelLayout: {
                    hideOverlap: false,
                    moveOverlap: 'shiftY'
                },
                emphasis: { label: { show: true, formatter: '{b}: {d}%' } }
            }],
            tooltip: { trigger: 'item', formatter: (params) => {return `${params.name}: ${params.value} (${params.percent.toFixed(2)}%)`} },
            legend: { orient: 'vertical', right: 10, top: 'center', itemGap: 10 }
        }, { notMerge: true })
    } else {
        levelChart?.setOption({
            tooltip: {
                trigger: 'axis',
                formatter: (params) => {
                    const data = params[0]
                    return `${data.name}: ${data.value}次`
                }
            },
            xAxis: { type: 'category', data: ['高危', '中危', '低危'] },
            yAxis: { type: 'value', name: '告警数量' },
            series: [{ 
                type: 'bar', data: [high, medium, low], 
                itemStyle: { 
                    color: (params) => {
                        const colors = ['#F53F3F', '#FF7D00', '#165DFF']
                        return colors[params.dataIndex]
                    },
                    borderRadius: [4, 4, 0, 0]
                }
            }],
        })
    }
}

async function loadHeatmapChart() {
    try {
        const res = await Alova.Get('/api/alarm/statistics/heatmap/', {
            params: { time_range: timeRange.value }
        })
        if (res?.code === 200 && heatmapChart) {
            heatmapChart.setOption({
                visualMap: { max: res.data.max_value || 100, bottom: 5 },
                series: [{ data: res.data.heatmap_data || [] }]
            })
        }
    } catch (e) {
        console.error('加载热力图失败:', e)
    }
}

async function loadRiskIPChart() {
    try {
        const res = await Alova.Get('/api/alarm/statistics/risk_ip/', {
            params: {
                model: currentModel.value,
                time_range: timeRange.value,
                limit: 10,
                high_only: showHighOnly.value
            }
        })
        if (res?.code === 200 && riskIPChart) {
            const data = res.data || []
            const ips = res.data.map(item => item.src_ip)
            const counts = res.data.map(item => item.count)

            // 没有数据则显示提示
            if (ips.length === 0) {
                riskIPChart.setOption({
                    title: {
                        text: showHighOnly.value ? '暂无高危告警数据' : '暂无告警数据',
                        left: 'center',
                        top: 'center',
                        textStyle: { color: '#999', fontSize: 14 }
                    },
                    // 隐藏x,y
                    xAxis: [],
                    yAxis: [],
                    series: [],
                    tooltip: { show: false },
                    grid: { show: false }
                }, true)
            } else {
                riskIPChart.setOption({
                    title: { show: false },
                    tooltip: { 
                        show: true,
                        trigger: 'axis', 
                        axisPointer: { type: 'shadow' } 
                    },
                    grid: { 
                        show: true,
                        left: '20%', 
                        right: '5%', 
                        bottom: '8%', 
                        top: '5%' 
                    },
                    xAxis: { type: 'value', name: '风险告警数' },
                    yAxis: { type: 'category', data: ips },
                    series: [{
                        type: 'bar',
                        data: counts,
                        itemStyle: { color: '#F53F3F' },
                        label: { show: true, position: 'right' }
                    }]
                }, true)
            }
        }
    } catch (e) {
        console.error('加载风险IP失败:', e)
    }
}

async function loadProtoChart() {
    try {
        const res = await Alova.Get('/api/alarm/statistics/protocol/', {
            params: { model: currentModel.value, time_range: timeRange.value }
        })
        if (res?.code === 200 && protoChart) {
            protoChart.setOption({ 
                tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
                legend: { orient: 'vertical', right: 10, top: 'center', itemGap: 8, textStyle: { fontSize: 11 } },
                series: [{ 
                    type: 'pie',
                    radius: ['40%', '70%'],
                    center: ['40%', '50%'],
                    data: res.data,
                    label: { 
                        show: true,
                        position: 'outside',
                        formatter: '{b}: {d}%',
                        fontSize: 11
                    },
                    labelLine: { show: true },
                    avoidLabelOverlap: true,
                    labelLayout: {
                        hideOverlap: false,
                        moveOverlap: 'shiftY'
                    },
                    emphasis: { label: { show: true, formatter: '{b}: {d}%' } }
                }] 
            }, { notMerge: true })
        }
    } catch (e) {
        console.error('加载协议分布失败:', e)
    }
}

async function loadServiceChart() {
    try {
        const res = await Alova.Get('/api/alarm/statistics/service/', {
            params: { model: currentModel.value, time_range: timeRange.value }
        })
        if (res?.code === 200 && serviceChart) {
            serviceChart.setOption({ 
                tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
                legend: { orient: 'vertical', right: 10, top: 'center', itemGap: 8, textStyle: { fontSize: 11 } },
                series: [{ 
                    type: 'pie',
                    radius: ['40%', '70%'],
                    center: ['40%', '50%'],
                    data: res.data ,
                    label: { 
                        show: true,
                        position: 'outside',
                        formatter: '{b}: {d}%',
                        fontSize: 11
                    },
                    labelLine: { show: true },
                    avoidLabelOverlap: true,
                    labelLayout: {
                        hideOverlap: false,
                        moveOverlap: 'shiftY'
                    },
                    emphasis: { label: { show: true, formatter: '{b}: {d}%' } }
                }] 
            }, { notMerge: true }) 
        }
    } catch (e) {
        console.error('加载服务分布失败:', e)
    }
}

async function loadDetailData() {
    tableLoading.value = true
    try {
        const res = await Alova.Get('/api/alarm/statistics/daily/', {
            params: {
                model: currentModel.value,
                time_range: timeRange.value,
                page: currentPage.value,
                page_size: pageSize.value
            }
        })
        if (res?.code === 200) {
            detailData.value = res.data.data || []
            totalItems.value = res.data.count || 0
        }
    } catch (e) {
        console.error('加载详细数据失败:', e)
    } finally {
        tableLoading.value = false
    }
}

// 分页事件
const handlePageChange = (page) => {
    currentPage.value = page
    loadDetailData()
}

const handlePageSizeChange = (size) => {
    pageSize.value = size
    currentPage.value = 1
    loadDetailData()
}

// 事件处理
const handleTimeRangeChange = () => {
    currentPage.value = 1
    refreshAllCharts()
}

const handleModelChange = () => {
    prevStats.total = 0
    prevStats.high = 0
    prevStats.medium = 0
    prevStats.low = 0

    currentPage.value = 1
    refreshAllCharts()
}

const refreshAllCharts = async () => {
    loading.value = true
    try {
        await Promise.all([
            loadStats(),
            loadTrendChart(),
            loadHeatmapChart(),
            loadRiskIPChart(),
            loadProtoChart(),
            loadServiceChart(),
            loadDetailData()
        ])
        loadLevelDistribution()
    } finally {
        loading.value = false
    }
}

// 导出图表（PNG）
const exportCharts = async () => {
    message.loading('正在导出图表...')
    try {
        const element = document.querySelector('.analysis-container')
        const canvas = await html2canvas(element, { scale: 1.5, backgroundColor: '#ffffff' })
        const link = document.createElement('a')
        link.download = `威胁统计分析_${new Date().toISOString().slice(0, 10)}.png`
        link.href = canvas.toDataURL()
        link.click()
        message.success('图表导出成功')
    } catch (e) {
        message.error('导出失败')
    }
}

// 生成分析报告（PDF）
const generateReport = async () => {
    message.loading('正在生成分析报告...')
    try {
        const res = await Alova.Get('/api/alarm/statistics/generate_report/', {
            params: { model: currentModel.value, time_range: timeRange.value }
        })
        
        if (res && res.code === 200) {
            const element = document.querySelector('.analysis-container')

            // 保存原始样式
            const originalStyle = element.getAttribute('style')
            const originalHeight = element.style.height
            const originalOverflow = element.style.overflow
            
            // 临时解除高度限制
            element.style.height = 'auto'
            element.style.overflow = 'visible'
            
            // 截取完整内容
            const canvas = await html2canvas(element, {
                scale: 2,
                backgroundColor: '#ffffff',
                allowTaint: true,
                useCORS: true,
                windowWidth: element.scrollWidth,
                windowHeight: element.scrollHeight
            })
            
            // 恢复原始样式
            if (originalStyle) {
                element.setAttribute('style', originalStyle)
            } else {
                element.removeAttribute('style')
            }
            element.style.height = originalHeight
            element.style.overflow = originalOverflow
            
            const imgData = canvas.toDataURL('image/png')
            
            // 生成 PDF，自动分页
            const pdf = new jsPDF('p', 'mm', 'a4')
            const pdfWidth = pdf.internal.pageSize.getWidth()
            const pdfHeight = pdf.internal.pageSize.getHeight()
            const imgWidth = pdfWidth
            const imgHeight = (canvas.height * pdfWidth) / canvas.width
            
            let heightLeft = imgHeight
            let position = 0
            
            pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight)
            heightLeft -= pdfHeight
            
            while (heightLeft > 0) {
                position = heightLeft - imgHeight
                pdf.addPage()
                pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight)
                heightLeft -= pdfHeight
            }
            
            pdf.save(`威胁分析报告_${new Date().toISOString().slice(0, 10)}.pdf`)
            message.success('报告生成成功')
        }
    } catch (e) {
        message.error('报告生成失败')
    }
}

// 导出Excel详细数据，直接URL下载
const exportDetailData = async () => {
    if (detailData.value.length === 0) {
        message.warning('没有数据可导出')
        return
    }
    
    message.loading('正在导出数据...')
    try {
        const res = await Alova.Post('/api/alarm/statistics/export/', {
            model: currentModel.value,
            time_range: timeRange.value
        })
        
        if (res && res.code === 200) {
            const { url, filename } = res.data
            
            const link = document.createElement('a')
            link.href = url
            link.download = filename
            document.body.appendChild(link)
            link.click()
            document.body.removeChild(link)
            
            message.success('导出成功')
        } else {
            message.error('导出失败')
        }
    } catch (e) {
        console.error('导出失败:', e)
        message.error('导出失败')
    }
}

const handleResize = () => {
    trendChart?.resize()
    levelChart?.resize()
    heatmapChart?.resize()
    riskIPChart?.resize()
    protoChart?.resize()
    serviceChart?.resize()
}

onMounted(() => {
    initChart()
    refreshAllCharts()
    window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
    // 清理资源
    trendChart?.dispose()
    levelChart?.dispose()
    heatmapChart?.dispose()
    riskIPChart?.dispose()
    protoChart?.dispose()
    serviceChart?.dispose()
    window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.analysis-container {
    padding: 10px;
}

.page-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
}

.page-header h2 {
    margin: 0 0 8px 0;
    font-size: 24px;
    font-weight: 600;
}

.stat-card {
    padding: 22px 24px;
    border-radius: 10px;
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

.stat-card.low {
    border-top: 4px solid #00C48C;
}

.label {
    font-size: 14px;
    color: #666;
    margin-bottom: 8px;
}

.value {
    font-size: 28px;
    font-weight: 600;
    color: #1f2329;
}

.sub-value {
    font-size: 14px;
    color: #999;
    margin-top: 4px;
}

.chart-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.table-card {
    border-radius: 10px;
}

.flex {
    display: flex;
}

.justify-between {
    justify-content: space-between;
}

.items-center {
    align-items: center;
}
</style>