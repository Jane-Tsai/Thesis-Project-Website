import { createAlova } from 'alova';
import VueHook from 'alova/vue';
import adapterFetch from 'alova/fetch';
import { isString, method } from 'lodash-es';
import { useUser } from '@/store/modules/user';
import { storage } from '@/utils/Storage';
import { useGlobSetting, useLocalSetting } from '@/hooks/setting';
import { PageEnum } from '@/enums/pageEnum';
import { ResultEnum } from '@/enums/httpEnum';
import { isUrl } from '@/utils';

const { apiUrl, urlPrefix } = useGlobSetting();

export const Alova = createAlova({
    baseURL: apiUrl,
    statesHook: VueHook,
   
    // 关闭全局请求缓存
    cacheFor: null,
    cacheLogger: false,  // 不显示 HitCache 日志
    requestAdapter: adapterFetch(),
    
    // 全局缓存配置
    // cacheFor: {
    //   POST: {
    //     mode: 'memory',
    //     expire: 60 * 10 * 1000
    //   },
    //   GET: {
    //     mode: 'memory',
    //     expire: 60 * 10 * 1000
    //   },
    //   HEAD: 60 * 10 * 1000 // 统一设置HEAD请求的缓存模式
    // },

    // 在开发环境开启缓存命中日志
    // cacheLogger: process.env.NODE_ENV === 'development',
    
    
    beforeRequest(method) {
        const userStore = useUser();
        const token = userStore.getToken;
        if (method.url === '/api/login') {
            return;
        }

        // 添加 token 到请求头
        if (!method.meta?.ignoreToken && token) {
            // method.config.headers['token'] = token;
            method.config.headers['Authorization'] = `token ${token}`;
        }

        // 处理 api 请求前缀
        const isUrlStr = isUrl(method.url as string);
        if (!isUrlStr && urlPrefix) {
            method.url = `${urlPrefix}${method.url}`;
        }

        if (!isUrlStr && apiUrl && isString(apiUrl)) {
            method.url = `${apiUrl}${method.url}`;
        }
    },

    responded: {
        onSuccess: async (response, method) => {
            if (response.status === 401) {
                // @ts-ignore
                // const Modal = window.$dialog;
                const LoginPath = PageEnum.BASE_LOGIN;
                handleTokenExpired(null, LoginPath);
                throw new Error('登录已过期');
            }

            const res = (await response.json()) || response.body;

            // 是否返回原生响应头 比如：需要获取响应头时使用该属性
            if (method.meta?.isReturnNativeResponse) {
                return res;
            }

            // 请根据自身情况修改数据结构
            const { code, message, data } = res;
            // 不进行任何处理，直接返回
            // 用于需要直接获取 code、result、 message 这些信息时开启
            if (method.meta?.isTransformResponse === false) {
                return res.data;
            }

            // @ts-ignore
            const Message = window.$message;
            // @ts-ignore
            const Modal = window.$dialog;
            const LoginPath = PageEnum.BASE_LOGIN;

            if (ResultEnum.SUCCESS === code) {
                return res;
            }
            // 业务层的token过期，需要登录
            if (code === 912) {
                handleTokenExpired(Modal, LoginPath);
            } else {
                // 可按需处理错误 一般情况下不是 912 错误，不一定需要弹出 message
                Message?.error(message);
                throw new Error(message);
            }
        },
        
        // 错误处理
        onError: (err, method) => {
            let status = err.status || err.response?.status;
            
            // 处理 401 错误
            if (status === 401) {
                const LoginPath = PageEnum.BASE_LOGIN;
                handleTokenExpired(null, LoginPath);
                return; // 直接返回，不再抛出错误
            }
            
            throw err;
        },
    },
});

// token 过期处理函数
function handleTokenExpired(Modal: any, LoginPath: string) {
    if (window._isRedirecting) return
    window._isRedirecting = true;

    const shouldRedirect = confirm('登录身份已失效，请重新登录！');

    if (shouldRedirect) {
        storage.clear();
        const userStore = useUser();
        userStore.logout?.();  
        window.location.href = LoginPath;
    };
}

// 添加类型声明
declare global {
    interface Window {
      _isRedirecting: boolean;
    }
}

// 项目，多个不同 api 地址，可导出多个实例
// export const AlovaTwo = createAlova({
//   baseURL: 'http://localhost:9001',
// });
