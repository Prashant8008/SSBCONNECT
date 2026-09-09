import { isAxiosError } from 'axios';
interface ErrorData { detail?: string; [field: string]: string | string[] | undefined }
export function toApiError(error: unknown): { response?: { data: ErrorData } } {
  if (!isAxiosError(error) || !error.response || typeof error.response.data !== 'object' || error.response.data === null) return {};
  const data: ErrorData = {};
  for (const [key, value] of Object.entries(error.response.data)) {
    if (typeof value === 'string') data[key] = value;
    else if (key !== 'detail' && Array.isArray(value) && value.every(item => typeof item === 'string')) data[key] = value;
  }
  return { response: { data } };
}
