<template>
    <div class="train-container">
        <div class="page-header">
            <div class="header-top-row">
                <div class="header-title-row">
                    <h2>模型训练评估</h2>
                    <n-tag type="success" size="large" round>
                        ✅ 训练完成 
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
                UWF-ZeekDataSum25-2 特征筛选 · 性能对比 · 训练评估
            </n-text>
        </div>

        <!-- 数据集信息 -->
        <n-grid :cols="3" x-gap="24" style="margin-top: 20px">
            <n-gi>
                <div class="stat-item">
                    <div class="stat-content">
                        <div class="stat-label">训练集样本</div>
                        <div class="stat-value">
                            <n-number-animation
                                :from="prevStats.train"
                                :to="datasetInfo.train_samples"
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
                        <div class="stat-label">测试集样本</div>
                        <div class="stat-value">
                            <n-number-animation
                                :from="prevStats.test"
                                :to="datasetInfo.test_samples"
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
                        <div class="stat-value">{{ datasetInfo.anomaly_ratio }}</div>
                    </div>
                </div>
            </n-gi>
        </n-grid>

        <!-- 模型性能对比表格 -->
        <n-card style="margin-top: 20px" title="模型筛选前性能对比（15维原始特征集）">
            <template #header-extra>
                <n-tag type="info" round>含泄露特征 orig_ip_bytes</n-tag>
            </template>
            <n-data-table
                :columns="oldColumns"
                :data="oldModelData"
                :loading="loading"
                :pagination="false"
                bordered
                striped
                size="small"
            />
        </n-card>

        <n-card style="margin-top: 20px" title="模型筛选后性能对比（16维最终特征集）">
            <template #header-extra>
                <n-tag type="info" round>已剔除泄露特征</n-tag>
            </template>
            <n-data-table
                :columns="newColumns"
                :data="newModelData"
                :loading="loading"
                :pagination="false"
                bordered
                striped
                size="small"
            />
        </n-card>

        <!-- 图表 -->
        <n-grid :cols="2" x-gap="16" y-gap="16" style="margin-top: 20px">
            <n-gi>
                <n-card>
                    <template #header>
                        <div class="card-header">
                            <span>ROC曲线对比</span>
                            <n-radio-group v-model:value="chartDataType" size="small" @update:value="onChartDataChange">
                                <n-radio-button value="new">筛选后</n-radio-button>
                                <n-radio-button value="old">筛选前</n-radio-button>
                            </n-radio-group>
                        </div>
                    </template>
                    <div ref="rocChartRef" style="height: 320px"></div>
                </n-card>
            </n-gi>
            <n-gi>
                <n-card title="特征重要性分析">
                    <template #header-extra>
                        <n-space align="center">
                            <n-radio-group v-model:value="importanceDataType" size="small" @update:value="loadFeatureImportance">
                                <n-radio-button value="new">筛选后</n-radio-button>
                                <n-radio-button value="old">筛选前</n-radio-button>
                            </n-radio-group>
                            <n-select 
                                v-model:value="importanceModel" 
                                :options="importanceOptions" 
                                size="small" 
                                style="width: 140px"
                                @update:value="loadFeatureImportance"
                            />
                        </n-space>
                    </template>
                    <div ref="importanceChartRef" style="height: 320px"></div>
                    <div v-if="!hasImportance" class="no-data-tip">
                        该模型不支持特征重要性分析
                    </div>
                </n-card>
            </n-gi>
        </n-grid>

        <!-- 混淆矩阵 -->
        <n-card style="margin-top: 20px">
            <template #header>
                <div class="card-header">
                    <span>混淆矩阵对比</span>
                    <n-radio-group v-model:value="chartDataType" size="small" @update:value="onChartDataChange">
                        <n-radio-button value="new">筛选后</n-radio-button>
                        <n-radio-button value="old">筛选前</n-radio-button>
                    </n-radio-group>
                </div>
            </template>
            <n-grid :cols="3" x-gap="16" y-gap="16">
                <n-gi v-for="model in currentModels" :key="model.key">
                    <div :ref="el => setCmRef(model.key, el)" style="height: 220px"></div>
                    <div class="cm-title">{{ model.name }}</div>
                </n-gi>
            </n-grid>
        </n-card>

        <!-- 训练结论 -->
        <n-card style="margin-top: 20px">
            <n-alert type="success" title="训练结论">
                <n-space vertical>
                    <p><strong>1. 泄露特征确认：</strong>
                        特征重要性分析表明，<strong>{{ conclusion.leakage_feature }}</strong> 
                        在筛选前占据模型决策主导地位（XGBoost/随机森林 重要性达 {{ conclusion.leakage_importance }}，
                        LightGBM 重要性占比高达 <strong>{{ conclusion.lgb_leakage_importance_ratio }}</strong>），
                        因其与标签高度相关，确认为数据泄露特征。
                    </p>
                    <p>
                        <strong>2. 无监督模型变化：</strong>
                        剔除泄露特征后，孤立森林召回率从 {{ conclusion.if_recall_old }}% 
                        提升至 {{ conclusion.if_recall_new }}%（+{{ conclusion.if_recall_change }}%），
                        但误报率也从 {{ conclusion.if_fpr_old }}% 升至 {{ conclusion.if_fpr_new }}%；
                        One-Class SVM 召回率达 {{ conclusion.svm_recall }}%，
                        但 F1 分数从 {{ conclusion.svm_f1_old }} 降至 {{ conclusion.svm_f1_new }}。
                        无监督模型对异常更敏感，但需权衡误报代价。
                    </p>
                    <p>
                        <strong>3. 有监督模型鲁棒性：</strong>
                        剔除泄露特征后，随机森林准确率 {{ conclusion.rf_acc }}%、LightGBM 准确率 {{ conclusion.lgb_acc }}% 
                        保持稳定，XGBoost 准确率轻微波动（{{ conclusion.xgb_acc }}%），
                        三者 AUC 均保持 1.000、FPR 均为 0.00%。
                        证明集成模型不依赖单一强特征，鲁棒性极强，适合真实环境部署。
                    </p>
                    <p>
                        <strong>4. 特征工程成功：</strong>
                        新增的 {{ conclusion.new_features.length }} 类衍生特征
                        （<strong>{{ conclusion.new_features.join('、') }}</strong>）成功接替了被剔除特征的重要性，
                        其中LightGBM的特征集中度从55.94% 降至 <strong>21.51%</strong>，新增的衍生特征<strong>{{ conclusion.key_new_feature }}</strong> 
                        在 XGBoost 中重要性排名第二（{{ conclusion.key_feature_importance }}），
                        <strong>{{ conclusion.lgb_key_feature }}</strong> 
                        在 LightGBM 中成为首要特征（重要性 {{ conclusion.lgb_key_importance }}），
                        验证了特征工程的有效性。
                    </p>
                </n-space>
            </n-alert>
        </n-card>
    </div>
</template>

<script setup>
import { ref, reactive, nextTick, onMounted, onUnmounted, computed, h } from 'vue'
import { NCard, NGrid, NGi, NDataTable, NText, NTag, NStatistic, NAlert, NSpace, NIcon, NButton, useMessage, NSelect, NNumberAnimation, NRadioGroup, NRadioButton } from 'naive-ui'
import { DownloadOutline, DocumentTextOutline } from '@vicons/ionicons5'
import * as echarts from 'echarts'
import { Alova } from '@/utils/http/alova'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'


const prevStats = reactive({
    train: 0,
    test: 0
})

// 状态
const loading = ref(false)
const message = useMessage()
const chartDataType = ref('new')
const importanceDataType = ref('new')
const oldModelData = ref([])
const newModelData = ref([])
const oldRocData = ref({})
const newRocData = ref({})
const conclusion = reactive({
    leakage_feature: '',
    leakage_importance: '',
    lgb_leakage_importance_ratio: '',
    if_recall_old: 0,
    if_recall_new: 0,
    if_recall_change: 0,
    if_fpr_old: 0,
    if_fpr_new: 0,
    svm_recall: 0,
    svm_f1_old: 0,
    svm_f1_new: 0,
    xgb_acc: 0,
    rf_acc: 0, 
    lgb_acc: 0,
    supervised_best_acc: 0,
    supervised_models: [],
    new_features: [],
    key_new_feature: '',
    key_feature_importance: '',
    lgb_key_feature: '',
    lgb_key_importance: ''
})

// 当前模型数据
const modelData = ref()
const currentModels = computed(() => {
    return chartDataType.value === 'new' ? newModelData.value : oldModelData.value
})
const oldColumns = computed(() => getColumns(oldModelData.value))
const newColumns = computed(() => getColumns(newModelData.value))

async function onChartDataChange() {
    renderRocChart()
    await nextTick()
    renderConfusionMatrices()
}
const datasetInfo = reactive({
    name: 'UWF-ZeekDataSum25-2',
    train_samples: 0,
    test_samples: 0,
    anomaly_ratio: '0%'
})

const importanceModel = ref('rf')
const hasImportance = ref(true)

const importanceOptions = [
    { label: 'XGBoost', value: 'xgb' },
    { label: 'RandomForest', value: 'rf' },
    { label: 'LightGBM', value: 'lgb' }
]

// 图表引用
const rocChartRef = ref(null)
const importanceChartRef = ref(null)
const cmRefs = reactive({})

let rocChart = null
let importanceChart = null
const cmCharts = {}

// 设置混淆矩阵ref
const setCmRef = (key, el) => {
    if (el) cmRefs[key] = el
}
const modelColors = {
    'IF': '#F53F3F',
    'SVM': '#FF7D00',
    'XGB': '#722ED1',
    'RF': '#00C48C',
    'LGB': '#3370FF'
}
// 表格列
const getColumns = (dataList) => [
    { 
        title: '模型', key: 'name', width: 120,
        render: (row) => {
            return h('span', { style: { fontWeight: 500, color: modelColors[row.key] || '#333' } }, row.name)
        }
    },
    { title: '类型', key: 'type', width: 100 },
    { 
        title: '准确率', key: 'accuracy', width: 90, 
        render: (row) => {
            const max = Math.max(...dataList.map(m => m.accuracy))
            const isMax = row.accuracy === max
            return h('span', { 
                style: { 
                    fontWeight: isMax ? 700 : 400,
                    color: isMax ? '#00C48C' : '#1f2329'
                } 
            }, (row.accuracy*100).toFixed(2) + '%')
        }
    },
    { 
        title: '精确率', key: 'precision', width: 90, 
        render: (row) => {
            const max = Math.max(...dataList.map(m => m.precision))
            const isMax = row.precision === max
            return h('span', { 
                style: { 
                    fontWeight: isMax ? 700 : 400,
                    color: isMax ? '#00C48C' : '#1f2329'
                } 
            }, (row.precision*100).toFixed(2) + '%')
        }
    },
    { 
        title: '召回率', key: 'recall', width: 90, 
        render: (row) => {
            const max = Math.max(...dataList.map(m => m.recall))
            const isMax = row.recall === max
            return h('span', { 
                style: { 
                    fontWeight: isMax ? 700 : 400,
                    color: isMax ? '#00C48C' : '#1f2329'
                } 
            }, (row.recall*100).toFixed(2) + '%')
        }
    },
    { 
        title: 'F1分数', key: 'f1', width: 90, 
        render: (row) => {
            const max = Math.max(...dataList.map(m => m.f1))
            const isMax = row.f1 === max
            return h('span', { 
                style: { 
                    fontWeight: isMax ? 700 : 400,
                    color: isMax ? '#00C48C' : '#1f2329'
                } 
            }, row.f1.toFixed(4))
        }
    },
    { 
        title: 'AUC', key: 'auc', width: 90, 
        render: (row) => {
            const max = Math.max(...dataList.map(m => m.auc))
            const isMax = row.auc === max
            return h('span', { 
                style: { 
                    fontWeight: isMax ? 700 : 400,
                    color: isMax ? '#00C48C' : '#1f2329'
                } 
            }, row.auc.toFixed(4))
        }
    },
    { 
        title: '误报率', key: 'fpr', width: 90, 
        render: (row) => {
            const min = Math.min(...dataList.map(m => m.fpr))
            const isMin = row.fpr === min
            return h('span', { 
                style: { 
                    fontWeight: isMin ? 700 : 400,
                    color: isMin ? '#00C48C' : '#1f2329'
                } 
            }, (row.fpr*100).toFixed(2) + '%')
        }
    }
]


// 加载训练结果
async function loadTrainResults() {
    loading.value = true
    try {
        const res = await Alova.Get('/api/experiment/train/results/')
        if (res?.code === 200) {
            prevStats.train = datasetInfo.train_samples
            prevStats.test = datasetInfo.test_samples

            Object.assign(datasetInfo, res.data.dataset)

            oldModelData.value = res.data.old_models || []
            newModelData.value = res.data.new_models || []

            oldRocData.value = res.data.old_roc_data|| {}
            newRocData.value = res.data.new_roc_data || {}

            if (res.data.conclusion) {
                Object.assign(conclusion, res.data.conclusion)
            }

            // 默认模型
            modelData.value = newModelData.value 

            // 渲染ROC曲线
            renderRocChart()
            // 渲染混淆矩阵
            await nextTick()
            renderConfusionMatrices()
        }
    } catch (e) {
        console.error('加载训练结果失败:', e)
    } finally {
        loading.value = false
    }
}

// 加载特征重要性
async function loadFeatureImportance() {
    try {
        const res = await Alova.Get('/api/experiment/train/feature_importance/', {
            params: { 
                model: importanceModel.value,
                type: importanceDataType.value
            }
        })
        
        if (res?.code === 200) {
            hasImportance.value = true
            renderImportanceChart(res.data.features, res.data.importance)
        } else {
            hasImportance.value = false
        }
    } catch (e) {
        console.error('加载特征重要性失败:', e)
        hasImportance.value = false
    }
}

// 渲染ROC曲线
function renderRocChart() {
    if (!rocChartRef.value) return
    if (rocChart) { rocChart.dispose() }

    rocChart = echarts.init(rocChartRef.value)

    const models = chartDataType.value === 'new' ? newModelData.value : oldModelData.value
    const rocData = chartDataType.value === 'new' ? newRocData.value : oldRocData.value

    const colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']
    const modelKeys = ['IF', 'SVM', 'XGB', 'RF', 'LGB']
    const series = []
    const legendData = []
    models.forEach((m, i) => {
        const data = rocData[m.key]
        const modelKey = m.key
        const color = colors[i]

        let rocPoints = []
        rocPoints = data.fpr.map((fpr, idx) => [fpr, data.tpr[idx]])

        series.push({
            name: m.name,
            type: 'line',
            data: rocPoints,
            smooth: true,
            color: color,
            lineStyle: { width: 2.5 },
            symbol: 'none',
            emphasis: {
                focus: 'series',
                lineStyle: { width: 3 }
            }
        })
        legendData.push(m.name)
    })

    series.push({
        name: '随机猜测',
        type: 'line',
        data: [[0, 0], [1, 1]],
        color: '#999',
        lineStyle: { type: 'dashed', width: 1.5 },
        symbol: 'none'
    })
    legendData.push('随机猜测')

    rocChart.setOption({
        tooltip: { trigger: 'axis' },
        legend: { data: legendData, bottom: 0 },
        grid: { left: '3%', right: '4%', bottom: '22%', top: '10%', containLabel: false },
        xAxis: { name: '假阳性率 (FPR)', min: 0, max: 1 },
        yAxis: { name: '真阳性率 (TPR)', min: 0, max: 1 },
        series: series
    })
}

// 渲染特征重要性
function renderImportanceChart(features, importance) {
    if (!importanceChartRef.value) return
    importanceChart = echarts.init(importanceChartRef.value)
    const reversedFeatures = [...features].reverse()
    const reversedImportance = [...importance].reverse()

    importanceChart.setOption({
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: '20%', right: '5%', bottom: '10%', top: '5%' },
        xAxis: { type: 'value', name: '重要性' },
        yAxis: { type: 'category', data: reversedFeatures },
        series: [{
            type: 'bar',
            data: reversedImportance,
            itemStyle: { color: '#F53F3F' },
            label: { show: true, position: 'right' }
        }]
    })
}

// 渲染混淆矩阵
function renderConfusionMatrices() {
    const models = chartDataType.value === 'new' ? newModelData.value : oldModelData.value
    // 清空所有旧图表
    Object.values(cmCharts).forEach(c => c?.dispose())

    models.forEach(m => {
        const el = cmRefs[m.key]
        if (!el) return
        
        const chart = echarts.init(el)
        cmCharts[m.key] = chart
        
        const cm = m.cm || [[0, 0], [0, 0]]
        const maxVal = Math.max(cm[0][0], cm[0][1], cm[1][0], cm[1][1])
        
        chart.setOption({
            tooltip: { position: 'top' },
            xAxis: { data: ['预测正常', '预测异常'], position: 'top' },
            yAxis: { data: ['实际正常', '实际异常'], inverse: true },
            visualMap: {
                min: 0, max: maxVal || 100,
                calculable: true, orient: 'horizontal', left: 'center', bottom: 5,
                inRange: { color: ['#e6f7ff', '#1890ff', '#003eb3'] }
            },
            series: [{
                type: 'heatmap',
                data: [
                    [0, 0, cm[0][0]], [1, 0, cm[0][1]], 
                    [1, 1, cm[1][1]], [0, 1, cm[1][0]]],
                label: { show: true, fontSize: 14, fontWeight: 'bold' }
            }]
        })
    })
}

// 导出图表（PNG）
const exportCharts = async () => {
    message.loading('正在导出图表...')
    try {
        const element = document.querySelector('.train-container')
        const canvas = await html2canvas(element, { scale: 1.5, backgroundColor: '#ffffff' })
        const link = document.createElement('a')
        link.download = `模型训练评估_${new Date().toISOString().slice(0, 10)}.png`
        link.href = canvas.toDataURL()
        link.click()
        message.success('图表导出成功')
    } catch (e) {
        message.error('导出失败')
    }
}

// 生成分析报告（PDF）
const generateReport = async () => {
    message.loading('正在生成模型训练评估报告...')

    try {
        const element = document.querySelector('.train-container')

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
        
        pdf.save(`模型训练评估报告_${new Date().toISOString().slice(0, 10)}.pdf`)
        message.success('评估报告生成成功')
        
    } catch (e) {
        message.error('评估报告生成失败')
    }
}


// 窗口大小变化
function handleResize() {
    rocChart?.resize()
    importanceChart?.resize()
    Object.values(cmCharts).forEach(c => c?.resize())
}

onMounted(() => {
    loadTrainResults()
    loadFeatureImportance()
    window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
    rocChart?.dispose()
    importanceChart?.dispose()
    Object.values(cmCharts).forEach(c => c?.dispose())
    window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.train-container {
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

.card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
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

.cm-title {
    text-align: center;
    margin-top: 8px;
    font-weight: 500;
}

.no-data-tip {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 320px;
    color: #999;
    font-size: 14px;
}
</style>