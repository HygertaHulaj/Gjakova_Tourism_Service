import type {
  DocumentAction,
  ExtractedText,
  KnowledgeDocument,
  KnowledgeDocumentIn,
  KnowledgeHit,
} from '@/types/api'
import { http } from './http'

/** Staff API for the assistant's verified documents (ADR-41). */
export const knowledgeApi = {
  async list(): Promise<KnowledgeDocument[]> {
    return (await http.get<KnowledgeDocument[]>('/admin/knowledge/documents')).data
  },
  async create(body: KnowledgeDocumentIn): Promise<KnowledgeDocument> {
    return (await http.post<KnowledgeDocument>('/admin/knowledge/documents', body)).data
  },
  async update(id: string, body: KnowledgeDocumentIn): Promise<KnowledgeDocument> {
    return (await http.put<KnowledgeDocument>(`/admin/knowledge/documents/${id}`, body)).data
  },
  async act(id: string, action: DocumentAction): Promise<KnowledgeDocument> {
    return (await http.post<KnowledgeDocument>(`/admin/knowledge/documents/${id}/workflow`, { action })).data
  },
  async extract(file: File): Promise<ExtractedText> {
    const form = new FormData()
    form.append('file', file)
    return (await http.post<ExtractedText>('/admin/knowledge/extract', form, { timeout: 60_000 })).data
  },
  async search(q: string, lang: 'sq' | 'en'): Promise<KnowledgeHit[]> {
    return (await http.get<KnowledgeHit[]>('/admin/knowledge/search', { params: { q, lang } })).data
  },
}
