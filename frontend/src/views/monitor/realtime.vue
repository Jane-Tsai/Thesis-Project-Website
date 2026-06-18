<template>
    <div class="monitor-container">
        <!-- 顶部：仪表盘 -->
        <n-grid :cols="4" x-gap="16" y-gap="16">
            <n-gi>
                <n-card hoverable class="stat-card total">
                <div class="label">总流量数</div>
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
                <n-card hoverable class="stat-card normal">
                <div class="label">正常流量</div>
                <div class="value">
                    <n-number-animation
                        :from="prevStats.normal"
                        :to="stats.normal"
                        :duration="600"
                        :active="true"
                        :precision="0"
                        show-separator
                    />
                </div>
                </n-card>
            </n-gi>

            <n-gi>
                <n-card hoverable class="stat-card anomaly">
                <div class="label">异常流量</div>
                <div class="value">
                    <n-number-animation
                        :from="prevStats.anomaly"
                        :to="stats.anomaly"
                        :duration="600"
                        :active="true"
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

        <!-- 实时流量表格 -->
        <n-card class="table-card" style="margin-top: 20px">
            <div style="margin-bottom: 12px; font-size: 16px; font-weight: 500">
                📡 实时流量列表
                <n-text type="success" style="margin-left: 10px; font-size: 13px">
                自动刷新 · 2秒/次
                </n-text>
            </div>

            <n-data-table
                :columns="columns"
                :data="flowList"
                :pagination="false"
                :row-class-name="rowClassName"
                bordered
                single-line
                empty-text="暂无流量数据"
            />
        </n-card>
    </div>
</template>
  
<script setup>
import { ref, reactive, onMounted, onUnmounted, h } from 'vue'
import { NCard, NGrid, NGi, NDataTable, NText, NTag, NSelect, NNumberAnimation  } from 'naive-ui'
import { Alova } from '@/utils/http/alova'


// 统计数据
const stats = reactive({
    total: 0,
    normal: 0,
    anomaly: 0
})

// 上次历史数据
const prevStats = reactive({
    total: 0,
    normal: 0,
    anomaly: 0
})

// 流量列表
const flowList = ref([])
const currentModel = ref('rf')
const modelOptions = [
    { label: '模型1-孤立森林', value: 'if' },
    { label: '模型2-One-Class SVM', value: 'svm' },
    { label: '模型3-XGBoost', value: 'xgb' },
    { label: '模型4-随机森林', value: 'rf' },
    { label: '模型5-LightGBM', value: 'lgb' }
]


// 模型切换
const handleModelChange = () => {
    prevStats.total = stats.total
    prevStats.normal = stats.normal
    prevStats.anomaly = stats.anomaly

    loadStats()
    loadFlows()
}

// 表格列
const columns = [
    { title: '时间', key: 'time', width: 170, render: (row) => row.time || '-'},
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
        key: 'compare',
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
    return row.is_anomaly ? 'anomaly-row' : ''
}

// 加载统计
async function loadStats() {
    try {
        const res = await Alova.Get('/api/monitor/dashboard/', {
            params: { model: currentModel.value }
        })
        
        if (res && res.code === 200){
            prevStats.total = stats.total
            prevStats.normal = stats.normal
            prevStats.anomaly = stats.anomaly
            // 更新值
            stats.total = res.data.total || 0
            stats.normal = res.data.normal || 0
            stats.anomaly = res.data.anomaly || 0
        }
    } catch (e) {
        if (e.message === '登录已过期') {
            return
        }
    }
}

// 加载流量
async function loadFlows() {
    try {
        const res = await Alova.Get('/api/monitor/realtime/flows/', {
            params: { model: currentModel.value }
        })

        if (res && res.code === 200) {
            flowList.value = res.data || []
        }
    } catch (e) {
        if (e.message === '登录已过期') {
            return
        }
    }
}

// 自动刷新
let timer = null
onMounted(() => {
    loadStats()
    loadFlows()
    timer = setInterval(() => {
        loadStats()
        loadFlows()
    }, 2000)
})

onUnmounted(() => { 
    if (timer) clearInterval(timer) 
})
</script>

<style scoped>
.monitor-container {
    padding: 10px;
}

.stat-card {
    padding: 22px 24px;
    border-radius: 10px;
}

.stat-card.total {
    border-top: 4px solid #3370ff;
}
.stat-card.normal {
    border-top: 4px solid #00c48c;
}
.stat-card.anomaly {
    border-top: 4px solid #f53f3f;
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
    font-size: 26px;
    font-weight: 600;
    color: #1f2329;
}

.table-card {
    border-radius: 10px;
}

:deep(.anomaly-row) {
    background-color: #fff2f2 !important;
}
:deep(.anomaly-row td) {
    color: #ea1818 !important;
    font-weight: 500;
}
</style>