<script setup lang="ts">
/** Core facts and both languages' texts. Disabled as a whole when the place can't be edited right now. */
import { computed, defineAsyncComponent, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CategoryOption, ContentLocale } from '@/types/api'
import AppButton from '@/components/ui/AppButton.vue'
import type { LatLng } from '@/map/geo'
import { CONTENT_LOCALES, type PlaceForm } from '@/utils/placeForm'

const form = defineModel<PlaceForm>({ required: true })
defineProps<{ categories: CategoryOption[]; slugLocked?: boolean; disabled?: boolean }>()
const { t, locale } = useI18n()
const id = useId()
const activeLocale = ref<ContentLocale>('sq')
const LeafletMap = defineAsyncComponent(() => import('@/components/map/LeafletMap.vue'))
const showMap = ref(false)
const point = computed<LatLng | null>(() => {
  const latitude = Number(form.value.latitude)
  const longitude = Number(form.value.longitude)
  return form.value.latitude.trim() &&
    form.value.longitude.trim() &&
    Math.abs(latitude) <= 90 &&
    Math.abs(longitude) <= 180
    ? { latitude, longitude }
    : null
})
function pick(point: LatLng) {
  form.value.latitude = String(point.latitude)
  form.value.longitude = String(point.longitude)
}

const input = 'min-h-11 w-full rounded-md border border-stone-dark bg-white px-3 disabled:bg-limestone-deep'
const area = 'w-full rounded-md border border-stone-dark bg-white px-3 py-2 disabled:bg-limestone-deep'
const label = 'mb-1 block font-medium'
const hint = 'mt-1 text-sm text-walnut-soft'
</script>

<template>
  <fieldset :disabled="disabled" class="space-y-10">
    <section :aria-labelledby="`${id}-details`">
      <h2 :id="`${id}-details`" class="text-xl">{{ t('admin.editor.sections.details') }}</h2>
      <div class="mt-4 grid gap-5 sm:grid-cols-2">
        <div>
          <label :for="`${id}-category`" :class="label">{{ t('admin.editor.fields.category') }}</label>
          <select :id="`${id}-category`" v-model="form.category_id" required :class="input">
            <option value="" disabled />
            <option v-for="c in categories" :key="c.id" :value="c.id">
              {{ locale === 'sq' ? c.name_sq : c.name_en }}
            </option>
          </select>
        </div>
        <div>
          <label :for="`${id}-slug`" :class="label">{{ t('admin.editor.fields.slug') }}</label>
          <input
            :id="`${id}-slug`"
            v-model="form.slug"
            :class="input"
            :disabled="slugLocked || disabled"
            pattern="[a-z0-9]+(-[a-z0-9]+)*"
            maxlength="120"
            :aria-describedby="`${id}-slug-hint`"
          />
          <p :id="`${id}-slug-hint`" :class="hint">
            {{ slugLocked ? t('admin.editor.fields.slugLocked') : t('admin.editor.fields.slugHint') }}
          </p>
        </div>
        <div class="sm:col-span-2">
          <AppButton
            v-if="!disabled"
            variant="secondary"
            :aria-expanded="showMap"
            @click="showMap = !showMap"
          >
            {{ t(showMap ? 'owner.hideMap' : 'owner.openMap') }}
          </AppButton>
          <p v-if="point" class="mt-2 text-sm text-erenik">{{ t('ux.locationSelected') }}</p>
          <LeafletMap
            v-if="showMap && !disabled"
            class="mt-3 h-72 overflow-hidden rounded-lg"
            :markers="[]"
            :selected="null"
            :user="null"
            :label="t('owner.fields.location')"
            you-are-here=""
            picker
            :point="point"
            @point="pick"
          />
          <details v-if="!disabled" class="mt-3">
            <summary class="cursor-pointer text-sm text-erenik">{{ t('ux.advancedLocation') }}</summary>
            <div class="mt-2 grid gap-4 sm:grid-cols-2">
              <div>
                <label :for="`${id}-lat`" :class="label">{{ t('admin.editor.fields.latitude') }}</label>
                <input
                  :id="`${id}-lat`"
                  v-model="form.latitude"
                  inputmode="decimal"
                  :class="input"
                  :aria-describedby="`${id}-coord-hint`"
                />
              </div>
              <div>
                <label :for="`${id}-lng`" :class="label">{{ t('admin.editor.fields.longitude') }}</label>
                <input
                  :id="`${id}-lng`"
                  v-model="form.longitude"
                  inputmode="decimal"
                  :class="input"
                  :aria-describedby="`${id}-coord-hint`"
                />
              </div>
              <p :id="`${id}-coord-hint`" :class="[hint, 'sm:col-span-2 -mt-3']">
                {{ t('admin.editor.fields.coordinatesHint') }}
              </p>
            </div>
          </details>
        </div>
        <div>
          <label :for="`${id}-duration`" :class="label">{{ t('admin.editor.fields.duration') }}</label>
          <input
            :id="`${id}-duration`"
            v-model="form.visit_duration_minutes"
            type="number"
            min="5"
            max="600"
            required
            :class="input"
          />
        </div>
        <div>
          <label :for="`${id}-wheelchair`" :class="label">{{ t('admin.editor.fields.wheelchair') }}</label>
          <select :id="`${id}-wheelchair`" v-model="form.wheelchair_access" :class="input">
            <option v-for="w in ['yes', 'limited', 'no', 'unknown']" :key="w" :value="w">
              {{ t(`wheelchair.${w}`) }}
            </option>
          </select>
        </div>
        <div class="flex items-end gap-6 sm:col-span-2">
          <label class="flex min-h-11 items-center gap-2">
            <input v-model="form.is_free" type="checkbox" class="size-5 accent-erenik" />
            {{ t('admin.editor.fields.isFree') }}
          </label>
          <div v-if="!form.is_free" class="flex-1">
            <label :for="`${id}-fee`" :class="label">{{ t('admin.editor.fields.fee') }}</label>
            <input :id="`${id}-fee`" v-model="form.admission_fee" inputmode="decimal" :class="input" />
          </div>
        </div>
        <div>
          <label :for="`${id}-phone`" :class="label">{{ t('admin.editor.fields.phone') }}</label>
          <input :id="`${id}-phone`" v-model="form.phone" type="tel" :class="input" />
        </div>
        <div>
          <label :for="`${id}-email`" :class="label">{{ t('admin.editor.fields.email') }}</label>
          <input :id="`${id}-email`" v-model="form.email" type="email" :class="input" />
        </div>
        <div class="sm:col-span-2">
          <label :for="`${id}-web`" :class="label">{{ t('admin.editor.fields.website') }}</label>
          <input :id="`${id}-web`" v-model="form.website" type="url" placeholder="https://" :class="input" />
        </div>
        <div class="sm:col-span-2">
          <label :for="`${id}-source`" :class="label">{{
            t('admin.editor.fields.verificationSource')
          }}</label>
          <input
            :id="`${id}-source`"
            v-model="form.verification_source"
            maxlength="500"
            :class="input"
            :aria-describedby="`${id}-source-hint`"
          />
          <p :id="`${id}-source-hint`" :class="hint">{{ t('admin.editor.fields.verificationHint') }}</p>
        </div>
      </div>
    </section>

    <section :aria-labelledby="`${id}-texts`">
      <h2 :id="`${id}-texts`" class="text-xl">{{ t('admin.editor.sections.texts') }}</h2>
      <div role="tablist" class="mt-4 flex gap-1 border-b border-stone">
        <button
          v-for="code in CONTENT_LOCALES"
          :id="`${id}-tab-${code}`"
          :key="code"
          type="button"
          role="tab"
          :aria-selected="activeLocale === code"
          :aria-controls="`${id}-panel-${code}`"
          class="-mb-px min-h-11 border-b-2 px-4 font-medium"
          :class="activeLocale === code ? 'border-erenik text-erenik' : 'border-transparent text-walnut-soft'"
          @click="activeLocale = code"
        >
          {{ t(`language.${code}`) }}
        </button>
      </div>
      <div
        v-for="code in CONTENT_LOCALES"
        v-show="activeLocale === code"
        :id="`${id}-panel-${code}`"
        :key="code"
        role="tabpanel"
        :aria-labelledby="`${id}-tab-${code}`"
        :lang="code"
        class="mt-5 space-y-5"
      >
        <div>
          <label :for="`${id}-${code}-name`" :class="label">{{ t('admin.editor.fields.name') }}</label>
          <input
            :id="`${id}-${code}-name`"
            v-model="form.translations[code].name"
            maxlength="200"
            :class="input"
          />
        </div>
        <div>
          <label :for="`${id}-${code}-short`" :class="label">{{
            t('admin.editor.fields.shortDescription')
          }}</label>
          <textarea
            :id="`${id}-${code}-short`"
            v-model="form.translations[code].short_description"
            rows="2"
            maxlength="300"
            :class="area"
            :aria-describedby="`${id}-${code}-short-hint`"
          />
          <p :id="`${id}-${code}-short-hint`" :class="hint">{{ t('admin.editor.fields.shortHint') }}</p>
        </div>
        <div>
          <label :for="`${id}-${code}-desc`" :class="label">{{ t('admin.editor.fields.description') }}</label>
          <textarea
            :id="`${id}-${code}-desc`"
            v-model="form.translations[code].description"
            rows="7"
            :class="area"
          />
        </div>
        <div>
          <label :for="`${id}-${code}-history`" :class="label">{{ t('admin.editor.fields.history') }}</label>
          <textarea
            :id="`${id}-${code}-history`"
            v-model="form.translations[code].history"
            rows="5"
            :class="area"
          />
        </div>
        <div class="grid gap-5 sm:grid-cols-2">
          <div class="sm:col-span-2">
            <label :for="`${id}-${code}-address`" :class="label">{{
              t('admin.editor.fields.address')
            }}</label>
            <input
              :id="`${id}-${code}-address`"
              v-model="form.translations[code].address"
              maxlength="300"
              :class="input"
            />
          </div>
          <div>
            <label :for="`${id}-${code}-price`" :class="label">{{
              t('admin.editor.fields.priceNotes')
            }}</label>
            <textarea
              :id="`${id}-${code}-price`"
              v-model="form.translations[code].price_notes"
              rows="2"
              maxlength="500"
              :class="area"
            />
          </div>
          <div>
            <label :for="`${id}-${code}-access`" :class="label">{{
              t('admin.editor.fields.accessibilityNotes')
            }}</label>
            <textarea
              :id="`${id}-${code}-access`"
              v-model="form.translations[code].accessibility_notes"
              rows="2"
              maxlength="1000"
              :class="area"
            />
          </div>
          <div class="sm:col-span-2">
            <label :for="`${id}-${code}-opening`" :class="label">{{
              t('admin.editor.fields.openingNotes')
            }}</label>
            <input
              :id="`${id}-${code}-opening`"
              v-model="form.translations[code].opening_notes"
              maxlength="500"
              :class="input"
            />
          </div>
        </div>
      </div>
    </section>
  </fieldset>
</template>
