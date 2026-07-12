import axios, { AxiosInstance } from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const client: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export interface ApiResponse<T = unknown> {
  ok: boolean;
  status: number;
  data: T | null;
  error: { message: string; details?: string } | null;
}

export interface ProjectSummary {
  project_id: string;
  name: string;
  status: 'created' | 'processing' | 'completed' | 'failed' | 'published' | 'cancelled';
  source_type: string;
  created_at: string | null;
  updated_at: string | null;
  pipeline_progress: {
    run_id: string;
    status: string;
    current_stage: string;
    progress_percent: number;
  } | null;
}

export interface ProjectDetail extends ProjectSummary {
  source_file_path: string;
  writing_brief: Record<string, unknown>;
  onenote_metadata: Record<string, unknown> | null;
  latest_pipeline_run: {
    run_id: string;
    status: string;
    current_stage: string;
    progress_percent: number;
    started_at: string | null;
    completed_at: string | null;
    error_message: string | null;
  } | null;
}

export interface QuestionnaireBrief {
  tone: string;
  custom_tone?: string;
  audience: string;
  exclusions: string;
  thesis: string;
  target_length: 'short' | 'medium' | 'long' | string;
  title_preference?: string;
}

export interface PipelineStage {
  id: string;
  name: string;
  status: 'pending' | 'active' | 'complete' | 'failed';
  description?: string;
  started_at?: string;
  completed_at?: string;
  error?: string;
}

export interface PipelineStatus {
  project_id: string;
  run_id?: string;
  status: 'pending' | 'running' | 'complete' | 'failed';
  current_stage?: string;
  stages: PipelineStage[];
  stages_completed?: string[];
  stages_remaining?: string[];
  progress_percent?: number;
  started_at?: string;
  completed_at?: string;
  elapsed_seconds?: number;
  error?: string | null;
  result?: PipelineResult;
}

export interface ReviewFlag {
  id: string;
  location: string;
  description: string;
  severity: 'info' | 'warning' | 'error';
  suggested_action: string;
  status: 'pending' | 'accepted' | 'dismissed' | 'flagged';
}

export interface PipelineResult {
  title: string;
  content: string;
  summary?: string;
  tags?: string[];
  concept_graph?: { nodes: string[]; edges: { from: string; to: string }[] };
  gaps?: string[];
  review_flags?: ReviewFlag[];
  mermaid_diagrams?: { id: string; code: string; caption?: string }[];
  metadata?: {
    word_count?: number;
    reading_time_minutes?: number;
    created_at?: string;
    author?: string;
  };
}

export interface PipelineEventCallbacks {
  onStageUpdate?: (stage: PipelineStage) => void;
  onComplete?: (result: PipelineResult) => void;
  onError?: (error: string) => void;
  onElapsedTime?: (seconds: number) => void;
}

// OneNote types (match backend Pydantic model_dump() output)
export interface NotebookInfo {
  id: string;
  name: string;
  created_date?: string | null;
  section_count: number;
  // Aliases for frontend convenience (populated by normalization)
  sectionCount?: number;
  lastModified?: string;
}

export interface SectionInfo {
  id: string;
  name: string;
  page_count: number;
  notebook_id: string;
  // Alias for frontend convenience
  pageCount?: number;
}

export interface PageInfo {
  id: string;
  title: string;
  created_date?: string | null;
  last_modified?: string | null;
  preview_text?: string | null;
  // Aliases for frontend convenience
  lastModified?: string;
  preview?: string;
}

export interface MicrosoftConnectionStatus {
  connected: boolean;
  expired?: boolean;
  user_id?: string;
  provider?: string;
  display_name?: string | null;
  email?: string | null;
  scopes?: string;
  expires_at?: string | null;
}

/**
 * Mapping from backend pipeline stage IDs to human-readable names
 * used for building the PipelineStage[] array the UI expects.
 */
const STAGE_DISPLAY_NAMES: Record<string, string> = {
  intake: 'Document Ingestion',
  ingestion: 'Structure Analysis',
  diagram: 'Diagram Generation',
  concept_graph: 'Concept Extraction',
  gap_detection: 'Gap Detection',
  drafting: 'Draft Writing',
  review_technical: 'Technical Review',
  review_editorial: 'Editorial Review',
  formatting: 'Final Polish',
};

/** Backend stage order */
const BACKEND_STAGE_ORDER = [
  'intake',
  'ingestion',
  'diagram',
  'concept_graph',
  'gap_detection',
  'drafting',
  'review_technical',
  'review_editorial',
  'formatting',
];

/**
 * Normalize the backend pipeline status response into the shape
 * the frontend UI components expect.
 */
function normalizePipelineStatus(raw: Record<string, unknown>): PipelineStatus {
  const stagesCompleted: string[] = (raw.stages_completed as string[]) || [];
  const currentStage = raw.current_stage as string | undefined;

  // Build the stages array from backend data
  const stages: PipelineStage[] = BACKEND_STAGE_ORDER.map((stageId) => {
    let status: PipelineStage['status'] = 'pending';
    if (stagesCompleted.includes(stageId)) {
      status = 'complete';
    } else if (stageId === currentStage && raw.status === 'running') {
      status = 'active';
    } else if (raw.status === 'failed' && stageId === currentStage) {
      status = 'failed';
    }

    return {
      id: stageId,
      name: STAGE_DISPLAY_NAMES[stageId] || stageId,
      status,
    };
  });

  // Normalize "completed" -> "complete" for frontend consistency
  let normalizedStatus = raw.status as string;
  if (normalizedStatus === 'completed') {
    normalizedStatus = 'complete';
  }

  return {
    project_id: raw.project_id as string,
    run_id: raw.run_id as string | undefined,
    status: normalizedStatus as PipelineStatus['status'],
    current_stage: currentStage,
    stages,
    stages_completed: stagesCompleted,
    stages_remaining: (raw.stages_remaining as string[]) || [],
    progress_percent: raw.progress_percent as number | undefined,
    started_at: raw.started_at as string | undefined,
    completed_at: raw.completed_at as string | undefined,
    error: raw.error as string | null | undefined,
  };
}

async function request<T>(
  method: 'get' | 'post' | 'put' | 'delete',
  url: string,
  data?: unknown
): Promise<ApiResponse<T>> {
  try {
    const response = await client({ method, url, data });
    const respData = response.data;
    // Backend envelope: { status, message, data }
    // If the envelope contains a data field, use it; otherwise use the whole response
    const payload = respData?.data !== undefined ? respData.data : respData;
    // Check if the backend signals an error via its status field
    const backendStatus = respData?.status;
    if (backendStatus && backendStatus >= 400) {
      return {
        ok: false,
        status: backendStatus,
        data: null,
        error: {
          message: respData?.message || 'Request failed',
        },
      };
    }
    return {
      ok: true,
      status: response.status,
      data: payload as T,
      error: null,
    };
  } catch (err: unknown) {
    if (axios.isAxiosError(err) && err.response) {
      return {
        ok: false,
        status: err.response.status,
        data: null,
        error: {
          message: err.response.data?.message || 'Request failed',
          details: err.response.data?.error_code,
        },
      };
    }
    return {
      ok: false,
      status: 0,
      data: null,
      error: { message: 'Network error' },
    };
  }
}

export const api = {
  healthCheck: () => request<{ status: string; uptime_seconds: number; active_pipelines: number; total_projects: number }>('get', '/health'),

  // Projects
  listProjects: () =>
    request<{ projects: ProjectSummary[]; count: number }>('get', '/api/v1/projects'),

  getProject: (projectId: string) =>
    request<ProjectDetail>('get', `/api/v1/projects/${projectId}`),

  deleteProject: (projectId: string) =>
    request<void>('delete', `/api/v1/projects/${projectId}`),

  // Export
  getExportMarkdownUrl: (projectId: string) =>
    `${API_BASE_URL}/api/v1/projects/${projectId}/export/markdown`,

  getExportHtmlUrl: (projectId: string) =>
    `${API_BASE_URL}/api/v1/projects/${projectId}/export/html`,

  uploadFile: async (file: File, onProgress?: (pct: number) => void) => {
    const formData = new FormData();
    formData.append('file', file);
    try {
      const response = await client.post('/api/v1/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (event) => {
          if (onProgress && event.total) {
            onProgress(Math.round((event.loaded * 100) / event.total));
          }
        },
      });
      const respData = response.data;
      const payload = respData?.data !== undefined ? respData.data : respData;
      // Check for backend-level error (e.g., bad file type returns 200 with status: 400 in body)
      if (respData?.status && respData.status >= 400) {
        return {
          ok: false,
          status: respData.status,
          data: null,
          error: { message: respData.message || 'Upload failed' },
        } as ApiResponse<{ project_id: string; file_name: string }>;
      }
      return {
        ok: true,
        status: response.status,
        data: payload,
        error: null,
      } as ApiResponse<{ project_id: string; file_name: string }>;
    } catch (err: unknown) {
      if (axios.isAxiosError(err) && err.response) {
        return {
          ok: false,
          status: err.response.status,
          data: null,
          error: {
            message: err.response.data?.message || 'Upload failed',
          },
        } as ApiResponse<{ project_id: string; file_name: string }>;
      }
      return { ok: false, status: 0, data: null, error: { message: 'Network error' } } as ApiResponse<{ project_id: string; file_name: string }>;
    }
  },

  submitQuestionnaire: (projectId: string, brief: QuestionnaireBrief) =>
    request<{ project_id: string; status: string }>('post', `/api/v1/projects/${projectId}/questionnaire`, brief),

  startPipeline: (projectId: string) =>
    request<{ project_id: string; status: string }>('post', `/api/v1/projects/${projectId}/pipeline/start`),

  getPipelineStatus: async (projectId: string): Promise<ApiResponse<PipelineStatus>> => {
    const resp = await request<Record<string, unknown>>('get', `/api/v1/projects/${projectId}/pipeline/status`);
    if (resp.ok && resp.data) {
      return {
        ...resp,
        data: normalizePipelineStatus(resp.data),
      };
    }
    return resp as unknown as ApiResponse<PipelineStatus>;
  },

  getPipelineResult: async (projectId: string): Promise<ApiResponse<PipelineResult>> => {
    const resp = await request<Record<string, unknown>>('get', `/api/v1/projects/${projectId}/pipeline/result`);
    if (resp.ok && resp.data) {
      const raw = resp.data;
      // The backend result envelope wraps the actual result inside "result" and "final_document"
      const finalDoc = (raw.final_document as string) || '';
      const resultPayload = (raw.result as Record<string, unknown>) || {};
      const reviewFlags = (raw.review_flags as Record<string, unknown>) || {};

      // Build a PipelineResult from the backend data
      const pipelineResult: PipelineResult = {
        title: (resultPayload.title as string) || '',
        content: finalDoc || (resultPayload.final_document as string) || '',
        summary: (resultPayload.summary as string) || undefined,
        tags: (resultPayload.tags as string[]) || undefined,
        concept_graph: resultPayload.concept_graph as PipelineResult['concept_graph'],
        gaps: (resultPayload.gaps as string[]) || undefined,
        review_flags: buildReviewFlags(reviewFlags),
        mermaid_diagrams: (resultPayload.mermaid_diagrams as PipelineResult['mermaid_diagrams']) || undefined,
        metadata: (resultPayload.metadata as PipelineResult['metadata']) || undefined,
      };
      return { ...resp, data: pipelineResult };
    }
    return resp as unknown as ApiResponse<PipelineResult>;
  },

  updateReviewFlag: (projectId: string, flagId: string, action: 'accepted' | 'dismissed' | 'flagged') =>
    request<{ flag_id: string; status: string }>('put', `/api/v1/projects/${projectId}/review/flags/${flagId}`, { action }),

  publishProject: (projectId: string) =>
    request<{ project_id: string; published_url: string }>('post', `/api/v1/projects/${projectId}/publish`),

  regenerateDraft: (projectId: string, instructions?: string, fromStage?: string) =>
    request<{ run_id: string; project_id: string; status: string; from_stage: string; parent_run_id: string }>(
      'post',
      `/api/v1/projects/${projectId}/regenerate`,
      { instructions, from_stage: fromStage || 'drafting' }
    ),

  // ─── OneNote / Microsoft Auth ─────────────────────────────────────────────

  /** Initiate Microsoft OAuth — returns authorization URL to redirect user to */
  connectMicrosoft: (userId: string = 'anonymous') =>
    request<{ auth_url: string; state: string }>('get', `/api/v1/auth/microsoft/login?user_id=${encodeURIComponent(userId)}`),

  /** Exchange OAuth code via the backend callback endpoint (GET with query params) */
  microsoftCallback: (code: string, state?: string) =>
    request<{ user_id: string; provider: string; display_name?: string; email?: string; connected_at: string }>(
      'get',
      `/api/v1/auth/microsoft/callback?code=${encodeURIComponent(code)}${state ? `&state=${encodeURIComponent(state)}` : ''}`
    ),

  /** Check if user has a connected Microsoft account */
  checkMicrosoftConnection: (userId: string = 'anonymous') =>
    request<MicrosoftConnectionStatus>('get', `/api/v1/auth/microsoft/status?user_id=${encodeURIComponent(userId)}`),

  /** Disconnect Microsoft account */
  disconnectMicrosoft: (userId: string = 'anonymous') =>
    request<void>('post', `/api/v1/auth/microsoft/disconnect?user_id=${encodeURIComponent(userId)}`),

  /** List all notebooks from connected OneNote account */
  listNotebooks: (userId: string = 'anonymous') =>
    request<{ notebooks: NotebookInfo[]; count: number }>('get', `/api/v1/onenote/notebooks?user_id=${encodeURIComponent(userId)}`),

  /** List sections in a notebook */
  listSections: (notebookId: string, userId: string = 'anonymous') =>
    request<{ sections: SectionInfo[]; count: number }>('get', `/api/v1/onenote/notebooks/${notebookId}/sections?user_id=${encodeURIComponent(userId)}`),

  /** List pages in a section */
  listPages: (sectionId: string, userId: string = 'anonymous') =>
    request<{ pages: PageInfo[]; count: number }>('get', `/api/v1/onenote/sections/${sectionId}/pages?user_id=${encodeURIComponent(userId)}`),

  /** Import a page into a project */
  importPage: (pageId: string, userId: string = 'anonymous', projectName?: string) =>
    request<{ project_id: string; page_id: string; title: string; block_count: number; image_count: number; source_type: string }>(
      'post',
      `/api/v1/onenote/pages/${pageId}/import`,
      { user_id: userId, project_name: projectName }
    ),

  subscribeToPipelineEvents: (projectId: string, callbacks: PipelineEventCallbacks): EventSource => {
    const url = `${API_BASE_URL}/api/v1/projects/${projectId}/pipeline/events`;
    const eventSource = new EventSource(url);

    eventSource.addEventListener('stage_change', (event) => {
      try {
        const data = JSON.parse(event.data);
        const stage: PipelineStage = {
          id: data.stage || '',
          name: STAGE_DISPLAY_NAMES[data.stage] || data.stage || '',
          status: 'active',
          description: data.message || undefined,
        };
        callbacks.onStageUpdate?.(stage);
      } catch { /* ignore parse errors */ }
    });

    eventSource.addEventListener('complete', (event) => {
      try {
        const data = JSON.parse(event.data);
        const result: PipelineResult = data.result || data;
        callbacks.onComplete?.(result);
      } catch { /* ignore parse errors */ }
    });

    eventSource.addEventListener('error', (event) => {
      try {
        // SSE 'error' can be a MessageEvent or a plain Event
        if (event instanceof MessageEvent && event.data) {
          const data = JSON.parse(event.data);
          callbacks.onError?.(data.message || 'Pipeline error');
        } else {
          callbacks.onError?.('Connection lost');
        }
      } catch {
        callbacks.onError?.('Connection lost');
      }
    });

    eventSource.onerror = () => {
      callbacks.onError?.('Connection lost');
    };

    return eventSource;
  },
};

/**
 * Build ReviewFlag array from the backend's review_flags JSON.
 * Backend stores technical_review and editorial_review objects.
 */
function buildReviewFlags(reviewFlags: Record<string, unknown>): ReviewFlag[] {
  const flags: ReviewFlag[] = [];
  let counter = 0;

  const techReview = reviewFlags.technical_review as Record<string, unknown> | undefined;
  const editReview = reviewFlags.editorial_review as Record<string, unknown> | undefined;

  if (techReview) {
    const issues = (techReview.issues as Array<Record<string, string>>) || [];
    for (const issue of issues) {
      counter++;
      flags.push({
        id: `tech-${counter}`,
        location: issue.location || issue.section || 'General',
        description: issue.description || issue.issue || '',
        severity: (issue.severity as ReviewFlag['severity']) || 'warning',
        suggested_action: issue.suggestion || issue.fix || '',
        status: 'pending',
      });
    }
  }

  if (editReview) {
    const issues = (editReview.issues as Array<Record<string, string>>) || [];
    for (const issue of issues) {
      counter++;
      flags.push({
        id: `edit-${counter}`,
        location: issue.location || issue.section || 'General',
        description: issue.description || issue.issue || '',
        severity: (issue.severity as ReviewFlag['severity']) || 'info',
        suggested_action: issue.suggestion || issue.fix || '',
        status: 'pending',
      });
    }
  }

  return flags;
}

export default api;
