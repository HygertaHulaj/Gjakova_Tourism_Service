/** Locale-aware links for public pages: `to('explore')` → /sq/explore or /en/explore. */
import { computed } from 'vue'
import { useRoute, useRouter, type RouteLocationNamedRaw, type RouteLocationRaw } from 'vue-router'
import { currentLocale, isSupportedLocale, setLocale, type AppLocale } from '@/i18n'

export function useLocaleRoute() {
  const route = useRoute()
  const router = useRouter()

  const locale = computed<AppLocale>(() =>
    isSupportedLocale(route.params.locale) ? route.params.locale : currentLocale(),
  )

  function to(name: string, params: Record<string, string> = {}): RouteLocationNamedRaw {
    return { name, params: { ...params, locale: locale.value } }
  }

  /** Same page in another language (public pages), or just the interface language (admin pages). */
  async function switchLocale(next: AppLocale): Promise<void> {
    if (isSupportedLocale(route.params.locale)) {
      await router.push({ ...route, params: { ...route.params, locale: next } } as RouteLocationRaw)
    } else {
      setLocale(next)
    }
  }

  return { locale, to, switchLocale }
}
