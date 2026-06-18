<template>
    <div class="chart-container">
        <!-- 页面标题 -->
        <div class="page-header">
            <n-space>
                <n-button @click="exportCharts">
                    <template #icon><n-icon><DownloadOutline /></n-icon></template>
                    导出图表
                </n-button>
                <n-button type="primary" @click="generateReport">
                    <template #icon><n-icon><DocumentTextOutline /></n-icon></template>
                    生成分析报告
                </n-button>
            </n-space>
        </div>

        <!-- 时间范围和模型选择 -->
        <n-card style="margin-bottom: 20px">
            <n-space align="center" justify="space-between">
                <n-space align="center">
                    <span style="font-weight: 500">时间范围：</span>
                    <n-select v-model:value="timeRange" :options="timeOptions" style="width: 140px" @update:value="handleTimeRangeChange"/>
                </n-space>
                <n-space align="center">
                    <span style="font-weight: 500">检测模型：</span>
                    <n-select v-model:value="currentModel" :options="modelOptions" style="width: 180px" @update:value="handleModelChange"/>
                    <n-button type="primary" @click="refreshAllCharts" :loading="loading">
                        <template #icon><n-icon><RefreshOutline /></n-icon></template>
                        刷新
                    </n-button>
                </n-space>
            </n-space>
        </n-card>

        <!-- 统计卡片 -->
        <n-grid :cols="4" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi><n-card hoverable class="stat-card total"><div class="label">总流量数</div>
                <div class="value">
                    <n-number-animation
                        :from="prevStats.total"
                        :to="stats.total"
                        :duration="600"
                        :active="true"
                        :precision="0"
                        show-separator
                    />
                </div><div class="sub-value">{{ timeRangeLabel }}</div></n-card></n-gi>
            <n-gi><n-card hoverable class="stat-card normal"><div class="label">正常流量</div>
                <div class="value">
                    <n-number-animation
                        :from="prevStats.normal"
                        :to="stats.normal"
                        :duration="600"
                        :active="true"
                        :precision="0"
                        show-separator
                    />
                </div><div class="sub-value">{{ normalPercent }}%</div></n-card></n-gi>
            <n-gi><n-card hoverable class="stat-card anomaly"><div class="label">异常流量</div>
                <div class="value">
                    <n-number-animation
                        :from="prevStats.anomaly"
                        :to="stats.anomaly"
                        :duration="600"
                        :active="true"
                        :precision="0"
                        show-separator
                    />
                </div><div class="sub-value">{{ anomalyPercent }}%</div></n-card></n-gi>
            <n-gi><n-card hoverable class="stat-card peak"><div class="label">峰值时段</div><div class="value">{{ stats.peak_hour || '--' }}</div><div class="sub-value">流量最高</div></n-card></n-gi>
        </n-grid>

        <!-- 第一行：流量热力图 -->
        <n-card style="margin-bottom: 20px">
            <template #header><span>🔥 流量热力图 (小时 × 星期)</span></template>
            <div ref="heatmapChartRef" style="height: 350px"></div>
        </n-card>

        <!-- 第二行：行为雷达图 + 异常事件时间线 -->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card>
                    <template #header>
                        <div class="chart-header">
                            <span>🕵️ 异常行为雷达图</span>
                            <n-select 
                                v-model:value="selectedIP" 
                                :options="ipOptions" 
                                placeholder="选择内网IP" 
                                style="width: 150px" 
                                @update:value="loadBehaviorRadar"
                                :loading="!ipOptions.length"
                            />
                        </div>
                    </template>
                    <div ref="behaviorRadarRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card>
                    <template #header><span>⏱️ 异常事件时间线</span></template>
                    <n-scrollbar style="max-height: 300px">
                        <n-timeline v-if="anomalyTimeline.length > 0">
                            <n-timeline-item
                                v-for="event in anomalyTimeline"
                                :key="event.id"
                                :type="event.severity === 'high' ? 'error' : event.severity === 'medium' ? 'warning' : 'info'"
                                :title="event.title"
                                :time="event.time"
                                line-type="default"
                            >
                                <n-space>
                                    <n-tag :type="event.severity === 'high' ? 'error' : event.severity === 'medium' ? 'warning' : 'info'" round>
                                        {{ event.severity_text || (event.severity === 'high' ? '高危' : event.severity === 'medium' ? '中危' : '低危') }}
                                    </n-tag>
                                    <n-text>{{ event.content }}</n-text>
                                </n-space>
                            </n-timeline-item>
                        </n-timeline>
                        <n-empty v-else description="暂无异常事件" style="padding: 40px 0"/>
                    </n-scrollbar>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 第三行：流量趋势 + 流量流向分析 (桑基图)-->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card>
                    <template #header>
                        <div class="chart-header">
                            <span>📈 流量趋势</span>
                            <n-radio-group v-model:value="trendType" size="small" @update:value="loadTrendChart">
                                <n-radio-button value="hour">按小时</n-radio-button>
                                <n-radio-button value="day">按天</n-radio-button>
                            </n-radio-group>
                        </div>
                    </template>
                    <div ref="trendChartRef" style="height: 350px"></div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card>
                    <template #header><span>🌊 流量流向分析 (桑基图)</span></template>
                    <div ref="sankeyChartRef" style="height: 350px"></div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 第四行：Top源IP + Top目的端口 -->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card>
                    <template #header>
                        <div class="chart-header">
                            <span>🔝 Top 10 活跃源IP</span>
                            <n-switch v-model:value="showAnomalyOnly" @update:value="loadSrcIPChart">
                                <template #checked>仅异常</template>
                                <template #unchecked>全部</template>
                            </n-switch>
                        </div>
                    </template>
                    <div ref="srcIPChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card>
                    <template #header>
                        <div class="chart-header">
                            <span>🔌 Top 10 目的端口</span>
                            <n-switch v-model:value="showAnomalyOnlyForPort" @update:value="loadPortChart">
                                <template #checked>仅异常</template>
                                <template #unchecked>全部</template>
                            </n-switch>
                        </div>
                    </template>
                    <div ref="portChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 第五行：工作时间对比 + 置信度分布 -->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card style="height: 100%">
                    <template #header><span>⏰ 工作时间 vs 非工作时间</span></template>
                    <div ref="workHourChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card style="height: 100%">
                    <template #header>
                        <div class="chart-header">
                            <span>📊 异常检测置信度分布</span>
                            <n-radio-group v-model:value="confidenceModel" size="small" @update:value="loadConfidenceChart">
                                <n-radio-button value="if">IF</n-radio-button>
                                <n-radio-button value="svm">SVM</n-radio-button>
                                <n-radio-button value="xgb">XGB</n-radio-button>
                                <n-radio-button value="rf">RF</n-radio-button>
                                <n-radio-button value="lgb">LGB</n-radio-button>
                            </n-radio-group>
                        </div>
                    </template>
                    <div ref="confidenceChartRef" style="height: 300px"></div>
                    <div style="margin-top: 8px; text-align: center; font-size: 12px; color: #999">
                    <span v-if="confidenceModel === 'if' || confidenceModel === 'svm'">
                        ※ 使用分位数分箱展示分数分布
                    </span>
                    <span v-else>
                        ※ 基于模型输出的概率值
                    </span>
                </div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 第六行：异常占比 + 协议分布 + 服务分布 -->
        <n-grid :cols="3" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi><n-card><template #header><span>🥧 异常流量占比</span></template><div ref="pieChartRef" style="height: 280px"></div></n-card></n-gi>
            <n-gi><n-card><template #header><span>🌐 协议分布</span></template><div ref="protoChartRef" style="height: 280px"></div></n-card></n-gi>
            <n-gi><n-card><template #header><span>🔧 服务分布</span></template><div ref="serviceChartRef" style="height: 280px"></div></n-card></n-gi>
        </n-grid>
    </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, computed } from 'vue'
import { 
    NCard, NGrid, NGi, NSelect, NRadioGroup, NRadioButton, 
    NButton, NSpace, NText, NIcon, NSwitch, NTag, NStatistic,
    NProgress, NTimeline, NTimelineItem, NScrollbar, NEmpty, useMessage, NNumberAnimation
} from 'naive-ui'
import { RefreshOutline, DownloadOutline, DocumentTextOutline } from '@vicons/ionicons5'
import * as echarts from 'echarts'
import { Alova } from '@/utils/http/alova'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'

const message = useMessage()

// 状态管理 
const loading = ref(false)
const currentModel = ref('rf')
const timeRange = ref('1h')
const trendType = ref('hour')
const showAnomalyOnly = ref(false)
const showAnomalyOnlyForPort = ref(false)
const selectedIP = ref(null)
const confidenceModel = ref('rf')
const ipOptions = ref([])

// 统计数据
const stats = reactive({
    total: 0,
    normal: 0,
    anomaly: 0,
    peak_hour: null
})

const prevStats = reactive({
    total: 0,
    normal: 0,
    anomaly: 0
})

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

// 时间范围标签
const timeRangeLabel = computed(() => {
    const option = timeOptions.find(t => t.value === timeRange.value)
    return option ? option.label : '最近1小时'
})

// 近期事件
const anomalyTimeline = ref([])

// 图表引用
const trendChartRef = ref(null)
const pieChartRef = ref(null)
const heatmapChartRef = ref(null)
const protoChartRef = ref(null)
const serviceChartRef = ref(null)
const srcIPChartRef = ref(null)
const portChartRef = ref(null)
const behaviorRadarRef = ref(null)
const confidenceChartRef = ref('rf')
const workHourChartRef = ref(null)
const sankeyChartRef = ref(null)

let trendChart = null
let pieChart = null
let heatmapChart = null
let protoChart = null
let serviceChart = null
let srcIPChart = null
let portChart = null
let behaviorRadar = null
let confidenceChart = null
let workHourChart = null
let sankeyChart = null

// 模型选项
const modelOptions = [
    { label: '模型1-孤立森林', value: 'if' },
    { label: '模型2-OneClass SVM', value: 'svm' },
    { label: '模型3-XGBoost', value: 'xgb' },
    { label: '模型4-随机森林', value: 'rf' },
    { label: '模型5-LightGBM', value: 'lgb' }
]

const modelNameMap = {
    'if': '孤立森林',
    'svm': 'OneClass SVM',
    'xgb': 'XGBoost',
    'rf': '随机森林',
    'lgb': 'LightGBM'
}

const currentModelName = computed(() => modelNameMap[currentModel.value] || currentModel.value)

// 计算百分比
const normalPercent = computed(() => {
    if (stats.total === 0) return '0.0'
    return ((stats.normal / stats.total) * 100).toFixed(1)
})

const anomalyPercent = computed(() => {
    if (stats.total === 0) return '0.0'
    return ((stats.anomaly / stats.total) * 100).toFixed(1)
})


// 图表初始化
const initCharts = () => {
    // 趋势图
    if (trendChartRef.value) {
        trendChart = echarts.init(trendChartRef.value)
        trendChart.setOption({
            tooltip: { trigger: 'axis' },
            legend: { data: ['总流量', '正常流量', '异常流量'], top: 0 },
            grid: { left: '3%', right: '4%', bottom: '10%', containLabel: true },
            xAxis: { type: 'category', data: [], axisLabel: { rotate: 30, interval: 'auto', fontSize: 11 } },
            yAxis: { type: 'value', name: '流量数量' },
            series: [
                { 
                    name: '总流量', 
                    type: 'line', 
                    data: [], 
                    smooth: true, 
                    color: '#6366f1',
                    areaStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            { offset: 0, color: 'rgba(99, 102, 241, 0.45)' },
                            { offset: 0.4, color: 'rgba(99, 102, 241, 0.25)' },
                            { offset: 1, color: 'rgba(99, 102, 241, 0.03)' }
                        ])
                    },
                    lineStyle: { width: 3 }
                },
                { 
                    name: '正常流量', 
                    type: 'line', 
                    data: [], 
                    smooth: true, 
                    color: '#14b8a6',
                    areaStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            { offset: 0, color: 'rgba(20, 184, 166, 0.35)' },
                            { offset: 0.4, color: 'rgba(20, 184, 166, 0.18)' },
                            { offset: 1, color: 'rgba(20, 184, 166, 0.02)' }
                        ])
                    },
                    lineStyle: { width: 2.5 }
                },
                { 
                    name: '异常流量', 
                    type: 'line', 
                    data: [], 
                    smooth: true, 
                    color: '#f97316',
                    areaStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            { offset: 0, color: 'rgba(249, 115, 22, 0.4)' },
                            { offset: 0.4, color: 'rgba(249, 115, 22, 0.2)' },
                            { offset: 1, color: 'rgba(249, 115, 22, 0.04)' }
                        ])
                    },
                    lineStyle: { width: 2.5 }
                }
            ]
        })
    }
    
    // 饼图 异常流量占比
    if (pieChartRef.value) {
        pieChart = echarts.init(pieChartRef.value)
        pieChart.setOption({
            tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
            legend: { orient: 'vertical', right: 5, top: '15', itemGap: 10, textStyle: { fontSize: 12 } },
            series: [{
                type: 'pie',
                radius: ['40%', '70%'],  // 环形饼图
                center: ['40%', '50%'],
                data: [
                    { value: 0, name: '正常流量', itemStyle: { color: '#00C48C' } },
                    { value: 0, name: '异常流量', itemStyle: { color: '#F53F3F' } }
                ],
                label: { show: false },
                labelLine: { show: false } 
            }]
        })
    }
    // 协议分布
    if (protoChartRef.value) {
        protoChart = echarts.init(protoChartRef.value)
        protoChart.setOption({
            tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
            legend: { orient: 'vertical', right: 5, top: 15, itemGap: 10, textStyle: { fontSize: 12 } },
            series: [{ 
                type: 'pie', radius: ['40%', '70%'], center: ['40%', '50%'], data: [], 
                label: { show: false },
                labelLine: { show: false } 
            }]
        })
    }
    
    // 服务分布
    if (serviceChartRef.value) {
        serviceChart = echarts.init(serviceChartRef.value)
        serviceChart.setOption({
            tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
            legend: { 
                orient: 'vertical', right: 5, top: 'middle', itemGap: 8, textStyle: { fontSize: 11 },
                formatter: (name) => {
                    // 超过10个字符换行
                    if (name.length > 10) {
                        return name.slice(0, 10) + '\n' + name.slice(10)
                    }
                    return name
                }
            },
            series: [{ 
                type: 'pie', radius: ['40%', '70%'], center: ['35%', '50%'], data: [], 
                label: { show: false },
                labelLine: { show: false } 
            }]
        })
    }

    // 热力图
    if (heatmapChartRef.value) {
        heatmapChart = echarts.init(heatmapChartRef.value)
        const hours = Array.from({length: 24}, (_, i) => i + '时')
        const days = ['周日', '周六', '周五', '周四', '周三', '周二', '周一']
        heatmapChart.setOption({
            tooltip: { 
                position: 'top',
                formatter: (params) => {
                    return `星期: ${days[params.data[1]]}<br/>小时: ${params.data[0]}时<br/>流量: ${params.data[2]}`
                }
            },
            grid: { left: '10%', right: '12%', top: '8%', bottom: '10%'},
            xAxis: { type: 'category', data: hours, splitArea: { show: true } },
            yAxis: { type: 'category', data: days, splitArea: { show: true } },
            visualMap: { 
                min: 0, max: 100, calculable: true, orient: 'vertical', 
                right: '5', itemWidth: 25, itemHeight: 180,
                inRange: { color: ['#50a3ba', '#eac736', '#d94e5d'] } },
                text: ['高', '低'], textStyle: { fontSize: 11 },
            series: [{ 
                type: 'heatmap', data: [], label: { show: false },
                emphasis: {
                    itemStyle: {
                        shadowBlur: 10,
                        shadowColor: 'rgba(0, 0, 0, 0.3)'
                    }
                },
                itemStyle: {
                    borderColor: '#fff',
                    borderWidth: 1
                }
            }]
        })
    }
    
    // Top源IP
    if (srcIPChartRef.value) {
        srcIPChart = echarts.init(srcIPChartRef.value)
        srcIPChart.setOption({
            tooltip: { 
                trigger: 'axis', axisPointer: { type: 'shadow' }, 
                formatter: (params) => {
                    return `IP: ${params[0].name}<br/>流量: ${params[0].value} 次`
                } 
            },
            grid: { left: '3%', right: '8%', bottom: '8%', top: '5%', containLabel: true },
            xAxis: { type: 'value', name: '流量数量',nameLocation: 'middle', nameGap: 30 },
            yAxis: { type: 'category', data: [] },
            series: [{ type: 'bar', data: [], itemStyle: { color: '#3370FF' }, label: { show: true, position: 'right' } }]
        })
    }
    
    // 端口分布
    if (portChartRef.value) {
        portChart = echarts.init(portChartRef.value)
        portChart.setOption({
            tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
            grid: { left: '5%', right: '5%', bottom: '8%', containLabel: true },
            xAxis: { type: 'category', data: [], axisLabel: { rotate: 30 } },
            yAxis: { type: 'value', name: '连接次数' },
            series: [{ type: 'bar', data: [], itemStyle: { color: '#722ED1' }, label: { show: true, position: 'top' } }]
        })
    }
    
    // 行为雷达图
    if (behaviorRadarRef.value) {
        behaviorRadar = echarts.init(behaviorRadarRef.value)
        behaviorRadar.setOption({
            tooltip: {  
                trigger: 'item',
                formatter: (params) => {
                    const indicators = ['连接频率', '数据上传量', '数据下载量', '访问目标数', '非工作时间活动', '敏感端口访问']
                    let html = `<strong>${params.name}</strong><br/>`
                    params.value.forEach((val, idx) => {
                        html += `${indicators[idx]}: ${val}<br/>`
                    })
                    return html
                }
            },
            radar: {
                indicator: [
                    { name: '连接频率', max: 100 },
                    { name: '数据上传量', max: 100 },
                    { name: '数据下载量', max: 100 },
                    { name: '访问目标数', max: 100 },
                    { name: '非工作时间活动', max: 100 },
                    { name: '敏感端口访问', max: 100 }
                ],
                shape: 'circle',
                center: ['50%', '50%'],
                radius: '60%'
            },
            series: [{
                type: 'radar',
                data: [
                    { value: [0, 0, 0, 0, 0, 0], name: '当前行为', areaStyle: { color: 'rgba(245, 63, 63, 0.3)' } },
                    { value: [0, 0, 0, 0, 0, 0], name: '历史基线', areaStyle: { color: 'rgba(51, 112, 255, 0.2)' } }
                ]
            }]
        })
    }
    
    // 置信度分布
    if (confidenceChartRef.value) {
        if (confidenceChart) {
            confidenceChart.dispose()
        }
        confidenceChart = echarts.init(confidenceChartRef.value)
        confidenceChart.setOption({
            tooltip: { trigger: 'axis' },
                grid: {
                left: '5%',
                right: '5%',
                bottom: '15%',   
                top: '10%',
                containLabel: false
            },
            xAxis: { 
                type: 'category', 
                data: ['0-10%', '10-20%', '20-30%', '30-40%', '40-50%', 
                        '50-60%', '60-70%', '70-80%', '80-90%', '90-100%'],
                axisLabel: { 
                    fontSize: 10,
                    interval: 0,       
                    rotate: 30,  // 旋转 30 度，避免重叠
                    margin: 10
                }
            },
            yAxis: { type: 'value', name: '样本数量' },
            series: [{
                type: 'bar', data: [], barWidth: '70%', 
                itemStyle: { 
                    color: params => {
                        // 颜色渐变：低分绿色，中分黄色，高分红色
                        const colors = ['#00C48C', '#00C48C', '#52C41A', '#FAAD14', '#FAAD14',
                                        '#FF7D00', '#FF7D00', '#F53F3F', '#F53F3F', '#F53F3F']
                        return colors[params.dataIndex] || '#3370FF' 
                    },
                    label: { show: true, position: 'top' }
                }
            }],

        })
    }
    
    // 工作时间对比
    if (workHourChartRef.value) {
        workHourChart = echarts.init(workHourChartRef.value)
        workHourChart.setOption({
            tooltip: { trigger: 'axis' },
            legend: { data: ['工作时间', '非工作时间'], top: 0 },
            grid: { left: '10%', right: '5%', bottom: '10%', containLabel: true },
            xAxis: { type: 'category', data: ['总流量', '正常流量', '异常流量'] },
            yAxis: { type: 'value', name: '流量数量' },
            series: [
                { name: '工作时间', type: 'bar', data: [], itemStyle: { color: '#3370FF' } },
                { name: '非工作时间', type: 'bar', data: [], itemStyle: { color: '#FF7D00' } }
            ]
        })
    }
    
    // 桑基图
    if (sankeyChartRef.value) {
        sankeyChart = echarts.init(sankeyChartRef.value)
        sankeyChart.showLoading({
            text: '加载桑基图...',
            color: '#3370FF',
            maskColor: 'rgba(255, 255, 255, 0.8)'
        })
        sankeyChart.setOption({
            tooltip: { trigger: 'item', triggerOn: 'mousemove' },
            series: [{
                type: 'sankey',
                layout: 'none',
                emphasis: { focus: 'adjacency' },
                data: [],
                links: [],
                lineStyle: { color: 'gradient', curveness: 0.5 },
                label: { fontSize: 11 }
            }]
        })
    }
}

// 数据加载函数
async function loadStats() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/stats/', {
            params: { model: currentModel.value, time_range: timeRange.value }
        })
        
        if (res && res.code === 200) {
            prevStats.total = stats.total
            prevStats.normal = stats.normal
            prevStats.anomaly = stats.anomaly

            stats.total = res.data.total || 0
            stats.normal = res.data.normal || 0
            stats.anomaly = res.data.anomaly || 0
            stats.peak_hour = res.data.peak_hour || null
            
            if (pieChart) {
                pieChart.setOption({
                    series: [{
                        data: [
                            { value: stats.normal, name: '正常流量' },
                            { value: stats.anomaly, name: '异常流量' }
                        ]
                    }]
                })
            }
        }
    } catch (e) {
        console.error('加载统计失败:', e)
    }
}

async function loadTrendChart() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/trend/', {
            params: { 
                model: currentModel.value, 
                trend_type: trendType.value
            }
        })
        
        if (res && res.code === 200 && trendChart) {
            const { time_labels, total_data, normal_data, anomaly_data } = res.data
            trendChart.setOption({
                xAxis: { data: time_labels },
                series: [
                    { data: total_data },
                    { data: normal_data },
                    { data: anomaly_data }
                ]
            })
        }
    } catch (e) {
        console.error('加载趋势图失败:', e)
    }
}

async function loadHeatmapChart() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/heatmap/', {
            params: { time_range: timeRange.value }
        })
        
        if (res && res.code === 200 && heatmapChart) {
            heatmapChart.setOption({
                visualMap: { max: res.data.max_value || 100 },
                series: [{ data: res.data.heatmap_data || [] }]
            })
        }
    } catch (e) {
        console.error('加载热力图失败:', e)
    }
}

async function loadProtoChart() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/protocol/', {
            params: { time_range: timeRange.value }
        })
        
        if (res && res.code === 200 && protoChart) {
            protoChart.setOption({ series: [{ data: res.data }] })
        }
    } catch (e) {
        console.error('加载协议分布失败:', e)
    }
}

async function loadServiceChart() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/service/', {
            params: { time_range: timeRange.value }
        })
        
        if (res && res.code === 200 && serviceChart) {
            serviceChart.setOption({ series: [{ data: res.data }] })
        }
    } catch (e) {
        console.error('加载服务分布失败:', e)
    }
}

async function loadSrcIPChart() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/src_ip/', {
            params: {
                model: currentModel.value,
                time_range: timeRange.value,
                limit: 10,
                anomaly_only: showAnomalyOnly.value
            }
        })
        
        if (res && res.code === 200 && srcIPChart) {
            const ips = res.data.map(item => item.src_ip)
            const counts = res.data.map(item => item.count)
            
            srcIPChart.setOption({
                yAxis: { data: ips },
                series: [{ data: counts }]
            })
            
            ipOptions.value = res.data.map(item => ({ label: item.src_ip, value: item.src_ip }))
            if (ipOptions.value.length > 0 && !selectedIP.value) {
                selectedIP.value = ipOptions.value[0].value
                loadBehaviorRadar()
            }
        }
    } catch (e) {
        console.error('加载源IP统计失败:', e)
    }
}

async function loadPortChart() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/port/', {
            params: { 
                model: currentModel.value,
                time_range: timeRange.value, 
                limit: 10,
                anomaly_only: showAnomalyOnlyForPort.value
            }
        })
        
        if (res && res.code === 200 && portChart) {
            const ports = res.data.map(item => item.dest_port.toString())
            const counts = res.data.map(item => item.count)
            
            portChart.setOption({
                xAxis: { data: ports },
                series: [{ data: counts }]
            })
        }
    } catch (e) {
        console.error('加载端口统计失败:', e)
    }
}

async function loadBehaviorRadar() {
    if (!selectedIP.value) return
    
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/behavior_radar/', {
            params: { src_ip: selectedIP.value, time_range: timeRange.value }
        })
        
        if (res && res.code === 200 && behaviorRadar) {
            behaviorRadar.setOption({
                series: [{
                    data: [
                        { 
                            value: res.data.current, name: '当前行为', 
                            areaStyle: { color: 'rgba(245, 63, 63, 0.3)' }, 
                            itemStyle: { color: '#F53F3F' }
                        },
                        { 
                            value: res.data.baseline, name: '历史基线', 
                            areaStyle: { color: 'rgba(51, 112, 255, 0.2)' }, 
                            itemStyle: { color: '#3370FF' }
                        }
                    ]
                }]
            })
        }
    } catch (e) {
        console.error('加载行为雷达图失败:', e)
    }
}

async function loadConfidenceChart() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/confidence/', {
            params: { model: confidenceModel.value, time_range: timeRange.value }
        })
        
        if (res && res.code === 200 && confidenceChart) {
            const bins = res.data.bins || []
            const modelType = res.data.model_type
            
            // 根据模型类型调整X轴标签
            let xAxisData = ['0-10%', '10-20%', '20-30%', '30-40%', '40-50%', 
                             '50-60%', '60-70%', '70-80%', '80-90%', '90-100%']
            
            if (modelType === 'unsupervised') {
                // 无监督模型用分位数区间
                xAxisData = ['0-10%', '10-20%', '20-30%', '30-40%', '40-50%', 
                             '50-60%', '60-70%', '70-80%', '80-90%', '90-100%']
            }
            confidenceChart.setOption({
                xAxis: { data: xAxisData },
                series: [{ data: bins }]
            })
        }
    } catch (e) {
        console.error('加载置信度分布失败:', e)
    }
}

async function loadWorkHourChart() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/work_hour/', {
            params: { model: currentModel.value, time_range: timeRange.value }
        })
        
        if (res && res.code === 200 && workHourChart) {
            const { work_hours, non_work_hours } = res.data
            workHourChart.setOption({
                series: [
                    { data: [work_hours.total, work_hours.normal, work_hours.anomaly] },
                    { data: [non_work_hours.total, non_work_hours.normal, non_work_hours.anomaly] }
                ]
            })
        }
    } catch (e) {
        console.error('加载工作时间对比失败:', e)
    }
}

async function loadSankeyChart() {
    try {
        if (sankeyChart) {
            sankeyChart.showLoading({
                text: '加载桑基图...',
                color: '#3370FF',
                maskColor: 'rgba(255, 255, 255, 0.8)'
            })
        }
        
        const res = await Alova.Get('/api/detection/flow/statistics/sankey/', {
            params: { time_range: timeRange.value, limit: 8 }
        })
        
        if (res && res.code === 200 && sankeyChart) {
            sankeyChart.hideLoading()
            if (res.data.nodes && res.data.nodes.length > 0) {
                sankeyChart.setOption({
                    title: { show: false }, 
                    series: [{
                        data: res.data.nodes,
                        links: res.data.links
                    }]
                })
            } else {
                sankeyChart.setOption({
                    title: { text: '暂无数据', left: 'center', top: 'center', show: true },
                    series: [{ data: [], links: [] }]
                })
            }
        }
    } catch (e) {
        console.error('加载桑基图失败:', e)
        if (sankeyChart) {
            sankeyChart.hideLoading()
            sankeyChart.setOption({
                title: { text: '加载失败', left: 'center', top: 'center', show: true  },
                series: [{ data: [], links: [] }]
            })
        }
    }
}

async function loadAnomalyTimeline() {
    try {
        const res = await Alova.Get('/api/detection/flow/statistics/anomaly_timeline/', {
            params: { model: currentModel.value, time_range: timeRange.value, limit: 20 }
        })
        
        if (res && res.code === 200) {
            anomalyTimeline.value = res.data || []
        }
    } catch (e) {
        console.error('加载异常时间线失败:', e)
    }
}

// 事件处理
const handleTimeRangeChange = () => {
    refreshAllCharts()
}

const handleModelChange = () => {
    prevStats.total = 0
    prevStats.normal = 0
    prevStats.anomaly = 0

    refreshAllCharts()
}

const refreshAllCharts = async () => {
    loading.value = true
    try {
        await Promise.all([
            loadStats(),
            loadTrendChart(),
            loadHeatmapChart(),
            loadProtoChart(),
            loadServiceChart(),
            loadSrcIPChart(),
            loadPortChart(),
            loadConfidenceChart(),
            loadWorkHourChart(),
            loadSankeyChart(),
            loadAnomalyTimeline(),
            loadBehaviorRadar()
        ])
    } finally {
        loading.value = false
    }
}

const exportCharts = async () => {
    message.loading('正在导出图表...')
    try {
        const element = document.querySelector('.chart-container')
        const canvas = await html2canvas(element, { scale: 1.5, backgroundColor: '#ffffff' })
        const link = document.createElement('a')
        link.download = `流量统计图表_${new Date().toISOString().slice(0, 10)}.png`
        link.href = canvas.toDataURL()
        link.click()
        message.success('图表导出成功')
    } catch (e) {
        message.error('导出失败')
    }
}

const generateReport = async () => {
    message.loading('正在生成分析报告...')
    try {
        const element = document.querySelector('.chart-container')
        const startTime = performance.now()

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
        
        const endTime = performance.now()
        const duration = (endTime - startTime)
        console.log(`耗时: ${duration}ms`)

        pdf.save(`流量分析报告_${new Date().toISOString().slice(0, 10)}.pdf`)
        message.success('报告生成成功')
    } catch (e) {
        console.error('生成报告失败:', e)
        message.error('报告生成失败')
    }
}

const handleResize = () => {
    trendChart?.resize()
    pieChart?.resize()
    heatmapChart?.resize()
    protoChart?.resize()
    serviceChart?.resize()
    srcIPChart?.resize()
    portChart?.resize()
    behaviorRadar?.resize()
    confidenceChart?.resize()
    workHourChart?.resize()
    sankeyChart?.resize()
}

// 生命周期 
onMounted(() => {
    initCharts()
    refreshAllCharts()
    window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
    trendChart?.dispose()
    pieChart?.dispose()
    heatmapChart?.dispose()
    protoChart?.dispose()
    serviceChart?.dispose()
    srcIPChart?.dispose()
    portChart?.dispose()
    behaviorRadar?.dispose()
    confidenceChart?.dispose()
    workHourChart?.dispose()
    sankeyChart?.dispose()
    window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.chart-container {
    padding: 20px;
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
    padding: 20px 24px;
    border-radius: 10px;
}

.stat-card.total { border-top: 4px solid #3370FF; }
.stat-card.normal { border-top: 4px solid #00C48C; }
.stat-card.anomaly { border-top: 4px solid #F53F3F; }
.stat-card.peak { border-top: 4px solid #722ED1; }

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
</style>