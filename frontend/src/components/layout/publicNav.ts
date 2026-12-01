import { CalendarDays, Compass, Map, MessageCircleQuestionMark, Route } from 'lucide-vue-next'
import type { Component } from 'vue'

/** The visitor sections, shared by the desktop header and the mobile bottom bar. */
export const PUBLIC_NAV: { name: string; labelKey: string; icon: Component }[] = [
  { name: 'explore', labelKey: 'nav.explore', icon: Compass },
  { name: 'events', labelKey: 'events.nav', icon: CalendarDays },
  { name: 'map', labelKey: 'nav.map', icon: Map },
  { name: 'plan', labelKey: 'nav.plan', icon: Route },
  { name: 'ask', labelKey: 'nav.ask', icon: MessageCircleQuestionMark },
]
