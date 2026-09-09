export interface StoryEvaluation extends Record<string, unknown> {
  theme: string;
  characters: string;
  feedback: string;
  revised_story: string;
  transcribed_story?: string;
  olq_scores: Record<string, number>;
}
export interface BatchEvaluation extends Record<string, unknown> {
  overall_score: number;
  feedback: string;
  positive_count?: number;
  olq_highlights?: Record<string, number>;
  tips?: string[];
  sample_improvements?: string[];
  item_feedback: { prompt: string; response: string; rating: string; comment: string }[];
}
