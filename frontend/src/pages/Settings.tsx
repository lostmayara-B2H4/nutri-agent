import React, { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useAuth } from '../contexts/AuthContext'
import client from '../api/client'
import clsx from 'clsx'

const TABS = ['Profile', 'Team'] as const
type Tab = typeof TABS[number]

function InputField({ label, ...props }: { label: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div>
      <label className="block text-sm text-white/60 mb-1">{label}</label>
      <input
        {...props}
        className={clsx(
          'w-full bg-bg border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-accent',
          props.className
        )}
      />
    </div>
  )
}

function ProfileTab() {
  const { user } = useAuth()
  const [fullName, setFullName] = useState(user?.full_name || '')
  const [saved, setSaved] = useState(false)

  return (
    <div className="space-y-4 max-w-md">
      <InputField label="Email" value={user?.email || ''} disabled />
      <InputField label="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
      <InputField label="Role" value={user?.role || ''} disabled />
      <button
        className="bg-accent text-bg font-semibold px-4 py-2 rounded-lg text-sm hover:bg-accent/90"
        onClick={() => setSaved(true)}
      >
        Save changes
      </button>
      {saved && <p className="text-green-400 text-sm">Saved (profile update API coming soon)</p>}
    </div>
  )
}

function TeamTab() {
  const { user } = useAuth()
  const queryClient = useQueryClient()

  const { data: users, isLoading } = useQuery({
    queryKey: ['admin-users'],
    queryFn: () => client.get('/api/admin/users').then((r) => r.data),
    enabled: user?.role === 'admin',
  })

  const patchMut = useMutation({
    mutationFn: ({ id, data }: { id: string; data: any }) =>
      client.patch(`/api/admin/users/${id}`, data).then((r) => r.data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin-users'] }),
  })

  if (user?.role !== 'admin') {
    return <p className="text-white/40 text-sm">Admin access required.</p>
  }

  if (isLoading) return <p className="text-white/40 text-sm">Loading…</p>

  return (
    <div className="space-y-4">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-white/30 text-xs">
            <th className="text-left py-2">Email</th>
            <th className="text-left py-2">Name</th>
            <th className="text-left py-2">Role</th>
            <th className="text-left py-2">Active</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/5">
          {users?.map((u: any) => (
            <tr key={u.id}>
              <td className="py-2 text-white/70">{u.email}</td>
              <td className="py-2 text-white/60">{u.full_name}</td>
              <td className="py-2">
                <select
                  value={u.role}
                  onChange={(e) => patchMut.mutate({ id: u.id, data: { role: e.target.value } })}
                  className="bg-bg border border-white/10 rounded px-2 py-0.5 text-white text-xs"
                >
                  <option value="admin">admin</option>
                  <option value="analyst">analyst</option>
                  <option value="viewer">viewer</option>
                </select>
              </td>
              <td className="py-2">
                <button
                  onClick={() => patchMut.mutate({ id: u.id, data: { is_active: !u.is_active } })}
                  className={clsx(
                    'px-2 py-0.5 rounded text-xs',
                    u.is_active ? 'bg-green-500/10 text-green-400' : 'bg-red-500/10 text-red-400'
                  )}
                >
                  {u.is_active ? 'Active' : 'Inactive'}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function Settings() {
  const [activeTab, setActiveTab] = useState<Tab>('Profile')

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Settings</h1>
        <p className="text-white/40 text-sm mt-1">Manage your account and team</p>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-white/10">
        {TABS.map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={clsx(
              'px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors',
              activeTab === tab
                ? 'border-accent text-accent'
                : 'border-transparent text-white/40 hover:text-white'
            )}
          >
            {tab}
          </button>
        ))}
      </div>

      <div>
        {activeTab === 'Profile' && <ProfileTab />}
        {activeTab === 'Team' && <TeamTab />}
      </div>
    </div>
  )
}
