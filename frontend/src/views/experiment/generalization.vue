<template>
    <div class="generalization-container">
        <div class="page-header">
            <div class="header-top-row">
                <div class="header-title-row">
                    <h2>跨数据集泛化分析</h2>
                    <n-tag type="warning" size="large" round>
                        数据分布偏移检测 ⚠️
                    </n-tag>
                </div>
                <n-space style="margin-bottom: 10px">
                    <n-button @click="exportCharts">
                        <template #icon><n-icon><DownloadOutline /></n-icon></template>
                        导出为图片
                    </n-button>
                    <n-button type="primary" @click="generateReport">
                        <template #icon><n-icon><DocumentTextOutline /></n-icon></template>
                        导出为PDF
                    </n-button>
                </n-space>
            </div>
            <n-text depth="3" class="header-subtitle">
                UWF-ZeekData24 模拟流量 · 性能衰减评估
            </n-text>
        </div>

        <!-- 数据集信息 -->
        <n-grid :cols="4" x-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <div class="stat-item">
                    <div class="stat-content">
                        <div class="stat-label">总样本数</div>
                        <div class="stat-value">
                            <n-number-animation
                                :from="prevStats.total"
                                :to="datasetInfo.total"
                                :duration="600"
                                :precision="0"
                                :active="true"
                                show-separator
                            />
                        </div>
                    </div>
                </div>
            </n-gi>
            <n-gi>
                <div class="stat-item">
                    <div class="stat-content">
                        <div class="stat-label">正常流量</div>
                        <div class="stat-value">
                            <n-number-animation
                                :from="prevStats.normal"
                                :to="datasetInfo.normal"
                                :duration="600"
                                :precision="0"
                                :active="true"
                                show-separator
                            />
                        </div>
                    </div>
                </div>
            </n-gi>
            <n-gi>
                <div class="stat-item">
                    <div class="stat-content">
                        <div class="stat-label">攻击流量</div>
                        <div class="stat-value">
                            <n-number-animation
                                :from="prevStats.anomaly"
                                :to="datasetInfo.anomaly"
                                :duration="600"
                                :precision="0"
                                show-separator
                            />
                        </div>
                    </div>
                </div>
            </n-gi>
            <n-gi>
                <div class="stat-item">
                    <div class="stat-content">
                        <div class="stat-label">异常比例</div>
                        <div class="stat-value">{{ datasetInfo.anomaly_ratio }}%</div>
                    </div>
                </div>
            </n-gi>
        </n-grid>

        <!-- 性能衰减对比表 -->
        <n-card style="margin-bottom: 20px" title="📊 性能衰减对比（25-2 → 24）">
            <n-data-table
                :columns="columns"
                :data="modelData"
                :loading="loading"
                :pagination="false"
                bordered
                striped
            />
        </n-card>

        <!-- 图表区域 -->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-bottom: 20px">
            <n-gi>
                <n-card title="准确率对比">
                    <div ref="accuracyChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card title="召回率对比">
                    <div ref="recallChartRef" style="height: 300px"></div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 衰减率柱状图 -->
        <n-card title="各指标衰减幅度">
            <div ref="decayChartRef" style="height: 280px"></div>
        </n-card>

        <!-- 诊断结论卡片 -->
        <n-card style="margin-top: 20px" class="diagnosis-card">
            <n-alert type="warning" title="诊断结论">
                <n-space vertical>
                    <p><strong>数据集概况：</strong>24数据集共 {{ diagnosis.total_samples }} 条，异常比例 {{ diagnosis.anomaly_ratio }}%（训练集为 10%），与训练集分布偏移明显。</p>
                    <p><strong>性能衰减：</strong>无监督模型误报率飙升，AUC 严重失效；集成模型集成模型稳定性更强、衰减更小，鲁棒性更强。</p>
                    <p><strong>最佳模型：</strong>{{ diagnosis.best_model }} 泛化能力最优（F1={{ diagnosis.best_f1?.toFixed(4) }}，AUC={{ diagnosis.best_auc?.toFixed(4) }}），综合指标表现最佳。</p>
                    <p><strong>诊断建议：</strong></p>
                        <p v-for="(item, index) in diagnosis.conclusion" :key="index" style="margin-left: 16px;">
                        {{ index + 1 }}. {{ item }}
                    </p>
                </n-space>
            </n-alert>
        </n-card>
    </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, h } from 'vue'
import { NCard, NGrid, NGi, NDataTable, NTag, NStatistic, NAlert, NSpace, NNumberAnimation, NTooltip, useMessage } from 'naive-ui'
import { DownloadOutline, DocumentTextOutline } from '@vicons/ionicons5'
import * as echarts from 'echarts'
import { Alova } from '@/utils/http/alova'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'


const prevStats = reactive({
    total: 0,
    normal: 0,
    anomaly: 0
})

// 状态
const loading = ref(false)
const message = useMessage()
const datasetInfo = reactive({
    name: '',
    total: 0,
    normal: 0,
    anomaly: 0,
    anomaly_ratio: 0
})

const diagnosis = reactive({
    total_samples: 0,
    anomaly_ratio: 0,
    avg_accuracy_decay: 0,
    avg_recall_decay: 0,
    best_model: '',
    best_recall: 0,
    best_f1: 0,
    worst_decay_model: '',
    worst_recall_decay: 0,
    conclusion: ''
})

const modelData = ref([])

const modelColors = {
    '孤立森林': '#F53F3F',
    'OneClass SVM': '#FF7D00',
    'XGBoost': '#722ED1',
    '随机森林': '#00C48C',
    'LightGBM': '#3370FF'
}

// 图表引用
const accuracyChartRef = ref(null)
const recallChartRef = ref(null)
const decayChartRef = ref(null)

let accuracyChart = null
let recallChart = null
let decayChart = null

// 表格列
const columns = [
    { 
        title: '模型', key: 'name', width: 130,
        render: (row) => {
            return h('span', {
            style: {
                fontWeight: '500',
                color: modelColors[row.name] || '#333'
            }
            }, row.name)
        }
    },
    { title: '类型', key: 'type', width: 80 },
    { 
        title: '24AUC', key: 'auc', width: 80,
        render: (row) => {
            const maxAuc = Math.max(...modelData.value.map(m => m.auc || 0))
            const isBest = row.auc === maxAuc

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            cursor: 'help', fontWeight: isBest ? 700 : 500,
                            color: isBest ? '#00C48C' : '#1f2329'
                        } 
                    }, row.auc?.toFixed(4) || '-'),
                    default: () => `训练集 AUC: ${row.train_auc?.toFixed(4) || '-'}`
                }
            )
        }
    },
    { 
        title: 'AUC↓', key: 'auc_decay', width: 80,
        render: (row) => {
            const decay = row.auc_decay || 0
            const minDecay = Math.min(...modelData.value.map(m => m.auc_decay || 0))
            const isBest = decay === minDecay

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            fontWeight: isBest ? 700 : 500, 
                            cursor: 'help',
                            color: isBest ? '#00C48C' : undefined
                        }
                    }, decay.toFixed(4)),
                    default: () => `训练集: ${row.train_auc?.toFixed(4)} 24数据集: ${row.auc?.toFixed(4)}`
                }
            )
        }
    },
    { 
        title: '24召回率', key: 'recall', width: 85,
        render: (row) => {
            const maxRecall = Math.max(...modelData.value.map(m => m.recall || 0))
            const isBest = row.recall === maxRecall
            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            cursor: 'help', 
                            fontWeight: isBest ? 700 : 500,
                                color: isBest ? '#00C48C' : (row.recall > 80 ? '#00C48C' : '#1f2329')
                        } 
                    }, row.recall.toFixed(2) + '%'),
                    default: () => `训练集召回率: ${row.train_recall}%`
                }
            )
        }
    },
    { 
        title: '召回↓', key: 'recall_decay', width: 85,
        render: (row) => {
            const minDecay = Math.min(...modelData.value.map(m => m.recall_decay || 0))
            const isBest = row.recall_decay === minDecay
            
            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                                fontWeight: isBest ? 700 : 500, 
                                cursor: 'help',
                                color: isBest ? '#00C48C' : undefined
                            }
                    }, row.recall_decay.toFixed(2) + '%' ),
                    default: () => `训练集: ${row.train_recall}% 24数据集: ${row.recall}%`
                }
            )
        }
    },
    { 
        title: '24F1', key: 'f1', width: 80, 
        render: (row) => {
            const maxF1 = Math.max(...modelData.value.map(m => m.f1 || 0))
            const isBest = row.f1 === maxF1

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            cursor: 'help', 
                            fontWeight: isBest ? 700 : 500,
                            color: isBest ? '#00C48C' : '#1f2329'
                        } 
                    }, row.f1 ?.toFixed(4) || '-'),
                    default: () => `训练集 F1: ${row.train_f1?.toFixed(4) || '-'}`
                }
            )
        }
    },
    { 
        title: 'F1↓', key: 'f1_decay', width: 80,
        render: (row) => {
            const decay = row.f1_decay || 0
            const minDecay = Math.min(...modelData.value.map(m => m.f1_decay || 0))
            const isBest = decay === minDecay

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            fontWeight: isBest ? 700 : 500, 
                            cursor: 'help',
                            color: isBest ? '#00C48C' : undefined
                        }
                    }, decay.toFixed(4) ),
                    default: () => `训练集: ${row.train_f1?.toFixed(4)} 24数据集: ${row.f1?.toFixed(4)}`
                }
            )
        }
    },
    { 
        title: '24FPR', key: 'fpr', width: 80,
        render: (row) => {
            const minFpr = Math.min(...modelData.value.map(m => m.fpr || 0))
            const isBest = row.fpr === minFpr

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            cursor: 'help', 
                            fontWeight: isBest ? 700 : 500,
                            color: isBest ? '#00C48C' : undefined 
                        } 
                    }, row.fpr + '%'),
                    default: () => `训练集 FPR: ${(row.train_fpr * 100).toFixed(2)}%`
                }
            )
        }
    },
    { 
        title: 'FPR↑', key: 'fpr_change', width: 85,
        render: (row) => {
            const change = row.fpr_change || 0
            const minChange = Math.min(...modelData.value.map(m => m.fpr_change || 0))
            const isBest = change === minChange

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            fontWeight: isBest ? 700 : 500, 
                            cursor: 'help',
                            color: isBest ? '#00C48C' : undefined
                        }
                    }, (change > 0 ? '+' : '') + change + '%' ),
                    default: () => `训练集: ${(row.train_fpr * 100).toFixed(2)}% 24数据集: ${row.fpr}%`
                }
            )
        }
    },
    { 
        title: '24准确率', key: 'accuracy', width: 85,
        render: (row) => {
            const maxAcc = Math.max(...modelData.value.map(m => m.accuracy || 0))
            const isBest = row.accuracy === maxAcc

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            cursor: 'help', 
                            fontWeight: isBest ? 700 : 500,
                            color: isBest ? '#00C48C' : '#1f2329'
                        } 
                    }, row.accuracy + '%' || '-'),
                    default: () => `训练集准确率: ${row.train_accuracy}%`
                }
            )
        }
    },
    { 
        title: '准确↓', key: 'accuracy_decay', width: 80,
        render: (row) => {
            const minDecay = Math.min(...modelData.value.map(m => m.accuracy_decay || 0))
            const isBest = row.accuracy_decay === minDecay

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            fontWeight: isBest ? 700 : 500, 
                            cursor: 'help',
                            color: isBest ? '#00C48C' : undefined
                        } 
                    }, row.accuracy_decay + '%' || '-'),
                    default: () => `训练集: ${row.train_accuracy}% 24数据集: ${row.accuracy}%`
                }
            )
        }
        
    },
    { 
        title: '24精确率', key: 'precision', width: 85,
        render: (row) => {
            const maxPrec = Math.max(...modelData.value.map(m => m.precision || 0))
            const isBest = row.precision === maxPrec

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            cursor: 'help', 
                            fontWeight: isBest ? 700 : 500,
                            color: isBest ? '#00C48C' : '#1f2329'
                        } 
                    }, (row.precision*100)?.toFixed(2) + '%' || '-'),
                    default: () => `训练集精确率: ${(row.train_precision*100)?.toFixed(2) + '%' || '-'}`
                }
            )
        }
    },
    { 
        title: '精确↓', key: 'precision_decay', width: 80,
        render: (row) => {
            const decay = row.precision_decay || 0
            const minDecay = Math.min(...modelData.value.map(m => m.precision_decay || 0))
            const isBest = decay === minDecay

            return h(
                NTooltip,
                { trigger: 'hover', placement: 'top' },
                {
                    trigger: () => h('span', { 
                        style: { 
                            fontWeight: isBest ? 700 : 500, 
                            cursor: 'help',
                            color: isBest ? '#00C48C' : undefined
                        }
                    }, (decay*100).toFixed(2) + '%' || '-'),
                    default: () => `训练集: ${(row.train_precision*100)?.toFixed(2) + '%'} 24数据集: ${(row.precision*100)?.toFixed(2) + '%'}`
                }
            )
        }
    },
]

// 加载数据
async function loadData() {
    loading.value = true
    try {
        const res = await Alova.Get('/api/experiment/generalization/results/')
        if (res?.code === 200) {
            prevStats.total = datasetInfo.total
            prevStats.normal = datasetInfo.normal
            prevStats.anomaly = datasetInfo.anomaly

            Object.assign(datasetInfo, res.data.datasetInfo)
            Object.assign(diagnosis, res.data.diagnosis)

            const modelMap = {
                'Isolation Forest': '孤立森林',
                'RandomForest': '随机森林'
            }

            modelData.value = res.data.models.map(item => {
                const mappedName = modelMap[item.name] || item.name
                const precisionDecay = item.train_precision - item.precision
                return {
                    ...item,
                    name: mappedName,
                    precision_decay: precisionDecay
                }
            })

            if (diagnosis.conclusion && typeof diagnosis.conclusion === 'string') {
                diagnosis.conclusion = diagnosis.conclusion
                    .split('\n')
                    .filter(item => item.trim() !== '')
            } else if (!Array.isArray(diagnosis.conclusion)) {
                diagnosis.conclusion = []
            }

            renderCharts()
        }
    } catch (e) {
        console.error('加载数据失败:', e)
    } finally {
        loading.value = false
    }
}

// 渲染图表
function renderCharts() {
    if (!modelData.value.length) return

    const models = modelData.value.map(m => m.name)

    const trainAcc = modelData.value.map(m => m.train_accuracy)
    const testAcc = modelData.value.map(m => m.accuracy)

    const trainRecall = modelData.value.map(m => m.train_recall)
    const testRecall = modelData.value.map(m => m.recall)
    const accuracyDecay = modelData.value.map(m => m.accuracy_decay)
    const recallDecay = modelData.value.map(m => m.recall_decay)
    const f1Decay = modelData.value.map(m => (m.f1_decay * 100).toFixed(2))
    const aucDecay = modelData.value.map(m => (m.auc_decay * 100).toFixed(2))
    
    // 准确率对比
    if (accuracyChartRef.value) {
        accuracyChart = echarts.init(accuracyChartRef.value)
        accuracyChart.setOption({
            tooltip: { 
                trigger: 'axis',
                formatter: function(params) {
                    let result = `<strong>${params[0].name}</strong><br/>`
                    params.forEach(p => {
                        result += `${p.marker} ${p.seriesName}: ${p.value.toFixed(2)}%<br/>`
                    })
                    return result
                }
            },
            legend: { data: ['训练集(25-2)', '测试集(24)'], orient: 'horizontal', right: 10, top: 0, itemGap: 15 },
            grid: { left: '10%', right: '5%', bottom: '15%', top: '15%', containLabel: false },
            xAxis: { type: 'category', data: models, axisLabel: { rotate: 20 } },
            yAxis: { 
                type: 'value', name: '准确率(%)', max: 100, 
                    axisLabel: {
                    formatter: (value) => value + '%' 
                } 
            },
            series: [
                { name: '训练集(25-2)', type: 'bar', data: trainAcc, itemStyle: { color: '#3370FF' } },
                { name: '测试集(24)', type: 'bar', data: testAcc, itemStyle: { color: '#FF7D00' } }
            ]
        })
    }
    
    // 召回率对比
    if (recallChartRef.value) {
        recallChart = echarts.init(recallChartRef.value)
        recallChart.setOption({
            tooltip: { 
                trigger: 'axis',
                formatter: function(params) {
                    let result = `<strong>${params[0].name}</strong><br/>`
                    params.forEach(p => {
                        result += `${p.marker} ${p.seriesName}: ${p.value.toFixed(2)}%<br/>`
                    })
                    return result
                }
            },
            legend: { data: ['训练集(25-2)', '测试集(24)'], orient: 'horizontal', right: 10, top: 0, itemGap: 15 },
            grid: { left: '10%', right: '5%', bottom: '15%', top: '15%' },
            xAxis: { type: 'category', data: models, axisLabel: { rotate: 20 } },
            yAxis: { 
                type: 'value', name: '召回率(%)', max: 100,
                axisLabel: {
                    formatter: (value) => value + '%' 
                }
            },
            series: [
                { name: '训练集(25-2)', type: 'bar', data: trainRecall, itemStyle: { color: '#00C48C' } },
                { name: '测试集(24)', type: 'bar', data: testRecall, itemStyle: { color: '#F53F3F' } }
            ]
        })
    }
    
    // 各指标衰减幅度对比
    if (decayChartRef.value) {
        decayChart = echarts.init(decayChartRef.value)
        decayChart.setOption({
            tooltip: { 
                trigger: 'axis', axisPointer: { type: 'shadow' },
                formatter: function(params) {
                    let result = `<strong>${params[0].name}</strong><br/>`
                    params.forEach(p => {
                        const value = parseFloat(p.value)
                        if (!isNaN(value)) {
                            if (p.seriesName === 'F1衰减' || p.seriesName === 'AUC衰减') {
                                result += `${p.marker} ${p.seriesName}：${(value/100).toFixed(4)}<br/>`
                            } else {
                                result += `${p.marker} ${p.seriesName}：${value.toFixed(2)}%<br/>`
                            }    
                        }
                    })
                    return result 
                },
            },
            legend: {
                data: ['准确率衰减', '召回率衰减', 'F1衰减', 'AUC衰减'], 
                orient: 'horizontal', 
                top: 0 
            },
            grid: { left: '10%', right: '5%', bottom: '10%', top: '10%' },
            xAxis: { 
                type: 'value', name: '衰减值(%)',
                axisLabel: { 
                    fontSize: 12,
                    formatter: (value) => value + '%'
                }
            },
            yAxis: { type: 'category', data: models, inverse: true, axisLabel: { fontSize: 12 } },
            series: [
            { 
                    name: '准确率衰减', 
                    type: 'bar', 
                    data: accuracyDecay,
                    itemStyle: { color: '#3370FF' },
                },
                { 
                    name: '召回率衰减', 
                    type: 'bar', 
                    data: recallDecay,
                    itemStyle: { color: '#F53F3F' },
                },
                { 
                    name: 'F1衰减', 
                    type: 'line', 
                    data: f1Decay,
                    itemStyle: { color: '#FF7D00' },
                    lineStyle: { width: 2 },
                    symbol: 'circle',
                    symbolSize: 8
                },
                { 
                    name: 'AUC衰减', 
                    type: 'line', 
                    data: aucDecay,
                    itemStyle: { color: '#722ED1' },
                    lineStyle: { width: 2 },
                    symbol: 'diamond',
                    symbolSize: 8
                }
            ]
        })
    }
}

// 导出图表（PNG）
const exportCharts = async () => {
    message.loading('正在导出图表...')
    try {
        const element = document.querySelector('.generalization-container')
        const canvas = await html2canvas(element, { scale: 1.5, backgroundColor: '#ffffff' })
        const link = document.createElement('a')
        link.download = `跨数据集泛化分析_${new Date().toISOString().slice(0, 10)}.png`
        link.href = canvas.toDataURL()
        link.click()
        message.success('图表导出成功')
    } catch (e) {
        message.error('导出失败')
    }
}

// 生成分析报告（PDF）
const generateReport = async () => {
    message.loading('正在生成跨数据集泛化分析报告...')
    try {
        const element = document.querySelector('.generalization-container')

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
        
        pdf.save(`跨数据集泛化分析报告_${new Date().toISOString().slice(0, 10)}.pdf`)
        message.success('泛化分析报告生成成功')
        
    } catch (e) {
        message.error('泛化分析报告生成失败')
    }
}

function handleResize() {
    accuracyChart?.resize()
    recallChart?.resize()
    decayChart?.resize()
}

onMounted(() => {
    loadData()
    window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
    accuracyChart?.dispose()
    recallChart?.dispose()
    decayChart?.dispose()
    window.removeEventListener('resize', handleResize)
})

</script>

<style scoped>
.generalization-container {
    padding: 20px;
}

.page-header {
    margin-bottom: 24px;
}

.header-top-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 4px;
}

.header-title-row {
    display: flex;
    align-items: center;
    gap: 12px;
}

.page-header h2 {
    margin: 0;
    font-size: 24px;
    font-weight: 600;
    color: #1f2329;
}

.header-subtitle {
  font-size: 14px;
  color: #8f959e;
}

.stat-item {
    text-align: center;
    padding: 16px;
    background: #f8f9fa;
    border-radius: 12px;
    transition: all 0.3s;
}

.stat-item:hover {
    background: #eef0f3;
    transform: translateY(-2px);
}

.stat-label {
    font-size: 14px;
    color: #8f959e;
    margin-bottom: 8px;
}

.stat-value {
    font-size: 32px;
    font-weight: 600;
    color: #1f2329;
    line-height: 1.2;
}

.table-card {
    border-radius: 16px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

:deep(.n-data-table) {
    border-radius: 12px;
}

:deep(.n-data-table td) {
    transition: all 0.2s;
}

:deep(.n-data-table tr:hover td) {
    background-color: #f5f7fa !important;
}

.diagnosis-card :deep(.n-alert) {
    background: linear-gradient(135deg, #fff7e6 0%, #fff 100%);
    border-left: 4px solid #FF7D00;
}

</style>