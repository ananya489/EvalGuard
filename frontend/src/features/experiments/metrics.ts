export type MetricCategory = 'Deterministic' | 'Semantic' | 'LLM-as-a-Judge' | 'Operational'
export interface MetricDef { key: string; label: string; category: MetricCategory; description: string; requiresContext?: boolean; judge?: boolean; threshold?: { unit: string; default: number; step: number } }
const score = (d: number) => ({ unit: 'score 0-1', default: d, step: 0.05 })
export const METRICS: MetricDef[] = [
  { key: 'exact_match', label: 'Exact Match', category: 'Deterministic', description: 'Output equals expected output exactly.', threshold: score(0.5) },
  { key: 'precision', label: 'Precision', category: 'Deterministic', description: 'Token-level precision against the reference.', threshold: score(0.7) },
  { key: 'recall', label: 'Recall', category: 'Deterministic', description: 'Token-level recall against the reference.', threshold: score(0.7) },
  { key: 'f1', label: 'F1 Score', category: 'Deterministic', description: 'Harmonic mean of precision and recall.', threshold: score(0.7) },
  { key: 'json_validity', label: 'JSON Validity', category: 'Deterministic', description: 'Output parses as valid JSON.', threshold: score(0.95) },
  { key: 'schema_validation', label: 'Schema Validation', category: 'Deterministic', description: 'Output conforms to a JSON schema.', threshold: score(0.95) },
  { key: 'semantic_similarity', label: 'Semantic Similarity', category: 'Semantic', description: 'Embedding similarity to the reference.', threshold: score(0.75) },
  { key: 'correctness', label: 'Correctness', category: 'LLM-as-a-Judge', description: 'Judge rates factual agreement with the reference.', judge: true, threshold: score(0.7) },
  { key: 'relevance', label: 'Relevance', category: 'LLM-as-a-Judge', description: 'Judge rates how relevant the answer is.', judge: true, threshold: score(0.7) },
  { key: 'completeness', label: 'Completeness', category: 'LLM-as-a-Judge', description: 'Judge rates coverage of key points.', judge: true, threshold: score(0.7) },
  { key: 'faithfulness', label: 'Faithfulness', category: 'LLM-as-a-Judge', description: 'Answer is grounded in the supplied context.', judge: true, requiresContext: true, threshold: score(0.8) },
  { key: 'instruction_following', label: 'Instruction Following', category: 'LLM-as-a-Judge', description: 'Judge rates adherence to instructions.', judge: true, threshold: score(0.7) },
  { key: 'latency', label: 'Latency', category: 'Operational', description: 'Time to response.', threshold: { unit: 'max ms', default: 2000, step: 100 } },
  { key: 'token_usage', label: 'Token Usage', category: 'Operational', description: 'Prompt plus completion tokens.' },
  { key: 'cost', label: 'Estimated Cost', category: 'Operational', description: 'Estimated API cost per run.', threshold: { unit: 'max USD', default: 1, step: 0.1 } },
  { key: 'error_rate', label: 'Error Rate', category: 'Operational', description: 'Share of failed requests.', threshold: { unit: 'max ratio', default: 0.02, step: 0.01 } },
]
export const CATEGORIES: MetricCategory[] = ['Deterministic', 'Semantic', 'LLM-as-a-Judge', 'Operational']
export const DEFAULT_METRICS = ['correctness', 'relevance', 'completeness', 'semantic_similarity', 'f1', 'latency', 'token_usage', 'cost', 'error_rate']
