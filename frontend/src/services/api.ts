import axios from 'axios'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
export const USE_MOCK = (import.meta.env.VITE_USE_MOCK ?? 'false') !== 'false'

export const api = axios.create({ baseURL: API_BASE_URL, timeout: 15000 })
