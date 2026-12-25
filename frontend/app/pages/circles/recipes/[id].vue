<template>
  <v-container v-if="recipe" class="circle-recipe">
    <BaseDialog
      v-model="removeDialog"
      :title="$t('circles.remove-from-circle')"
      :icon="$globals.icons.alertCircle"
      color="warning"
      can-confirm
      @confirm="removeFromCircle"
    >
      <v-card-text>
        {{ $t("circles.remove-from-circle-confirmation", { recipe: recipe.name, circle: recipe.circleName }) }}
      </v-card-text>
    </BaseDialog>

    <v-btn
      :to="`/circles/${recipe.circleId}`"
      variant="text"
      class="px-1 d-print-none"
      :prepend-icon="$globals.icons.back"
    >
      {{ recipe.circleName }}
    </v-btn>

    <v-row class="mt-1">
      <v-col v-if="recipe.image" cols="12" md="6">
        <CircleRecipeImage :recipe="recipe" :height="360" large />
      </v-col>
      <v-col cols="12" :md="recipe.image ? 6 : 12">
        <h1 class="text-h4">
          {{ recipe.name }}
        </h1>
        <p class="text-medium-emphasis mb-3">
          {{ recipe.isMine
            ? $t("circles.shared-by-you-in", { circle: recipe.circleName })
            : $t("circles.shared-by-in", { name: recipe.ownerName, circle: recipe.circleName }) }}
        </p>
        <SafeMarkdown :source="recipe.description" />
        <RecipeTimeCard
          class="my-4"
          :prep-time="recipe.prepTime"
          :total-time="recipe.totalTime"
          :perform-time="recipe.performTime"
          :prep-time-seconds="recipe.prepTimeSeconds"
          :total-time-seconds="recipe.totalTimeSeconds"
          :perform-time-seconds="recipe.performTimeSeconds"
        />
        <p v-if="yieldText">
          {{ yieldText }}
        </p>
        <div class="d-flex flex-wrap ga-1 my-3">
          <v-chip v-for="label in [...recipe.categories, ...recipe.tags]" :key="label" size="small">
            {{ label }}
          </v-chip>
        </div>
        <div class="d-flex flex-wrap ga-2 d-print-none">
          <BaseButton
            v-if="recipe.myRecipe"
            color="primary"
            :to="`/g/${groupSlug}/r/${recipe.myRecipe}`"
          >
            <template #icon>
              {{ $globals.icons.primary }}
            </template>
            {{ recipe.isMine ? $t("circles.open-my-recipe") : $t("circles.open-my-copy") }}
          </BaseButton>
          <BaseButton
            v-else
            color="primary"
            :loading="copying"
            @click="saveCopy"
          >
            <template #icon>
              {{ $globals.icons.duplicate }}
            </template>
            {{ $t("circles.save-copy") }}
          </BaseButton>
          <BaseButton secondary color="info" @click="download(api.getPdfUrl(recipe.id), `${recipe.name}.pdf`)">
            <template #icon>
              {{ $globals.icons.filePDF }}
            </template>
            {{ $t("recipe.download-pdf") }}
          </BaseButton>
          <BaseButton
            v-if="recipe.canRemove"
            secondary
            color="error"
            @click="removeDialog = true"
          >
            <template #icon>
              {{ $globals.icons.minusCircle }}
            </template>
            {{ $t("circles.remove-from-circle") }}
          </BaseButton>
        </div>
        <p v-if="!recipe.isMine" class="text-caption text-medium-emphasis mt-2 d-print-none">
          {{ $t("circles.read-only") }}
        </p>
      </v-col>
    </v-row>

    <v-divider class="my-4" />
    <v-row>
      <v-col cols="12" md="4">
        <RecipeScaleEditButton
          v-if="canScale"
          v-model.number="scale"
          class="mb-3"
          :recipe-servings="recipe.recipeServings || recipe.recipeYieldQuantity || 1"
          edit-scale
        />
        <RecipeIngredients :value="ingredients" :scale="scale" />
        <template v-if="recipe.tools.length">
          <h2 class="mt-6 text-h5 font-weight-medium opacity-80">
            {{ $t("tool.required-tools") }}
          </h2>
          <ul class="pl-5 mt-2">
            <li v-for="tool in recipe.tools" :key="tool">
              {{ tool }}
            </li>
          </ul>
        </template>
        <RecipeNutrition v-if="recipe.nutrition" :model-value="recipe.nutrition" :edit="false" class="mt-6" />
      </v-col>
      <v-col cols="12" md="8">
        <h2 v-if="recipe.steps.length" class="mt-1 mb-2 text-h5 font-weight-medium opacity-80">
          {{ $t("recipe.instructions") }}
        </h2>
        <template v-for="(step, index) in recipe.steps" :key="index">
          <h3 v-if="step.title" class="mt-4 mb-2">
            {{ step.title }}
          </h3>
          <v-card class="mb-3">
            <v-card-title>{{ step.summary || $t("recipe.step-index", { step: index + 1 }) }}</v-card-title>
            <v-card-text class="text-body-1">
              <SafeMarkdown :source="step.text" />
            </v-card-text>
          </v-card>
        </template>
        <RecipeNotes :model-value="recipe.notes" :edit="false" />
        <v-btn
          v-if="isHttpUrl(recipe.sourceUrl)"
          :href="recipe.sourceUrl ?? undefined"
          target="_blank"
          rel="noopener noreferrer"
          variant="flat"
          color="secondary-darken-1"
          size="small"
          class="mt-4 d-print-none"
        >
          {{ $t("recipe.original-url") }}
        </v-btn>
      </v-col>
    </v-row>
  </v-container>
</template>

<script setup lang="ts">
import CircleRecipeImage from "~/components/Domain/Circle/CircleRecipeImage.vue";
import RecipeIngredients from "~/components/Domain/Recipe/RecipeIngredients.vue";
import RecipeNotes from "~/components/Domain/Recipe/RecipeNotes.vue";
import RecipeNutrition from "~/components/Domain/Recipe/RecipeNutrition.vue";
import RecipeScaleEditButton from "~/components/Domain/Recipe/RecipeScaleEditButton.vue";
import RecipeTimeCard from "~/components/Domain/Recipe/RecipeTimeCard.vue";
import { useDownloader } from "~/composables/api/use-downloader";
import { useCircleErrors, useCirclesApi } from "~/composables/use-circles";
import { alert } from "~/composables/use-toast";
import { isHttpUrl } from "~/lib/validators";
import type { CircleRecipeOut } from "~/lib/api/types/circles";
import type { RecipeIngredient } from "~/lib/api/types/recipe";

definePageMeta({
  middleware: ["auth"],
});

const i18n = useI18n();
const route = useRoute();
const router = useRouter();
const auth = useMealieAuth();
const api = useCirclesApi();
const download = useDownloader();
const { showCircleError } = useCircleErrors();
const groupSlug = computed(() => auth.user.value?.groupSlug ?? "");

const recipe = ref<CircleRecipeOut>();
const scale = ref(1);
const copying = ref(false);
const removeDialog = ref(false);

useSeoMeta({
  title: () => recipe.value?.name ?? "",
});

// A circle leaves out the ids and settings of the owner's foods and units. The list only shows their names.
const ingredients = computed(() => (recipe.value?.ingredients ?? []) as unknown as RecipeIngredient[]);
const canScale = computed(() => ingredients.value.some(({ food, unit }) => food || unit));
const yieldText = computed(() => {
  if (!recipe.value) {
    return "";
  }
  const { recipeServings, recipeYieldQuantity, recipeYield } = recipe.value;
  return [
    recipeServings ? `${i18n.t("recipe.servings")}: ${recipeServings}` : "",
    [recipeYieldQuantity || "", recipeYield ?? ""].join(" ").trim(),
  ].filter(Boolean).join(" · ");
});

async function saveCopy() {
  if (!recipe.value) {
    return;
  }
  copying.value = true;
  const { data, error } = await api.copyShare(recipe.value.id);
  copying.value = false;
  if (!data) {
    return showCircleError(error);
  }
  alert.success(i18n.t("circles.copy-saved"));
  router.push(`/g/${groupSlug.value}/r/${data.slug}`);
}

async function removeFromCircle() {
  if (!recipe.value) {
    return;
  }
  const { error } = await api.deleteShare(recipe.value.id);
  if (error) {
    return showCircleError(error);
  }
  router.push(`/circles/${recipe.value.circleId}`);
}

onMounted(async () => {
  const { data, error } = await api.getShare(route.params.id as string);
  if (!data) {
    showCircleError(error);
    return router.push("/circles");
  }
  recipe.value = data;
});
</script>
