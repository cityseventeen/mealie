<template>
  <v-card
    :to="`/circles/recipes/${recipe.id}`"
    height="100%"
    class="d-flex flex-column"
  >
    <CircleRecipeImage :recipe="recipe" />
    <v-card-title class="text-wrap">
      {{ recipe.name }}
    </v-card-title>
    <v-card-subtitle class="pb-3">
      {{ recipe.isMine ? $t("circles.you") : recipe.ownerName }}
    </v-card-subtitle>
    <v-card-text v-if="labels.length" class="d-flex flex-wrap ga-1 mt-auto flex-grow-0">
      <v-chip v-for="label in labels" :key="label" size="small">
        {{ label }}
      </v-chip>
    </v-card-text>
  </v-card>
</template>

<script setup lang="ts">
import CircleRecipeImage from "./CircleRecipeImage.vue";
import type { CircleRecipeSummary } from "~/lib/api/types/circles";

const props = defineProps<{ recipe: CircleRecipeSummary }>();

const labels = computed(() => [...props.recipe.categories, ...props.recipe.tags].slice(0, 3));
</script>
