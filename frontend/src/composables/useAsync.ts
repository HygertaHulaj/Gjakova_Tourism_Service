/** Loading / error / data state for one async call, with a retry. Errors are normalised to ApiError. */
import { ref, shallowRef, type Ref, type ShallowRef } from 'vue'
import { ApiError, toApiError } from '@/services/http'

export interface AsyncState<T> {
  data: ShallowRef<T | null>
  error: Ref<ApiError | null>
  loading: Ref<boolean>
  run: () => Promise<void>
}

export function useAsync<T>(load: () => Promise<T>, { immediate = true } = {}): AsyncState<T> {
  const data = shallowRef<T | null>(null)
  const error = ref<ApiError | null>(null)
  const loading = ref(false)
  let generation = 0

  async function run(): Promise<void> {
    const mine = ++generation // a newer call wins if they overlap (e.g. fast language switching)
    loading.value = true
    error.value = null
    try {
      const result = await load()
      if (mine === generation) data.value = result
    } catch (caught) {
      if (mine === generation) error.value = toApiError(caught)
    } finally {
      if (mine === generation) loading.value = false
    }
  }

  if (immediate) void run()
  return { data, error, loading, run }
}
