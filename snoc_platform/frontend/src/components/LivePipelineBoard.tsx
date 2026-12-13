import { useState, useEffect, useRef } from 'react';
import { 
  Mail, CheckCircle, AlertCircle, Clock, AlertTriangle, 
  ChevronLeft, ChevronRight, MoreHorizontal, ExternalLink,
  Filter, Search, RefreshCw, Eye, Bell, Trash2
} from 'lucide-react';
import { eventBus, RT_EVENTS } from '../lib/eventBus';
import type { WorkflowStage, OperationLog } from '../types';
import { dashboardApi } from '../api/dashboard';

// The seven pipeline stages (kanban columns) with their icons and colors
const STAGES = [
  { id: 'received', label: 'Received', icon: Mail, color: 'var(--chart-5)' },
  { id: 'whitelist', label: 'Whitelist', icon: CheckCircle, color: 'var(--chart-2)' },
  { id: 'extraction', label: 'Extraction', icon: Clock, color: 'var(--chart-5)' },
  { id: 'validation', label: 'Validation', icon: AlertCircle, color: 'var(--chart-2)' },
  { id: 'business_api', label: 'Business API', icon: AlertCircle, color: 'var(--chart-5)' },
  { id: 'completed', label: 'Completed', icon: CheckCircle, color: 'var(--chart-3)' },
  { id: 'failed', label: 'Failed', icon: AlertTriangle, color: 'var(--chart-1)' },
];

interface EmailCard {
  id: string;
  emailId: string;
  subject: string;
  from: string;
  receivedAt: string;
  currentStage: string;
  stageHistory: { stage: string; timestamp: string; status: 'pending' | 'completed' | 'failed'; details?: string }[];
  posCode?: string;
  priority: 'high' | 'normal' | 'low';
}

// Stage ids in pipeline order (used for progress and "next stage" logic)
const STAGE_ORDER = STAGES.map(s => s.id);

export function LivePipelineBoard() {
  const [emails, setEmails] = useState<EmailCard[]>([]);
  const [filterStage, setFilterStage] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [selectedEmail, setSelectedEmail] = useState<EmailCard | null>(null);
  const columnsRef = useRef<HTMLDivElement[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Load initial data
  const loadEmails = async () => {
    try {
      setError(null);
      const data = await dashboardApi.getRecentActivity();
      // Transform operation logs into email cards with stage history
      const transformed = data.map((op, i) => ({
        id: op.id,
        emailId: `email-${op.id.slice(0, 8)}`,
        subject: op.details?.subject || `${op.operation_type} ${op.id.slice(0, 8)}`,
        from: op.details?.from || op.performed_by || 'Unknown',
        receivedAt: op.created_at,
        currentStage: mapStatusToStage(op.status, op.operation_type),
        stageHistory: generateStageHistory(op),
        posCode: op.details?.pos_code,
        priority: getPriority(op.status, op.operation_type),
      }));
      setEmails(transformed);
    } catch (error) {
      console.error('Failed to load emails:', error);
      setError('Failed to load pipeline data');
    } finally {
      setLoading(false);
    }
  };

  const mapStatusToStage = (status: string, operationType: string): string => {
    // Map operation types to pipeline stages
    const typeMap: Record<string, string> = {
      'vpn_create': 'business_api',
      'unlock': 'completed',
      'lock': 'failed',
      'password_reset': 'validation',
      'otp_update': 'validation',
      'escalation': 'validation',
    };
    
    // If operation type maps to a stage, use that
    if (typeMap[operationType]) return typeMap[operationType];
    
    // Fallback to status mapping
    const map: Record<string, string> = {
      'success': 'completed',
      'failed': 'failed',
      'escalated': 'validation',
      'in_review': 'validation',
      'pending': 'whitelist',
      'processing': 'extraction',
    };
    return map[status] || 'received';
  };

  // Builds a plausible stage history: stages up to the current one, timestamps spaced
  // 30s apart, and a "requires manual review" note for escalated validations
  const generateStageHistory = (op: OperationLog) => {
    const baseTime = new Date(op.created_at).getTime();
    const stages = ['received', 'whitelist', 'extraction', 'validation', 'business_api', 'completed'];
    const currentStage = mapStatusToStage(op.status, op.operation_type);
    const currentIndex = stages.indexOf(currentStage);
    
    return stages.slice(0, currentIndex + 1).map((stage, i) => ({
      stage,
      timestamp: new Date(baseTime - (currentIndex - i) * 30000).toISOString(),
      status: i < currentIndex ? 'completed' as const : 
              (op.status === 'failed' ? 'failed' as const : 'pending' as const),
      details: stage === 'validation' && op.status === 'escalated' ? 'Requires manual review' : undefined,
    }));
  };

  // Failed/escalated operations are always high priority
  const getPriority = (status: string, opType: string): 'high' | 'normal' | 'low' => {
    if (status === 'failed' || status === 'escalated') return 'high';
    if (opType === 'escalation') return 'high';
    return 'normal';
  };

  // Filter emails
  const filteredEmails = emails.filter(email => {
    if (filterStage && email.currentStage !== filterStage) return false;
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      return (
        email.subject.toLowerCase().includes(q) ||
        email.from.toLowerCase().includes(q) ||
        email.emailId.toLowerCase().includes(q) ||
        email.posCode?.toLowerCase().includes(q)
      );
    }
    return true;
  });

  // Group emails by stage
  const emailsByStage = STAGES.reduce((acc, stage) => {
    acc[stage.id] = filteredEmails.filter(e => e.currentStage === stage.id);
    return acc;
  }, {} as Record<string, EmailCard[]>);

  // Load on mount
  useEffect(() => {
    loadEmails();
  }, []);

  // Auto-refresh
  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(loadEmails, 15000);
    return () => clearInterval(interval);
  }, [autoRefresh]);

  // Listen for real-time updates
  useEffect(() => {
    const handleUpdate = () => loadEmails();
    eventBus.on(RT_EVENTS.OPERATION_COMPLETED, handleUpdate);
    eventBus.on(RT_EVENTS.KPI_REFRESH, handleUpdate);
    return () => {
      eventBus.off(RT_EVENTS.OPERATION_COMPLETED, handleUpdate);
      eventBus.off(RT_EVENTS.KPI_REFRESH, handleUpdate);
    };
  }, []);

  const getStageIndex = (stageId: string) => STAGE_ORDER.indexOf(stageId);

  // Drag & drop moves a card between columns (client-side only for now)
  const moveEmail = (emailId: string, newStageId: string) => {
    setEmails(prev => prev.map(e => 
      e.id === emailId ? { ...e, currentStage: newStageId } : e
    ));
    // In real app, call API to update
  };

  const formatTime = (iso: string) => {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  const formatDate = (iso: string) => {
    const d = new Date(iso);
    return d.toLocaleDateString([], { month: 'short', day: 'numeric' });
  };

  // Static per-stage average processing time (display only)
  const getAvgTime = (stageId: string): string => {
    const times: Record<string, string> = {
      received: '<1m',
      whitelist: '2m',
      extraction: '15s',
      validation: '45s',
      business_api: '3s',
      completed: '<1m',
      failed: 'N/A',
    };
    return times[stageId] || '—';
  };

  // Static per-stage SLA target (display only)
  const getSLA = (stageId: string): string => {
    const slas: Record<string, string> = {
      received: '5m',
      whitelist: '10m',
      extraction: '1m',
      validation: '5m',
      business_api: '10s',
      completed: '—',
      failed: '—',
    };
    return slas[stageId] || '—';
  };

  if (error) {
    return (
      <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
        <div className="flex items-center justify-center h-48" style={{ color: "var(--text-muted)" }}>
          <div className="text-center">
            <p className="font-medium mb-2">Error loading pipeline</p>
            <p className="text-sm">{error}</p>
            <button 
              onClick={loadEmails}
              className="mt-3 px-4 py-2 rounded-lg text-sm font-medium"
              style={{ backgroundColor: "var(--input-bg)", color: "var(--text)" }}
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
        <div className="flex items-center justify-between mb-4">
          <p className="font-semibold text-[15px]" style={{ color: "var(--title)" }}>Live Pipeline Board</p>
          <div className="animate-spin rounded-full h-6 w-6 border-2 border-[#C60000] border-t-transparent" />
        </div>
        <div className="grid grid-cols-7 gap-3 min-h-[300px]">
          {STAGES.map(s => (
            <div key={s.id} className="rounded-xl p-3 min-h-[300px]" style={{ backgroundColor: "var(--bg)", border: "1px solid var(--border)" }}>
              <div className="flex items-center gap-2 mb-3" style={{ color: s.color }}>
                <s.icon size={14} />
                <span className="text-[11px] font-semibold">{s.label}</span>
              </div>
              <div className="animate-pulse space-y-2">
                {[1,2,3].map(i => (
                  <div key={i} className="h-20 rounded-lg" style={{ backgroundColor: "var(--border)" }} />
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <p className="font-semibold text-[15px]" style={{ color: "var(--title)" }}>Live Pipeline Board</p>
          <span className="px-2 py-0.5 rounded-full text-[10px] font-medium" style={{ 
            backgroundColor: 'var(--chart-3)15', 
            color: 'var(--chart-3)' 
          }}>LIVE</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search size={14} className="absolute left-2 top-1/2 -translate-y-1/2" style={{ color: "var(--text-muted)" }} />
            <input
              type="text"
              placeholder="Search emails..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              className="pl-8 pr-8 py-1.5 rounded-lg text-[11px] border w-48"
              style={{ backgroundColor: "var(--bg)", borderColor: "var(--border)", color: "var(--text)" }}
            />
          </div>
          <select
            value={filterStage}
            onChange={e => setFilterStage(e.target.value || null)}
            className="px-3 py-1.5 rounded-lg text-[11px] border"
            style={{ backgroundColor: "var(--bg)", borderColor: "var(--border)", color: "var(--text)" }}
          >
            <option value="">All Stages</option>
            {STAGES.map(s => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
          <button
            onClick={() => setAutoRefresh(!autoRefresh)}
            className={`px-3 py-1.5 rounded-lg text-[11px] font-medium flex items-center gap-1 transition-colors ${autoRefresh ? 'bg-[#C60000] text-white' : 'bg-gray-100 dark:bg-gray-800'}`}
            style={{ color: autoRefresh ? 'white' : 'var(--text)' }}
          >
            <RefreshCw size={12} className={autoRefresh ? 'animate-spin' : ''} />
            {autoRefresh ? 'Auto' : 'Manual'}
          </button>
        </div>
      </div>

      {/* Pipeline Columns */}
      <div className="flex gap-3 overflow-x-auto pb-4" ref={el => columnsRef.current = Array.from(el.children) as HTMLDivElement[]}>
        {STAGES.map((stage, idx) => {
          const stageEmails = emailsByStage[stage.id] || [];
          const count = stageEmails.length;
          
          return (
            <div
              key={stage.id}
              ref={el => columnsRef.current[idx] = el}
              className="flex-shrink-0 w-72 lg:w-80 flex flex-col"
            >
              {/* Column Header */}
              <div className="flex items-center justify-between mb-3 pb-2" style={{ borderBottom: `2px solid ${stage.color}` }}>
                <div className="flex items-center gap-2">
                  <stage.icon size={14} style={{ color: stage.color }} />
                  <span className="text-[11px] font-semibold" style={{ color: "var(--title)" }}>{stage.label}</span>
                </div>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-medium" style={{ 
                  backgroundColor: `${stage.color}20`, 
                  color: stage.color 
                }}>
                  {count}
                </span>
              </div>

              {/* Drop Zone */}
              <div
                className="flex-1 min-h-[300px] space-y-2 rounded-xl p-2"
                style={{ 
                  backgroundColor: "var(--bg)", 
                  border: "1px dashed var(--border)",
                  minHeight: "300px"
                }}
                onDragOver={e => e.preventDefault()}
                onDrop={e => {
                  e.preventDefault();
                  const emailId = e.dataTransfer.getData('emailId');
                  if (emailId) moveEmail(emailId, stage.id);
                }}
              >
                {stageEmails.length === 0 && (
                  <div className="flex flex-col items-center justify-center h-full text-center" style={{ color: "var(--text-muted)" }}>
                    <stage.icon size={24} className="mb-2 opacity-30" />
                    <p className="text-[11px]">No emails</p>
                    <p className="text-[10px]">Drag here or wait</p>
                  </div>
                )}
                {stageEmails.map(email => (
                  <EmailCard
                    key={email.id}
                    email={email}
                    stage={stage}
                    onMove={moveEmail}
                    onClick={() => setSelectedEmail(email)}
                  />
                ))}
              </div>

              {/* Column Footer */}
              <div className="mt-2 flex items-center justify-between text-[10px]" style={{ color: "var(--text-muted)" }}>
                <span>Avg: {getAvgTime(stage.id)}</span>
                <span>SLA: {getSLA(stage.id)}</span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Legend */}
      <div className="flex items-center justify-center gap-4 mt-4 pt-3" style={{ borderTop: "1px solid var(--border)" }}>
        <span className="text-[10px]" style={{ color: "var(--text-muted)" }}>Priority:</span>
        <div className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full" style={{ backgroundColor: '#DC2626' }} />
          <span className="text-[10px]">High</span>
        </div>
        <div className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full" style={{ backgroundColor: '#F59E0B' }} />
          <span className="text-[10px]">Normal</span>
        </div>
        <div className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full" style={{ backgroundColor: '#16A34A' }} />
          <span className="text-[10px]">Low</span>
        </div>
        <div className="flex items-center gap-1 ml-4">
          <span className="w-2 h-2 rounded-full animate-pulse" style={{ backgroundColor: '#C60000' }} />
          <span className="text-[10px]">Live</span>
        </div>
      </div>
    </div>
  );
}

// Single pipeline card: priority dot, progress bar on the current stage, stage-history
// dots, and quick "move to future stage" buttons; draggable between columns
function EmailCard({ email, stage, onMove, onClick }: { email: EmailCard; stage: typeof STAGES[0]; onMove: (id: string, stageId: string) => void; onClick: () => void }) {
  const currentStageIdx = STAGE_ORDER.indexOf(email.currentStage);
  const stageIdx = STAGE_ORDER.indexOf(stage.id);
  const isCurrentStage = email.currentStage === stage.id;
  const isPastStage = STAGE_ORDER.indexOf(email.currentStage) > STAGE_ORDER.indexOf(stage.id);

  const priorityColors = {
    high: '#DC2626',
    normal: '#F59E0B',
    low: '#16A34A',
  };

  // Progress percentage: 100% for past stages, 0% for future ones, and a proportional
  // position within the stage order for the stage the email currently sits on
  const getProgress = () => {
    if (isPastStage) return 100;
    if (!isCurrentStage) return 0;
    const currentIdx = STAGE_ORDER.indexOf(email.currentStage);
    return ((currentIdx + 1) / STAGE_ORDER.length) * 100;
  };

  return (
    <div
      className="group relative cursor-pointer rounded-lg p-3 transition-all duration-200 hover:shadow-lg"
      style={{ 
        backgroundColor: "var(--card)", 
        border: `1px solid ${isCurrentStage ? 'var(--chart-3)' : 'var(--border)'}`,
        boxShadow: isCurrentStage ? '0 4px 12px rgba(198,0,0,0.15)' : 'none',
      }}
      onClick={onClick}
      draggable
      onDragStart={e => e.dataTransfer.setData('emailId', email.id)}
    >
      {/* Priority indicator */}
      <div className="absolute top-2 right-2">
        <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: priorityColors[email.priority] }} />
      </div>

      {/* Progress bar for current stage */}
      {isCurrentStage && (
        <div className="absolute top-0 left-0 right-0 h-0.5 rounded-t-lg" style={{ backgroundColor: 'var(--chart-3)' }}>
          <div className="h-full rounded-t-lg transition-all duration-500" style={{ width: `${getProgress()}%`, backgroundColor: 'var(--chart-3)' }} />
        </div>
      )}

      <div className="space-y-2">
        {/* Header */}
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1 min-w-0">
            <p className="text-[11px] font-medium truncate" style={{ color: "var(--title)" }}>{email.subject}</p>
            <p className="text-[10px] truncate mt-0.5" style={{ color: "var(--text-muted)" }}>{email.from}</p>
          </div>
          <span className="text-[9px] font-medium px-1.5 py-0.5 rounded" style={{ 
            backgroundColor: `${stage.color}20`, 
            color: stage.color 
          }}>
            {stage.label}
          </span>
        </div>

        {/* Meta */}
        <div className="flex items-center gap-2 text-[10px]" style={{ color: "var(--text-muted)" }}>
          <span className="flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: priorityColors[email.priority] }} />
            {email.priority}
          </span>
          {email.posCode && (
            <span className="px-1.5 py-0.5 rounded text-[9px] font-mono" style={{ backgroundColor: "var(--border)" }}>
              {email.posCode}
            </span>
          )}
        </div>

        {/* Time */}
        <div className="flex items-center justify-between">
          <span className="text-[10px]" style={{ color: "var(--text-muted)" }}>
            {formatDate(email.receivedAt)} {formatTime(email.receivedAt)}
          </span>
          <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
            <button className="p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-800" title="View details">
              <Eye size={10} />
            </button>
            <button className="p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-800" title="Open in SNOC Logs">
              <ExternalLink size={10} />
            </button>
          </div>
        </div>

        {/* Stage History Preview */}
        {isCurrentStage && (
          <div className="pt-2 border-t" style={{ borderColor: "var(--border)" }}>
            <p className="text-[9px] font-medium mb-1" style={{ color: "var(--text-muted)" }}>Stage Progress</p>
            <div className="flex items-center gap-1">
              {email.stageHistory.map((h, i) => (
                <div key={h.stage} className="flex items-center gap-1">
                  <div className={`w-2 h-2 rounded-full ${h.status === 'completed' ? 'bg-[#16A34A]' : h.status === 'failed' ? 'bg-[#DC2626]' : 'bg-gray-300 dark:bg-gray-600 animate-pulse'}`} />
                  <span className="text-[9px] capitalize">{h.stage.replace('_', ' ')}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center gap-1 pt-2 border-t" style={{ borderColor: "var(--border)" }}>
          {STAGES.filter(s => STAGE_ORDER.indexOf(s.id) > STAGE_ORDER.indexOf(email.currentStage)).slice(0, 3).map(s => (
            <button
              key={s.id}
              onClick={e => { e.stopPropagation(); moveEmail(email.id, s.id); }}
              className="flex-1 p-1 rounded text-[9px] transition-colors"
              style={{ 
                backgroundColor: "var(--bg)", 
                border: "1px solid var(--border)",
                color: "var(--text-muted)"
              }}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

// Module-level time/date/SLA helpers used by EmailCard. LivePipelineBoard defines its
// own local copies that shadow these inside the component itself
function formatTime(iso: string) {
  const d = new Date(iso);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function formatDate(iso: string) {
  const d = new Date(iso);
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

function getAvgTime(stageId: string): string {
  const times: Record<string, string> = {
    received: '<1m',
    whitelist: '2m',
    extraction: '15s',
    validation: '45s',
    business_api: '3s',
    completed: '<1m',
    failed: 'N/A',
  };
  return times[stageId] || '—';
}

function getSLA(stageId: string): string {
  const slas: Record<string, string> = {
    received: '5m',
    whitelist: '10m',
    extraction: '1m',
    validation: '5m',
    business_api: '10s',
    completed: '—',
    failed: '—',
  };
  return slas[stageId] || '—';
}