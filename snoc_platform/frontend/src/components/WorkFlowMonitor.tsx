import { useEffect, useRef, useState, useCallback } from "react";
import { Search, Play, Pause, SkipBack, SkipForward, RotateCcw } from 'lucide-react';
import { logsApi, type WorkflowIdEntry, type WorkflowPathResponse } from '../api/logs';
import { useTheme } from '../context/ThemeContext';

interface NodeDef {
  id: string;
  label: string;
  x: number;
  y: number;
  shape: "rect" | "circle";
}

interface EdgeDef {
  from: string;
  to: string;
}

// Static graph layout: node id -> label and canvas coordinates (x/y)
const NODE_DEFS: NodeDef[] = [
  { id: "start", label: "START", x: 50, y: 250, shape: "rect" },
  { id: "load_incoming_email", label: "Load Email", x: 180, y: 250, shape: "circle" },
  { id: "verify_whitelist", label: "Verify Whitelist", x: 310, y: 250, shape: "circle" },
  { id: "persist_whitelist_status", label: "Persist WL", x: 440, y: 250, shape: "circle" },
  { id: "check_reply", label: "Check Reply", x: 570, y: 250, shape: "circle" },
  { id: "resolve_parent_email", label: "Resolve Parent", x: 700, y: 100, shape: "circle" },
  { id: "load_parent_request", label: "Load Parent", x: 830, y: 100, shape: "circle" },
  { id: "check_reply_limit", label: "Check Reply Limit", x: 960, y: 100, shape: "circle" },
  { id: "extract_request_data", label: "Extract Data", x: 700, y: 250, shape: "circle" },
  { id: "validate_request", label: "Validate", x: 830, y: 250, shape: "circle" },
  { id: "persist_validation_results", label: "Persist Validation", x: 960, y: 250, shape: "circle" },
  { id: "vpn_handler", label: "VPN", x: 1100, y: 170, shape: "circle" },
  { id: "otp_handler", label: "OTP", x: 1100, y: 250, shape: "circle" },
  { id: "password_reset_handler", label: "Pwd Reset", x: 1100, y: 330, shape: "circle" },
  { id: "account_unlock_handler", label: "Unlock", x: 1100, y: 410, shape: "circle" },
  { id: "send_feedback_email", label: "Send Feedback", x: 1100, y: 500, shape: "rect" },
  { id: "escalate_request", label: "Escalate", x: 1100, y: 100, shape: "rect" },
  { id: "send_notification_email", label: "Notify Supervisors", x: 1190, y: 100, shape: "rect" },
  { id: "send_reply_email", label: "Send Reply", x: 1280, y: 250, shape: "rect" },
  { id: "persist_final_status", label: "Final Status", x: 1410, y: 250, shape: "rect" },
  { id: "end", label: "END", x: 1540, y: 250, shape: "rect" },
];

// Static edge list mirroring the LangGraph topology from the workflow documentation
const EDGES_DEF: EdgeDef[] = [
  { from: "start", to: "load_incoming_email" },
  { from: "load_incoming_email", to: "verify_whitelist" },
  { from: "verify_whitelist", to: "persist_whitelist_status" },
  { from: "persist_whitelist_status", to: "check_reply" },
  { from: "persist_whitelist_status", to: "escalate_request" },
  { from: "check_reply", to: "extract_request_data" },
  { from: "check_reply", to: "resolve_parent_email" },
  { from: "resolve_parent_email", to: "load_parent_request" },
  { from: "load_parent_request", to: "check_reply_limit" },
  { from: "check_reply_limit", to: "extract_request_data" },
  { from: "check_reply_limit", to: "escalate_request" },
  { from: "extract_request_data", to: "validate_request" },
  { from: "extract_request_data", to: "escalate_request" },
  { from: "validate_request", to: "persist_validation_results" },
  { from: "persist_validation_results", to: "vpn_handler" },
  { from: "persist_validation_results", to: "otp_handler" },
  { from: "persist_validation_results", to: "password_reset_handler" },
  { from: "persist_validation_results", to: "account_unlock_handler" },
  { from: "persist_validation_results", to: "send_feedback_email" },
  { from: "persist_validation_results", to: "escalate_request" },
  { from: "vpn_handler", to: "send_reply_email" },
  { from: "otp_handler", to: "send_reply_email" },
  { from: "password_reset_handler", to: "send_reply_email" },
  { from: "account_unlock_handler", to: "send_reply_email" },
  { from: "escalate_request", to: "send_notification_email" },
  { from: "send_notification_email", to: "send_reply_email" },
  { from: "send_feedback_email", to: "persist_final_status" },
  { from: "send_reply_email", to: "persist_final_status" },
  { from: "persist_final_status", to: "end" },
];

// Canvas size derived from the farthest node coordinates
const GRAPH_WIDTH = Math.max(...NODE_DEFS.map((n) => n.x + 90));
const GRAPH_HEIGHT = Math.max(...NODE_DEFS.map((n) => n.y + 70));

const SPEED_OPTIONS = [
  { label: "0.25x", value: 0.25 },
  { label: "0.5x", value: 0.5 },
  { label: "1x", value: 1 },
  { label: "2x", value: 2 },
  { label: "5x", value: 5 },
];

const BASE_STEP_DELAY = 1800;

const GREEN = "#22c55e";
const AMBER = "#f59e0b";
const RED = "#dc2626";
const GRAY = "#94a3b8";
const NODE_RADIUS = 16;
const RECT_W = 64;
const RECT_H = 28;

// Canvas helper: adds a rounded-rectangle path to the current context path
function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

// Adds the node's shape (rounded rect or circle) to the current context path
function drawNodeShape(ctx: CanvasRenderingContext2D, node: NodeDef) {
  ctx.beginPath();
  if (node.shape === "rect") {
    roundRect(ctx, node.x - RECT_W / 2, node.y - RECT_H / 2, RECT_W, RECT_H, 6);
  } else {
    ctx.arc(node.x, node.y, NODE_RADIUS, 0, 2 * Math.PI);
  }
}

// Renders the whole graph on the canvas: visited nodes green, current node amber,
// failed nodes red (with glow), visited edges solid green, live edge amber, the rest dashed.
// The device-pixel-ratio scaling keeps the drawing sharp on HiDPI screens
function drawGraph(
  canvas: HTMLCanvasElement,
  path: string[],
  currentStep: number,
  nodeStatuses: Record<string, string>,
  dark: boolean,
) {
  const ctx = canvas.getContext("2d")!;
  const dpr = window.devicePixelRatio || 1;

  canvas.width = GRAPH_WIDTH * dpr;
  canvas.height = GRAPH_HEIGHT * dpr;
  ctx.scale(dpr, dpr);

  ctx.fillStyle = dark ? "#211D1E" : "#ffffff";
  ctx.fillRect(0, 0, GRAPH_WIDTH, GRAPH_HEIGHT);

  const nodeMap = NODE_DEFS.reduce<Record<string, NodeDef>>((acc, n) => ({ ...acc, [n.id]: n }), {});
  const knownNodes = new Set(NODE_DEFS.map((n) => n.id));

  const visitedIds = new Set(path.slice(0, currentStep + 1).filter((id) => knownNodes.has(id)));
  const currentNodeId = path[currentStep];
  const currentIsKnown = knownNodes.has(currentNodeId);

  const isEdgeActive = (from: string, to: string) => {
    for (let i = 0; i < currentStep; i++) {
      if (path[i] === from && path[i + 1] === to) return true;
    }
    return false;
  };
  const isEdgeLive = (from: string, to: string) => {
    return currentStep < path.length - 1 && path[currentStep] === from && path[currentStep + 1] === to;
  };

  ctx.lineWidth = 1.5;
  EDGES_DEF.forEach(({ from, to }) => {
    const a = nodeMap[from];
    const b = nodeMap[to];
    if (!a || !b) return;

    if (isEdgeActive(from, to)) {
      ctx.save();
      ctx.shadowColor = GREEN;
      ctx.shadowBlur = 8;
      ctx.lineWidth = 3;
      ctx.strokeStyle = GREEN;
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
      ctx.restore();
    } else if (isEdgeLive(from, to)) {
      ctx.save();
      ctx.lineWidth = 3;
      ctx.strokeStyle = AMBER;
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
      ctx.restore();
    } else {
      ctx.strokeStyle = dark ? "#4B4443" : "#d1d5db";
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
      ctx.setLineDash([]);
    }
  });

  NODE_DEFS.forEach((node) => {
    const visited = visitedIds.has(node.id);
    const isCurrent = currentIsKnown && node.id === currentNodeId;
    const status = nodeStatuses[node.id];

    let fillColor = dark ? "#2E2A2B" : "#f8fafc";
    let textColor = dark ? "#A8A29E" : "#475569";
    let strokeColor = dark ? "#4B4443" : "#d1d5db";
    let glowColor = "";

    if (isCurrent) {
      fillColor = AMBER;
      textColor = "#ffffff";
    } else if (visited) {
      if (status === "failure") {
        fillColor = dark ? "#3a1a1a" : "#fef2f2";
        strokeColor = RED;
        textColor = RED;
        glowColor = RED;
      } else {
        fillColor = GREEN;
        textColor = "#ffffff";
        glowColor = GREEN;
      }
    }

    if (glowColor) {
      ctx.save();
      ctx.shadowColor = glowColor;
      ctx.shadowBlur = 15;
      ctx.fillStyle = fillColor;
      drawNodeShape(ctx, node);
      ctx.fill();
      ctx.restore();
    } else {
      ctx.fillStyle = fillColor;
      drawNodeShape(ctx, node);
      ctx.fill();
    }

    ctx.lineWidth = isCurrent ? 2.5 : 1.5;
    ctx.strokeStyle = isCurrent ? "#92400e" : strokeColor;
    drawNodeShape(ctx, node);
    ctx.stroke();

    ctx.fillStyle = textColor;
    ctx.font = 'bold 10px "Inter", sans-serif';
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(node.label, node.x, node.y);
  });
}

interface OutputInfo {
  action: string;
  status: string;
  duration_ms?: number;
  message: string;
  timestamp: string;
}

// Indexes the workflow path outputs by node id for quick per-node lookup
function buildOutputMap(pathData: WorkflowPathResponse): Map<string, OutputInfo> {
  const map = new Map<string, OutputInfo>();
  for (const o of pathData.outputs) {
    if (o.node) {
      map.set(o.node, o);
    }
  }
  return map;
}

function getNodeCoordsInContainer(
  nodeId: string,
  scrollRef: React.RefObject<HTMLDivElement | null>,
  canvasRef: React.RefObject<HTMLCanvasElement | null>,
): { x: number; y: number } | null {
  const node = NODE_DEFS.find((n) => n.id === nodeId);
  if (!node) return null;
  const container = scrollRef.current;
  const canvas = canvasRef.current;
  if (!container || !canvas) return { x: node.x, y: node.y };
  const containerRect = container.getBoundingClientRect();
  const canvasRect = canvas.getBoundingClientRect();
  return {
    x: node.x + (canvasRect.left - containerRect.left) - container.scrollLeft,
    y: node.y + (canvasRect.top - containerRect.top) - container.scrollTop,
  };
}

// Floating card above the current node showing its output (status dot, duration, action)
function CurrentNodeCard({
  output,
  nodeLabel,
  top,
  left,
}: {
  output: OutputInfo | undefined;
  nodeLabel: string;
  top: number;
  left: number;
}) {
  const statusColor =
    output?.status === "success" ? GREEN
    : output?.status === "failure" ? RED
    : output?.status === "running" ? AMBER
    : GRAY;

  return (
    <div
      className="absolute z-10 pointer-events-none animate-slide-up"
      style={{ top: top - 50, left: left - 80, width: 200 }}
    >
      <div
        className="rounded-xl border shadow-lg overflow-hidden"
        style={{ borderColor: "var(--border)", backgroundColor: "var(--card)" }}
      >
        <div className="px-3 py-2 text-xs font-semibold truncate" style={{ color: "var(--title)" }}>
          {nodeLabel}
        </div>
        {output && (
          <div className="px-3 pb-2 space-y-1">
            <div className="flex items-center gap-2">
              <span
                className="inline-block w-1.5 h-1.5 rounded-full"
                style={{ backgroundColor: statusColor }}
              />
              <span className="text-[10px] font-medium" style={{ color: statusColor }}>
                {output.status}
              </span>
              {output.duration_ms != null && (
                <span className="text-[9px] ml-auto" style={{ color: "var(--text-muted)" }}>
                  {output.duration_ms}ms
                </span>
              )}
            </div>
            <div className="text-[10px] font-medium truncate" style={{ color: "var(--text-muted)" }}>
              {output.action}
            </div>
            {output.message && (
              <div
                className="text-[10px] leading-tight line-clamp-2"
                style={{ color: "var(--text-muted)" }}
              >
                {output.message}
              </div>
            )}
          </div>
        )}
      </div>
      <div
        className="mx-auto w-0 h-0 border-l-8 border-r-8 border-t-8 border-l-transparent border-r-transparent"
        style={{ borderTopColor: "var(--card)" }}
      />
    </div>
  );
}

interface StepDotProps {
  x: number;
  y: number;
  status: string | undefined;
  visited: boolean;
  isCurrent: boolean;
}

// Small colored dot overlaid on each visited node along the playback path
function StepDot({ x, y, status, visited, isCurrent }: StepDotProps) {
  const color =
    isCurrent ? AMBER
    : status === "failure" ? RED
    : visited ? GREEN
    : GRAY;

  return (
    <div
      className="absolute z-10"
      style={{ top: y - 24, left: x - 4 }}
    >
      <div
        className="w-2 h-2 rounded-full"
        style={{ backgroundColor: color }}
      />
    </div>
  );
}

// Workflow monitor page: replays a selected workflow's execution path over the static
// LangGraph diagram with play/pause/step/speed controls, fed by the logs API
export default function WorkflowMonitor() {
  const { dark } = useTheme();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [logSearch, setLogSearch] = useState("");
  const [logStatusFilter, setLogStatusFilter] = useState("");
  const [selectedWorkflowId, setSelectedWorkflowId] = useState("");
  const [workflowIds, setWorkflowIds] = useState<WorkflowIdEntry[]>([]);
  const [wfLoading, setWfLoading] = useState(false);

  const [pathData, setPathData] = useState<WorkflowPathResponse | null>(null);
  const [currentStep, setCurrentStep] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);

  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const totalSteps = pathData ? pathData.path.length - 1 : 0;
  const outputMap = pathData ? buildOutputMap(pathData) : new Map();

  // Fetch workflow ids matching the search/status inputs (debounced 400ms below)
  const fetchWorkflowIds = useCallback(async () => {
    setWfLoading(true);
    try {
      const res = await logsApi.workflowIds({
        limit: 200,
        status: logStatusFilter || undefined,
        search: logSearch || undefined,
      });
      setWorkflowIds(res);
    } catch {
      // ignore
    } finally {
      setWfLoading(false);
    }
  }, [logSearch, logStatusFilter]);

  // Debounce the workflow-id search input before refetching the id list
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => { fetchWorkflowIds(); }, 400);
    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [logSearch, logStatusFilter, fetchWorkflowIds]);

  // Redraw the canvas whenever the path, current step, or theme changes
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const path = pathData?.path ?? [];
    const nodeStatuses: Record<string, string> = {};
    if (pathData) {
      for (const o of pathData.outputs) {
        if (o.node) nodeStatuses[o.node] = o.status;
      }
    }
    drawGraph(canvas, path, currentStep, nodeStatuses, dark);
  }, [pathData, currentStep, dark]);

  // Playback loop: advance one step every BASE_STEP_DELAY / speed ms and stop at the end
  useEffect(() => {
    if (isPlaying && pathData && currentStep < pathData.path.length - 1) {
      timerRef.current = setTimeout(() => {
        setCurrentStep((s) => {
          const next = s + 1;
          if (next >= (pathData?.path.length ?? 1) - 1) {
            setIsPlaying(false);
          }
          return next;
        });
      }, BASE_STEP_DELAY / speed);
    }
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [isPlaying, currentStep, pathData, speed]);

  // Load the execution path for a workflow id (empty id clears the view)
  const handleSelectWorkflow = async (workflowId: string) => {
    setIsPlaying(false);
    setSelectedWorkflowId(workflowId);
    if (!workflowId) {
      setPathData(null);
      setCurrentStep(0);
      return;
    }
    try {
      const data = await logsApi.workflowPath(workflowId);
      setPathData(data);
      setCurrentStep(0);
    } catch {
      setPathData(null);
      setCurrentStep(0);
    }
  };

  // Play/pause: restart from step 0 if the playback already reached the end
  const handlePlayPause = () => {
    if (!pathData) return;
    if (currentStep >= pathData.path.length - 1) {
      setCurrentStep(0);
    }
    setIsPlaying((p) => !p);
  };

  const handleStepForward = () => {
    if (!pathData) return;
    setIsPlaying(false);
    setCurrentStep((s) => Math.min(s + 1, pathData.path.length - 1));
  };

  const handleStepBack = () => {
    setIsPlaying(false);
    setCurrentStep((s) => Math.max(s - 1, 0));
  };

  // Reset to step 0 and stop playback
  const handleRestart = () => {
    setIsPlaying(false);
    setCurrentStep(0);
  };

  // Current node + its output, used by the overlay card and step markers
  const currentNodeId = pathData?.path[currentStep] ?? "";
  const currentNodeDef = NODE_DEFS.find((n) => n.id === currentNodeId);
  const currentOutput = outputMap.get(currentNodeId);

  const graphWidth = GRAPH_WIDTH;
  const graphHeight = GRAPH_HEIGHT;

  return (
    <div className="px-4 md:px-6 pb-8 space-y-4 pt-4">
      <div className="rounded-2xl border p-4 space-y-3" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
        <div className="flex flex-col md:flex-row items-stretch md:items-center gap-3">
          <div className="relative flex-1 max-w-md">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: "var(--text-muted)" }} />
            <input
              type="text"
              value={logSearch}
              onChange={(e) => setLogSearch(e.target.value)}
              placeholder="Search by email or workflow ID..."
              className="w-full pl-9 pr-3 py-2 text-xs rounded-lg outline-none transition-all"
              style={{ backgroundColor: "var(--input-bg)", border: "1px solid var(--border)", color: "var(--text)" }}
            />
          </div>

          <select
            value={logStatusFilter}
            onChange={(e) => setLogStatusFilter(e.target.value)}
            className="px-3 py-2 text-xs rounded-lg outline-none transition-all cursor-pointer"
            style={{ backgroundColor: "var(--input-bg)", border: "1px solid var(--border)", color: "var(--text)" }}
          >
            <option value="">All Statuses</option>
            <option value="success">Success</option>
            <option value="failure">Failure</option>
            <option value="running">Running</option>
          </select>

          <select
            value={selectedWorkflowId}
            onChange={(e) => handleSelectWorkflow(e.target.value)}
            disabled={wfLoading || workflowIds.length === 0}
            className="flex-1 px-3 py-2 text-xs rounded-lg outline-none transition-all cursor-pointer font-mono"
            style={{ backgroundColor: "var(--input-bg)", border: "1px solid var(--border)", color: "var(--text)", opacity: (wfLoading || workflowIds.length === 0) ? 0.5 : 1 }}
          >
            <option value="">
              {wfLoading
                ? "Loading workflows..."
                : workflowIds.length === 0
                  ? "No workflows found"
                  : "Select a workflow to replay..."}
            </option>
            {workflowIds.map((wf) => {
              const time = wf.timestamp ? new Date(wf.timestamp).toLocaleTimeString() : "—";
              return (
                <option key={wf.workflow_id} value={wf.workflow_id}>
                  [{time}] ID: {wf.workflow_id} — Email: {wf.email_id || "N/A"} ({wf.status})
                </option>
              );
            })}
          </select>
        </div>

        {pathData && (
          <div className="flex flex-wrap items-center gap-2 pt-1" style={{ borderTop: "1px solid var(--border)" }}>
            <button
              onClick={handleRestart}
              disabled={currentStep === 0 && !isPlaying}
              title="Restart"
              className="p-1.5 rounded-lg border transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              style={{ borderColor: "var(--border)", color: "var(--text)" }}
            >
              <RotateCcw size={14} />
            </button>

            <button
              onClick={handleStepBack}
              disabled={currentStep === 0}
              title="Step back"
              className="p-1.5 rounded-lg border transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              style={{ borderColor: "var(--border)", color: "var(--text)" }}
            >
              <SkipBack size={14} />
            </button>

            <button
              onClick={handlePlayPause}
              title={isPlaying ? "Pause" : "Play"}
              className="p-1.5 rounded-lg border text-white transition cursor-pointer"
              style={{
                backgroundColor: isPlaying ? AMBER : GREEN,
                borderColor: isPlaying ? AMBER : GREEN,
              }}
            >
              {isPlaying ? <Pause size={14} /> : <Play size={14} />}
            </button>

            <button
              onClick={handleStepForward}
              disabled={!pathData || currentStep >= pathData.path.length - 1}
              title="Step forward"
              className="p-1.5 rounded-lg border transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              style={{ borderColor: "var(--border)", color: "var(--text)" }}
            >
              <SkipForward size={14} />
            </button>

            <div className="h-5 w-px mx-1" style={{ backgroundColor: "var(--border)" }} />

            <div className="flex items-center gap-1.5 text-xs" style={{ color: "var(--text-muted)" }}>
              <span className="font-medium" style={{ color: "var(--text)" }}>
                {Math.min(currentStep, totalSteps)}
              </span>
              <span>/ {totalSteps}</span>
            </div>

            <div className="flex-1 min-w-[60px] max-w-[120px] h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: "var(--border)" }}>
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{
                  width: `${totalSteps > 0 ? (currentStep / totalSteps) * 100 : 0}%`,
                  backgroundColor: GREEN,
                }}
              />
            </div>

            <div className="h-5 w-px mx-1" style={{ backgroundColor: "var(--border)" }} />

            <div className="flex items-center gap-1.5">
              {SPEED_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  onClick={() => setSpeed(opt.value)}
                  className="px-2 py-1 text-[10px] font-medium rounded-md border transition cursor-pointer"
                  style={{
                    backgroundColor: speed === opt.value ? "#C60000" : "var(--card)",
                    color: speed === opt.value ? "white" : "var(--text-muted)",
                    borderColor: speed === opt.value ? "#C60000" : "var(--border)",
                  }}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {selectedWorkflowId && (
              <button
                onClick={() => handleSelectWorkflow("")}
                className="ml-auto px-3 py-1.5 text-xs rounded-lg border transition cursor-pointer"
                style={{
                  color: "var(--color-danger)",
                  borderColor: "var(--color-danger)",
                  backgroundColor: "transparent",
                }}
              >
                Clear
              </button>
            )}
          </div>
        )}
      </div>

      <div
        ref={scrollRef}
        className="rounded-2xl border overflow-auto relative"
        style={{ maxHeight: "calc(100vh - 280px)", backgroundColor: "var(--card)", borderColor: "var(--border)" }}
      >
        <div style={{ width: graphWidth, height: graphHeight, position: "relative" }}>
          <canvas ref={canvasRef} style={{ width: graphWidth, height: graphHeight, display: "block" }} />

          {/* Overlay markers (pulsing ring + step dots) for the visited path */}
          {pathData &&
            pathData.path.slice(0, currentStep + 1).map((nodeId, i) => {
              const node = NODE_DEFS.find((n) => n.id === nodeId);
              if (!node) return null;
              const isCurrent = i === currentStep;
              const output = outputMap.get(nodeId);
              const status = output?.status;

              return (
                <div key={nodeId}>
                  {isCurrent && (
                    <div
                      className="absolute z-10 animate-pulse"
                      style={{
                        top: node.y - NODE_RADIUS - 3,
                        left: node.x - NODE_RADIUS - 3,
                        width: (NODE_RADIUS + 3) * 2,
                        height: (NODE_RADIUS + 3) * 2,
                        borderRadius: "50%",
                        border: "3px solid rgba(245, 158, 11, 0.6)",
                        pointerEvents: "none",
                      }}
                    />
                  )}
                  <StepDot x={node.x} y={node.y} status={status} visited={!isCurrent} isCurrent={isCurrent} />
                </div>
              );
            })}

          {currentNodeDef && pathData && (
            <CurrentNodeCard
              output={currentOutput}
              nodeLabel={currentNodeDef.label}
              top={currentNodeDef.y}
              left={currentNodeDef.x}
            />
          )}
        </div>
      </div>
    </div>
  );
}
