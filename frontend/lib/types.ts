// ── Query type ────────────────────────────────────────────────────────────────
// null is included because store initialises currentQueryType to null
export type QueryType =
  | "methodology"
  | "findings"
  | "gap_analysis"
  | "comparison"
  | "simple"
  | "general"
  | "greeting"
  | "invalid"
  | null;

// ── Citation ──────────────────────────────────────────────────────────────────
export type Citation = {
  id:           number;
  source:       string;
  paper_name:   string;
  title:        string;
  authors:      string;
  year:         number | null;
  page:         number | null;
  section:      string | null;
  text_preview: string;
  doc_type:     string;
};

// ── Analysis rows ─────────────────────────────────────────────────────────────
export type MethodologyRow = {
  method:    string;
  paper_id:  string;
  citation?: number;
};

export type FindingRow = {
  finding:   string;
  paper_id:  string;
  citation?: number;
};

export type GapItem = {
  type:            string;
  description:     string;
  paper_id:        string;
  papers_missing?: string[];
};

// ── Message ───────────────────────────────────────────────────────────────────
export type Message = {
  id:                 string;
  role:               "user" | "assistant";
  content:            string;
  query_type?:        QueryType;
  citations?:         Citation[];
  methodologies?:     MethodologyRow[];
  findings?:          FindingRow[];
  gaps?:              GapItem[];
  suggested_queries?: string[];
  timestamp?:         Date;
  isLoading?:         boolean;
  isBookmarked?:      boolean;
};

// ── Bookmark ──────────────────────────────────────────────────────────────────
export type Bookmark = {
  id:        string;
  messageId: string;
  content:   string;
  title:     string;
  timestamp: Date;
};

// ── Papers ────────────────────────────────────────────────────────────────────
export type StoredPaper = {
  paper_id:    string;
  filename:    string;
  title?:      string | null;
  authors?:    string[] | null;
  year?:       number | null;
  indexed?:    boolean;
  indexed_at?: string | null;
  status?:     string;
  chunks?:     number;
};

export type ApiPaper = {
  id:           number;
  filename:     string;
  title:        string | null;
  authors:      string[] | null;
  year:         number | null;
  abstract?:    string | null;
  indexed:      boolean;
  indexed_at?:  string | null;   // ← add this line
  uploaded_at?: string | null;
};

// ── Indexing ──────────────────────────────────────────────────────────────────
export type IndexingProgressItem = {
  filename:          string;
  paper_id?:         string;
  status:            "pending" | "indexing" | "uploading" | "done" | "complete" | "error";
  progress?:         number;
  message?:          string;
  chunks?:           number;
  chunks_created?:   number;
  parents_created?:  number;
  raptor_summaries?: number;
};


// ── Health ────────────────────────────────────────────────────────────────────
export type HealthStatus = {
  status:   string;
  postgres: string;
  rag:      boolean;
  agents:   string;
};

// ── Upload ────────────────────────────────────────────────────────────────────
export type UploadResult = {
  paper_id:  number;
  filename:  string;
  chunks:    number;
  parents:   number;
  raptor:    number;
  images:    number;
  tables:    number;
  metadata:  Record<string, unknown>;
};

// ── Stats ─────────────────────────────────────────────────────────────────────
export type Stats = {
  chunks:  number;
  parents: number;
  raptor:  number;
  images:  number;
  tables:  number;
};

// ── Chat API response ─────────────────────────────────────────────────────────
export type ChatResponse = {
  session_id: string;
  orchestrator: {
    query_type:          QueryType;
    scope:               string;
    paper_ids:           string[];
    use_web:             boolean;
    needs_discovery:     boolean;
    valid:               boolean;
    warnings:            string[];
    paper_registry:      StoredPaper[];
    retrieval_strategy:  string;
    is_followup:         boolean;
  };
  rag: {
    answer:      string;
    citations:   Citation[];
    num_sources: number;
  };
  discovery: {
    methodologies:     MethodologyRow[] | Record<string, MethodologyRow[]>;
    findings:          FindingRow[]     | Record<string, FindingRow[]>;
    gaps:              GapItem[]        | Record<string, GapItem[]>;
    suggested_queries: string[];
  };
};