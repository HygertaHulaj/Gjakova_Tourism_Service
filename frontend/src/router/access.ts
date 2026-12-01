/** Permission groups shared by routes and navigation (display only; the API enforces access). */

/** Anyone who works on place content may open the place screens; what they may change is decided per place. */
export const CONTENT_PERMISSIONS = ['places.edit', 'places.review', 'media.manage']
/** Knowledge documents for the visitor assistant: editors, approvers, and administrators (read and test). */
export const KNOWLEDGE_PERMISSIONS = ['places.edit', 'places.review', 'ai.manage']
