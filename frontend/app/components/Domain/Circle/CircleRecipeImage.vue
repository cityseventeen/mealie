<template>
  <v-img
    v-if="recipe.image && !failed"
    :src="imageUrl"
    :alt="recipe.name"
    :height="height"
    cover
    @error="failed = true"
  />
  <div
    v-else
    class="d-flex align-center justify-center"
    :style="{ height: `${height}px` }"
  >
    <v-icon color="primary" size="100">
      {{ $globals.icons.primary }}
    </v-icon>
  </div>
</template>

<script setup lang="ts">
import { useCirclesApi } from "~/composables/use-circles";
import type { CircleRecipeSummary } from "~/lib/api/types/circles";

interface Props {
  recipe: CircleRecipeSummary;
  height?: number;
  large?: boolean;
}
const props = withDefaults(defineProps<Props>(), {
  height: 200,
  large: false,
});

const { $config } = useNuxtApp();
const api = useCirclesApi();
const failed = ref(false);

// The session cookie goes along with the request, and the server checks on every one that the recipe is still shared
const imageUrl = computed(() => {
  const url = api.getImageUrl(props.recipe.id, props.large ? "original" : "min-original");
  return `${$config.public.SUB_PATH}${url}`.replace("//", "/") + `?version=${props.recipe.image}`;
});
</script>
