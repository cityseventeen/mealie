<template>
  <div v-if="circlesEnabled && sharing">
    <v-card-text v-if="sharing.copiedFrom" class="pb-0 text-medium-emphasis">
      {{ $t("circles.copied-from", {
        owner: sharing.copiedFrom.owner,
        recipe: sharing.copiedFrom.name,
        circle: sharing.copiedFrom.circle,
      }) }}
    </v-card-text>
    <template v-if="sharing.canShare">
      <v-card-title class="pb-0">
        {{ $t("circles.share-with-circles") }}
      </v-card-title>
      <v-card-text>
        <p class="text-medium-emphasis">
          {{ $t("circles.share-with-circles-description") }}
        </p>
        <p v-if="!circles.length" class="mt-2">
          {{ $t("circles.not-in-a-circle") }}
          <nuxt-link to="/circles" class="text-primary">
            {{ $t("circles.new-circle") }}
          </nuxt-link>
        </p>
        <v-checkbox
          v-for="circle in circles"
          :key="circle.id"
          :model-value="!!shareIn(circle.id)"
          :disabled="busy === circle.id"
          density="comfortable"
          color="primary"
          hide-details
          @update:model-value="toggle(circle)"
        >
          <template #label>
            <span>
              {{ circle.name }}
              <span class="text-medium-emphasis">
                · {{ $t("circles.members-count", { count: circle.memberCount }, circle.memberCount) }}
              </span>
            </span>
          </template>
        </v-checkbox>
      </v-card-text>
    </template>
    <v-divider />
    <v-card-title class="pb-0">
      {{ $t("circles.public-link") }}
    </v-card-title>
    <v-card-text class="pb-0 text-medium-emphasis">
      {{ $t("circles.public-link-description") }}
    </v-card-text>
  </div>
</template>

<script setup lang="ts">
import { circlesEnabled, useCircleErrors, useCirclesApi } from "~/composables/use-circles";
import { alert } from "~/composables/use-toast";
import type { CircleSummary, RecipeCircles } from "~/lib/api/types/circles";

const props = defineProps<{ recipeId: string }>();

const i18n = useI18n();
const api = useCirclesApi();
const { showCircleError } = useCircleErrors();

const circles = ref<CircleSummary[]>([]);
const sharing = ref<RecipeCircles>();
const busy = ref("");

function shareIn(circleId: string) {
  return sharing.value?.shares.find(share => share.circleId === circleId);
}

async function refresh() {
  const { data } = await api.getRecipeCircles(props.recipeId);
  sharing.value = data ?? undefined;
}

async function toggle(circle: CircleSummary) {
  busy.value = circle.id;
  const share = shareIn(circle.id);
  const { error } = share
    ? await api.deleteShare(share.id)
    : await api.shareRecipe(circle.id, props.recipeId);
  if (error) {
    showCircleError(error);
  }
  else {
    alert.success(i18n.t(share ? "circles.no-longer-shared-with" : "circles.shared-with", { name: circle.name }));
  }
  await refresh();
  busy.value = "";
}

onMounted(async () => {
  if (circlesEnabled.value) {
    const [all] = await Promise.all([api.getAll(), refresh()]);
    circles.value = all.data ?? [];
  }
});
</script>
