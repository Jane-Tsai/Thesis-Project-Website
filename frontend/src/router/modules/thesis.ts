import { RouteRecordRaw } from 'vue-router';
import { Layout } from '@/router/constant';
import { BarChartOutlined, WarningOutlined, MonitorOutlined, ExperimentOutlined } from '@vicons/antd';
import { renderIcon } from '@/utils/index';


const routes: Array<RouteRecordRaw> = [
    // 1.实时流量监控
    {
        path: '/monitor',
        name: 'Monitor',
        redirect: '/monitor/realtime',
        component: Layout,
        meta: {
            title: '实时流量监控',
            icon: renderIcon(MonitorOutlined),
            sort: 1,
        },
        children: [
            {
                path: 'realtime',
                name: 'monitor_realtime',
                meta: { title: '实时流量面板' },
                component: () => import('@/views/monitor/realtime.vue'),
            },
            {
                path: 'alarm',
                name: 'monitor_alarm',
                meta: { title: '实时告警中心' },
                component: () => import('@/views/monitor/alarm.vue'),
            },
        ],
    },
    // 2.流量行为分析
    {
        path: '/flow',
        name: 'Flow',
        redirect: '/flow/list',
        component: Layout,
        meta: {
            title: '流量行为分析',
            icon: renderIcon(BarChartOutlined),
            sort: 2,
        },
        children: [
            {
                path: 'list',
                name: 'flow_list',
                meta: {
                    title: '流量记录列表',
                },
                component: () => import('@/views/flow/list.vue'),
            },
            {
                path: 'chart',
                name: 'flow_chart',
                meta: {
                    title: '流量统计图表',
                },
                component: () => import('@/views/flow/chart.vue'),
            },
        ],
    },
    // 3.威胁检测中心
    {
        path: '/threat',
        name: 'Threat',
        component: Layout,
        redirect: '/threat/list',
        meta: {
            title: '威胁评估与告警',
            icon: renderIcon(WarningOutlined),
            sort: 3,
        },
        children: [
            {
                path: 'list',
                name: 'threat_list',
                meta: {
                    title: '威胁告警列表',
                },
                component: () => import('@/views/threat/list.vue'),
            },
            {
                path: 'stat',
                name: 'threat_stat',
                meta: {
                    title: '威胁统计分析',
                },
                component: () => import('@/views/threat/stat.vue'),
            },
        ]
    },
    
    // 4.实验管理模块
    {
        path: '/experiment',
        name: 'Experiment',
        component: Layout,
        redirect: '/experiment/train',
        meta: {
            title: '实验管理',
            icon: renderIcon(ExperimentOutlined),
            sort: 4,
        },
        children: [
            {
                path: 'train',
                name: 'experiment_train',
                meta: { title: '模型训练与评估' },
                component: () => import('@/views/experiment/train.vue'),
            },
            {
                path: 'evaluate',
                name: 'experiment_generalization',
                meta: { title: '跨数据集泛化分析' },
                component: () => import('@/views/experiment/generalization.vue'),
            },
        ],
    },
]


export default routes;
