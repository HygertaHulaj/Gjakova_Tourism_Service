import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, nextTick, ref } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import EventTimeField from '@/components/admin/EventTimeField.vue'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { useUnsavedChanges } from '@/composables/useUnsavedChanges'
import { i18n, setLocale } from '@/i18n'
import { ApiError } from '@/services/http'
import ConfirmationHost from './ConfirmationHost.vue'
import ErrorState from './ErrorState.vue'
import NotificationHost from './NotificationHost.vue'

const notifications = useNotifications()

afterEach(() => {
  for (const notice of notifications.notices) notifications.dismiss(notice.id)
  vi.useRealTimers()
  setLocale('en')
})

describe('shared feedback', () => {
  it('deduplicates notices and distinguishes announcements from sticky alerts', async () => {
    vi.useFakeTimers()
    setLocale('en')
    const wrapper = mount(NotificationHost, { global: { plugins: [i18n] } })
    notifications.notify('success', 'Changes saved.')
    notifications.notify('success', 'Changes saved.')
    notifications.notify('error', 'Please try again.')
    await nextTick()
    expect(wrapper.findAll('[role=status]')).toHaveLength(1)
    expect(wrapper.get('[role=alert]').text()).toBe('Please try again.')
    vi.advanceTimersByTime(6500)
    await nextTick()
    expect(wrapper.find('[role=status]').exists()).toBe(false)
    await wrapper.get('button[aria-label="Dismiss notification"]').trigger('click')
    expect(wrapper.find('[role=alert]').exists()).toBe(false)
    wrapper.unmount()
  })

  it('gives a localized retry prompt and translates known validation details', async () => {
    setLocale('en')
    const error = new ApiError('unknown_raw_code', 'Internal stack trace', 500, 'private-request-id')
    const wrapper = mount(ErrorState, { props: { error, retryable: true }, global: { plugins: [i18n] } })
    expect(wrapper.text()).toContain('contact the municipal tourism office')
    expect(wrapper.text()).not.toMatch(/unknown_raw_code|Internal stack trace|private-request-id/)
    setLocale('sq')
    await wrapper.setProps({
      error: new ApiError('weak_password', '', 422, 'private-request-id', [
        'Use at least 14 characters.',
        'Use at most 72 bytes.',
        'Internal stack trace',
      ]),
    })
    expect(wrapper.text()).toContain('Përdor së paku 14 karaktere.')
    expect(wrapper.text()).toContain('Përdor një fjalëkalim më të shkurtër.')
    expect(wrapper.text()).not.toMatch(/72 bytes|Internal stack trace|private-request-id/)
    wrapper.unmount()
  })

  it('requires explicit confirmation before leaving an unsaved form', async () => {
    setLocale('en')
    const Editor = defineComponent({
      setup() {
        useUnsavedChanges(ref(true))
        return () => 'Editing'
      },
    })
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', component: Editor },
        { path: '/next', component: { template: '<p>Next</p>' } },
      ],
    })
    await router.push('/')
    const wrapper = mount(
      { components: { ConfirmationHost }, template: '<RouterView /><ConfirmationHost />' },
      {
        global: { plugins: [i18n, router] },
      },
    )
    const leave = router.push('/next')
    await flushPromises()
    expect(wrapper.get('dialog').text()).toContain('Unsaved changes')
    expect(router.currentRoute.value.path).toBe('/')
    await wrapper.get('dialog button').trigger('click')
    await leave
    expect(router.currentRoute.value.path).toBe('/')
    const discard = router.push('/next')
    await flushPromises()
    await wrapper.findAll('dialog button')[1]!.trigger('click')
    await discard
    expect(router.currentRoute.value.path).toBe('/next')
    expect(useConfirmation().pending.value).toBeNull()
    wrapper.unmount()
  })

  it('validates skipped hours and requires a choice when a local event time repeats', async () => {
    const wrapper = mount(EventTimeField, {
      props: { label: 'Starts', timezone: 'Europe/Belgrade', modelValue: '' },
      global: { plugins: [i18n] },
    })
    await wrapper.get('input').setValue('2027-03-28T02:30')
    expect(wrapper.get('input').attributes('aria-invalid')).toBe('true')
    await wrapper.get('input').setValue('2027-10-31T02:30')
    const options = wrapper.findAll('select option')
    expect(options).toHaveLength(3)
    await wrapper.get('select').setValue(options[2]!.attributes('value'))
    expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual(['2027-10-31T01:30:00.000Z'])
    wrapper.unmount()
  })
})
