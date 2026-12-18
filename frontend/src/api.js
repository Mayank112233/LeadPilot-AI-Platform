import {useEffect, useState} from 'react'

export const demoAccessStorageKey = 'leadpilot-demo-access'

export async function api(path, body) {
  const base = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
  const headers = {}
  const accessKey = sessionStorage.getItem(demoAccessStorageKey)
  if (accessKey && path !== '/health') headers.Authorization = 'Bearer ' + accessKey
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const response = await fetch(base.replace(/\/+$/, '') + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(Array.isArray(data.detail) ? data.detail.map(x=>x.msg).join(' · ') : data.detail || 'Request failed')
  return data
}

export function useData(path) {
  const [state, set] = useState({})
  const [revision, refresh] = useState(0)
  useEffect(() => {
    let active = true
    set({loading:true})
    api(path).then(data => {if(active) set({data})}, error => {if(active) set({error:error.message})})
    return () => {active = false}
  }, [path, revision])
  return {...state, refresh:()=>refresh(x=>x+1)}
}
