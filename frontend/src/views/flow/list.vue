<template>
    <n-card :bordered="false">
        <!-- 筛选流量状态 -->
        <n-space vertical size="medium" style="margin-bottom: 16px">
            <!-- 模型选择、异常状态筛选 -->
            <n-space align="center">
                <n-select 
                    v-model:value="currentModel" 
                    placeholder="选择检测模型" 
                    style="width: 200px"
                    :options="modelOptions"
                />
                <n-select 
                    v-model:value="filterAnomaly" 
                    placeholder="异常状态" 
                    style="width: 120px"
                    :options="anomalyOptions"
                    clearable
                    @update:value="handleFilterChange"
                />
                <n-button @click="handleResetFilter">重置筛选</n-button>
            </n-space>
            <!-- IP筛选 -->
            <n-space>
                <n-input 
                    v-model:value="filterSrcIP" 
                    placeholder="源IP" 
                    style="width: 150px"
                    clearable
                    @keydown.enter="handleFilterChange"
                />
                <n-input 
                    v-model:value="filterDestIP" 
                    placeholder="目的IP" 
                    style="width: 150px"
                    clearable
                    @keydown.enter="handleFilterChange"
                />
                <n-button type="primary" @click="handleFilterChange">搜索</n-button>
            </n-space>
        </n-space>

        <!-- 流量数据表格 -->
        <n-data-table 
            :columns="columns" 
            :data="tableData" 
            :row-key="rowKey" 
            :loading="loading" 
            bordered 
            single-line
            :pagination="paginationConfig" 
            :row-class-name="rowClassName"
            remote
            :sorter="currentSorter"
            @update:sorter="handleSorterChange"
        />
    </n-card>
</template>

<script setup>
import { ref, reactive, onMounted, watch, computed, h } from 'vue';
import { NTag, NSelect, NInput, NButton, NSpace } from 'naive-ui'
import { Alova } from '@/utils/http/alova';

const rowKey = (row) => row.id;

const currentModel = ref('rf')
const loading = ref(false);
const tableData = ref([]);

// 筛选状态
const filterAnomaly = ref('all');
const filterSrcIP = ref('');
const filterDestIP = ref('');

const anomalyOptions = [
    { label: '全部', value: 'all' },
    { label: '异常', value: 'true' },
    { label: '正常', value: 'false' }
]

// 筛选变化
const handleFilterChange = () => {
    currentPage.value = 1;
    fetchData();
}

// 重置筛选
const handleResetFilter = () => {
    currentModel.value = 'rf';
    filterAnomaly.value = 'all';
    filterSrcIP.value = '';
    filterDestIP.value = '';
    currentSorter.value = null;
    currentPage.value = 1;
    fetchData();
}

const rowClassName = (row) => {
    return row.is_anomaly ? 'anomaly-row' : ''
}

const sortFieldMap = {
    'time': 'simulated_at',
    'src_ip': 'src_ip',
    'dest_ip': 'dest_ip',
    'dest_port': 'dest_port',
    'duration': 'duration',
    'orig_bytes': 'orig_bytes',
    'resp_bytes': 'resp_bytes',
    'score': 'score'
}

// 排序状态
const currentSorter = ref(null);

// 分页状态
const currentPage = ref(1);
const pageSize = ref(10);
const totalItems = ref(0);

const paginationConfig = reactive({
    page: currentPage.value,
    pageSize: pageSize.value,
    itemCount: totalItems.value,
    showSizePicker: true,
    pageSizes: [10, 20, 50, 100],
    showQuickJumper: true,

    onChange: (page) => {
        currentPage.value = page;
        fetchData();
    },

    onUpdatePageSize: (size) => {
        pageSize.value = size;
        currentPage.value = 1;
        fetchData();
    },
});

// 下拉选项
const modelOptions = [
    { label: '模型1-孤立森林', value: 'if' },
    { label: '模型2-One-Class SVM', value: 'svm' },
    { label: '模型3-XGBoost', value: 'xgb' },
    { label: '模型4-随机森林', value: 'rf' },
    { label: '模型5-LightGBM', value: 'lgb' }
]

const modelNameMap = {
    'if': '孤立森林',
    'svm': 'OC-SVM',
    'xgb': 'XGBoost',
    'rf': '随机森林',
    'lgb': 'LightGBM'
}

// 排序变化
const handleSorterChange = (newSorter) => {
    if (newSorter && newSorter.order) {
        currentSorter.value = newSorter;
    } else {
        currentSorter.value = null;
    }
    currentPage.value = 1;
    fetchData();
}

// 表格列配置
const columns = [
    { 
        title: '序号', key: 'index', width: 80,
        render: (_, index) => {
            // 全局序号：(当前页-1) * 每页数量 + 当前行索引 + 1
            return (currentPage.value - 1) * pageSize.value + index + 1
        }
    },
    { title: '时间', key: 'time', width: 170, render: (row) => row.time || '-', sorter: true},
    { title: '源IP', key: 'src_ip', width: 120, sorter: true },
    { title: '目的IP', key: 'dest_ip', width: 120, sorter: true },
    { title: '端口', key: 'dest_port', width: 80, sorter: true },
    { title: '协议', key: 'proto', width: 60 },
    { title: '服务', key: 'service', width: 90 },
    { title: '时长', key: 'duration', width: 80, 
        render: (row) => {
            if (row.duration === null || row.duration === undefined) return '-'
            if (row.duration < 0.01) return '<0.01s'
            return row.duration.toFixed(2) + 's'
        }, 
        sorter: true
    },
    { 
        title: '上传字节', key: 'orig_bytes', width: 100,
        render: (row) => formatBytes(row.orig_bytes),
        sorter: true
    },
    { 
        title: '下载字节', key: 'resp_bytes', width: 100,
        render: (row) => formatBytes(row.resp_bytes),
        sorter: true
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
        width: 100,
        sorter: true,
        render: (row) => typeof row.score === 'number' ? row.score.toFixed(4) : '-'
    },
    {
        title: '检测模型',
        key: 'model',
        width: 95,
        render: (row) => modelNameMap[row.model] || row.model
    }
]

// 格式化字节
const formatBytes = (bytes) => {
    if (bytes == null) return '-'  // == null 同时匹配 null 和 undefined
    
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


// 流量数据列表
async function fetchData() {
    loading.value = true;
    try {
        const params = {
            model: currentModel.value,
            page: currentPage.value,
            page_size: pageSize.value,
        } 

        // 添加筛选参数
        if (filterAnomaly.value !== 'all' && filterAnomaly.value !== undefined) {
            params.is_anomaly = filterAnomaly.value;
        }
        if (filterSrcIP.value) {
            params.src_ip = filterSrcIP.value;
        }
        if (filterDestIP.value) {
            params.dest_ip = filterDestIP.value;
        }

        // 排序
        if (currentSorter.value && currentSorter.value.order) {
            const columnKey = currentSorter.value.columnKey;
            const backendField = sortFieldMap[columnKey] || columnKey;
            const order = currentSorter.value.order === 'ascend' ? '' : '-';
            params.ordering = `${order}${backendField}`;
        } else {
            params.ordering = '-simulated_at'
        }

        const res = await Alova.Get('/api/detection/flow/', { params });

        if (res && res.code === 200 && res.data) {
            tableData.value = res.data.data || [];
            totalItems.value = res.data.count || 0;
          
            paginationConfig.page = currentPage.value;
            paginationConfig.pageSize = pageSize.value;
            paginationConfig.itemCount = totalItems.value;
        } else {
            tableData.value = [];
            totalItems.value = 0;
        }
    } catch (error) {
        tableData.value = [];
        totalItems.value = 0;
    } finally {
        loading.value = false;
    }
}

// 监听模型变化，自动刷新数据
watch(currentModel, (newValue, oldValue) => {
    currentPage.value = 1; // 重置到第一页
    fetchData();
});


onMounted(() => {
    fetchData();
});


</script>

<style scoped>
:deep(.anomaly-row) {
    background-color: #fff2f2 !important;
}
:deep(.anomaly-row td) {
    color: #ea1818 !important;
    font-weight: 500;
}

</style>