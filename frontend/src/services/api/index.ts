import { mockApi } from '../mock/mockApi'
import { httpApi } from './httpApi'
import { USE_MOCK_API } from './client'
import type { Api } from './types'
export const api: Api = USE_MOCK_API ? mockApi : httpApi
export type { Api } from './types'
