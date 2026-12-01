<script setup lang="ts">
/** Opening hours as a week table (today highlighted, in the municipality's time zone) plus upcoming special dates. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { PlaceDetail } from '@/types/api'
import { formatDate, groupByWeekday, hhmm, weekdayIn } from '@/utils/format'

const props = defineProps<{ hours: PlaceDetail['opening_hours']; now?: Date }>()
const { t, locale } = useI18n()

const days = computed(() => groupByWeekday(props.hours.weekly))
const today = computed(() => weekdayIn(props.hours.timezone, props.now))
</script>

<template>
  <div>
    <p v-if="hours.mode !== 'regular'" class="font-medium">{{ t(`hoursMode.${hours.mode}`) }}</p>

    <table v-else class="w-full text-left">
      <caption class="sr-only">
        {{
          t('place.hours')
        }}
      </caption>
      <tbody>
        <tr
          v-for="(slots, weekday) in days"
          :key="weekday"
          :class="weekday === today ? 'bg-erenik-light font-medium' : ''"
          :aria-current="weekday === today ? 'date' : undefined"
        >
          <th scope="row" class="py-1 pr-4 pl-2 font-normal" :class="weekday === today ? 'font-medium' : ''">
            {{ t(`weekdays.${weekday}`) }}
            <span v-if="weekday === today" class="sr-only">({{ t('place.today') }})</span>
          </th>
          <td class="py-1 pr-2 text-right tabular-nums">
            <template v-if="slots.length">
              <span v-for="(slot, i) in slots" :key="i" class="block">
                {{ hhmm(slot.opens_at) }}–{{ hhmm(slot.closes_at) }}
              </span>
            </template>
            <span v-else class="text-walnut-soft">{{ t('place.closed') }}</span>
          </td>
        </tr>
      </tbody>
    </table>

    <p v-if="hours.notes" class="mt-2 text-sm text-walnut-soft">{{ hours.notes }}</p>

    <div v-if="hours.exceptions.length" class="mt-4">
      <h3 class="font-sans text-base font-medium">{{ t('place.specialDates') }}</h3>
      <ul class="mt-1 space-y-1 text-sm">
        <li v-for="e in hours.exceptions" :key="e.date">
          <span class="font-medium">{{ formatDate(e.date, locale) }}:</span>
          {{ e.is_closed ? t('place.closed') : `${hhmm(e.opens_at)}–${hhmm(e.closes_at)}` }}
          <span v-if="e.note" class="text-walnut-soft">({{ e.note }})</span>
        </li>
      </ul>
    </div>
  </div>
</template>
