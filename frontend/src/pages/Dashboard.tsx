import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { MessageSquare, FileText, RefreshCw, DollarSign, CheckCircle, XCircle, AlertCircle } from 'lucide-react'
import client from '../api/client'

function StatCard({ icon: Icon, label, value, sub }: { icon: React.ElementType; label: string; value: string | number; sub?: string }) {
  return (
    <div className="bg-sidebar rounded-xl border border-white/10 p-4">
      <div className="flex items-center gap-2 text-white/50 text-sm mb-2">
        <Icon size={14} />
        {label}
      </div>
      <div className="text-2xl font-bold text-white">{value}</div>
      {sub && <div className="text-xs text-white/30 mt-1">{sub}</div>}
    </div>
  )
}

function HealthDot({ status }: { status: string }) {
  if (status === 'ok') return <CheckCircle size={14} className="text-green-400" />
  if (status?.startsWith('error')) return <XCircle size={14} className="text-red-400" />
  return <AlertCircle size={14} className="text-yellow-400" />
}

export default function Dashboard() {
  const { data: stats } = useQuery({
    queryKey: ['stats'],
    queryFn: () => client.get('/api/admin/stats').then((r) => r.data),
    refetchInterval: 30000,
  })

  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: () => client.get('/health').then((r) => r.data),
    refetchInterval: 15000,
  })

  const { data: runs } = useQuery({
    queryKey: ['recent-runs'],
    queryFn: () => client.get('/api/ingest/runs?page=1&page_size=5').then((r) => r.data),
    refetchInterval: 30000,
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Dashboard</h1>
        <p className="text-white/40 text-sm mt-1">Investment research overview</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={MessageSquare} label="Queries today" value={stats?.queries_today ?? '—'} />
        <StatCard icon={MessageSquare} label="Total queries" value={stats?.queries_total ?? '—'} />
        <StatCard icon={FileText} label="Documents" value={stats?.documents_total ?? '—'} />
        <StatCard
          icon={DollarSign}
          label="Cost estimate"
          value={`$${stats?.cost_estimate_usd?.toFixed(4) ?? '0.0000'}`}
          sub="cloud API only"
        />
      </div>

      {/* Health */}
      <div className="bg-sidebar rounded-xl border border-white/10 p-4">
        <h2 className="text-sm font-semibold text-white/70 mb-3">System Health</h2>
        <div className="flex flex-wrap gap-6">
          {health && (
            <>
              <div className="flex items-center gap-2 text-sm">
                <HealthDot status={health.db} />
                <span className="text-white/60">PostgreSQL</span>
              </div>
              <div className="flex items-center gap-2 text-sm">
                <HealthDot status={health.ollama} />
                <span className="text-white/60">Ollama</span>
              </div>
              <div className="flex items-center gap-2 text-sm">
                <HealthDot status={health.chroma} />
                <span className="text-white/60">ChromaDB</span>
              </div>
            </>
          )}
        </div>
      </div>

      {/* Recent runs */}
      <div className="bg-sidebar rounded-xl border border-white/10 p-4">
        <h2 className="text-sm font-semibold text-white/70 mb-3">Recent Ingestion Runs</h2>
        {runs?.length === 0 && <p className="text-white/30 text-sm">No runs yet.</p>}
        <div className="space-y-2">
          {runs?.map((run: any) => (
            <div key={run.id} className="flex items-center justify-between text-sm py-1 border-b border-white/5">
              <span className="text-white/60 uppercase text-xs tracking-wide">{run.source_type}</span>
              <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                run.status === 'success' ? 'bg-green-500/10 text-green-400' :
                run.status === 'failed' ? 'bg-red-500/10 text-red-400' :
                'bg-yellow-500/10 text-yellow-400'
              }`}>
                {run.status}
              </span>
              <span className="text-white/40">{run.items_ingested} items</span>
              <span className="text-white/30 text-xs">
                {run.started_at ? new Date(run.started_at).toLocaleString() : ''}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
