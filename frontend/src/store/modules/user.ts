import { defineStore } from 'pinia';
import { store } from '@/store';
import { ACCESS_TOKEN, CURRENT_USER, IS_SCREENLOCKED } from '@/store/mutation-types';
import { ResultEnum } from '@/enums/httpEnum';

import { getUserInfo as getUserInfoApi, login } from '@/api/system/user';
import { storage } from '@/utils/Storage';
import { realpath } from 'fs';

export type UserInfoType = {
  // TODO: add your own data
  username: string;
  email: string;
};

export interface IUserState {
  token: string;
  username: string;
  welcome: string;
  avatar: string;
  permissions: any[];
  info: UserInfoType;
}

export const useUserStore = defineStore({
  id: 'app-user',
  state: (): IUserState => ({
    token: storage.get(ACCESS_TOKEN, ''),
    username: '',
    welcome: '',
    avatar: '',
    permissions: [],
    info: storage.get(CURRENT_USER, {}),
  }),
  getters: {
    getToken(): string {
      return this.token;
    },
    getAvatar(): string {
      return this.avatar;
    },
    getNickname(): string {
      return this.username;
    },
    getPermissions(): [any][] {
      return this.permissions;
    },
    getUserInfo(): UserInfoType {
      return this.info;
    },
  },
  actions: {
    setToken(token: string) {
      this.token = token;
    },
    setAvatar(avatar: string) {
      this.avatar = avatar;
    },
    setPermissions(permissions) {
      this.permissions = permissions;
    },
    setUserInfo(info: UserInfoType) {
      this.info = info;
    },
    // 登录
    async login(params: any) {
      const response = await login(params);
      // django JWT 返回格式 { access: "xxx", refresh: "xxx" }
      const token = response.access;

      if (token) {
        const ex = 7 * 24 * 60 * 60;
        storage.set(ACCESS_TOKEN, token, ex);
        // 临时用户信息
        const userInfo = {
          username: params.username,
          email: params.username + '@test.com',
        };

        storage.set(CURRENT_USER, userInfo, ex);
        storage.set(IS_SCREENLOCKED, false);
        this.setToken(token);
        this.setUserInfo(userInfo);

        return {
          code: ResultEnum.SUCCESS,
          message: '登录成功',
        };
      }
      // return response;
      return {
        code: ResultEnum.ERROR,
        message: '登录失败',
      };
    },

    // 获取用户信息
    async getInfo() {
      try {
        const data = await getUserInfoApi();

        const realUserInfo = storage.get(CURRENT_USER, {});
        const result = {
          username: realUserInfo.username,
          email: realUserInfo.email || '',
          avatar: '',
          permissions: ['dashboard', 'form'], // 菜单权限
        };

        const permissionsList = result.permissions || [];
        this.setPermissions(permissionsList);
        this.setUserInfo(result);
        this.setAvatar(result.avatar);
        return result;
      } catch (e) {
        return {};
      }
    },
    // async getInfo() {
    //   const data = await getUserInfoApi();
    //   const { result } = data;
    //   if (result.permissions && result.permissions.length) {
    //     const permissionsList = result.permissions;
    //     this.setPermissions(permissionsList);
    //     this.setUserInfo(result);
    //   } else {
    //     throw new Error('getInfo: permissionsList must be a non-null array !');
    //   }
    //   this.setAvatar(result.avatar);
    //   return result;
    // },

    // 登出
    async logout() {
      this.setPermissions([]);
      this.setUserInfo({ username: '', email: '' });
      storage.remove(ACCESS_TOKEN);
      storage.remove(CURRENT_USER);
    },
  },
});

// Need to be used outside the setup
export function useUser() {
  return useUserStore(store);
}
