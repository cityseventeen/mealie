<template>
  <v-container v-if="circle">
    <CircleDialogEdit v-model="editDialog" :circle="circle" @saved="update" />
    <BaseDialog
      v-model="leaveDialog"
      :title="$t('circles.leave-circle')"
      :icon="$globals.icons.alertCircle"
      color="warning"
      can-confirm
      @confirm="leave"
    >
      <v-card-text>
        {{ $t(isAlone ? "circles.leave-last-confirmation" : "circles.leave-circle-confirmation", { name: circle.name }) }}
      </v-card-text>
    </BaseDialog>
    <BaseDialog
      v-model="deleteDialog"
      :title="$t('circles.delete-circle')"
      :icon="$globals.icons.alertCircle"
      color="error"
      can-confirm
      @confirm="deleteCircle"
    >
      <v-card-text>
        {{ $t("circles.delete-circle-confirmation", { name: circle.name }) }}
      </v-card-text>
    </BaseDialog>

    <v-btn
      to="/circles"
      variant="text"
      class="px-1"
      :prepend-icon="$globals.icons.back"
    >
      {{ $t("circles.circles") }}
    </v-btn>
    <div class="d-flex align-start mt-2">
      <div>
        <h1 class="text-h5">
          {{ circle.name }}
        </h1>
        <p v-if="circle.description">
          {{ circle.description }}
        </p>
      </div>
      <v-menu>
        <template #activator="{ props: menuProps }">
          <v-btn
            v-bind="menuProps"
            icon
            variant="text"
            class="ml-auto"
            :aria-label="$t('general.settings')"
          >
            <v-icon>{{ $globals.icons.dotsVertical }}</v-icon>
          </v-btn>
        </template>
        <v-list density="compact">
          <v-list-item
            v-if="isManager(circle.role)"
            :prepend-icon="$globals.icons.edit"
            :title="$t('circles.edit-circle')"
            @click="editDialog = true"
          />
          <v-list-item
            :prepend-icon="$globals.icons.logout"
            :title="$t('circles.leave-circle')"
            @click="leaveDialog = true"
          />
          <v-list-item
            v-if="circle.role === 'owner'"
            :prepend-icon="$globals.icons.delete"
            :title="$t('circles.delete-circle')"
            @click="deleteDialog = true"
          />
        </v-list>
      </v-menu>
    </div>

    <v-tabs v-model="tab" class="mb-4">
      <v-tab value="recipes">
        {{ $t("circles.recipes") }} ({{ circle.recipeCount }})
      </v-tab>
      <v-tab value="people">
        {{ $t("circles.people") }} ({{ circle.memberCount }})
      </v-tab>
    </v-tabs>
    <v-tabs-window v-model="tab">
      <v-tabs-window-item value="recipes">
        <v-text-field
          v-if="circle.recipeCount"
          v-model="search"
          :label="$t('circles.search-recipes')"
          :prepend-inner-icon="$globals.icons.search"
          variant="solo-filled"
          density="comfortable"
          clearable
          hide-details
          class="mb-4"
        />
        <p v-if="loaded && !recipes.length" class="text-center my-8">
          {{ $t(circle.recipeCount ? "circles.no-results" : "circles.no-recipes") }}
        </p>
        <v-row>
          <v-col
            v-for="recipe in recipes"
            :key="recipe.id"
            cols="12"
            sm="6"
            md="4"
            lg="3"
          >
            <CircleRecipeCard :recipe="recipe" />
          </v-col>
        </v-row>
        <v-pagination
          v-if="pages > 1"
          v-model="page"
          :length="pages"
          class="mt-4"
        />
      </v-tabs-window-item>
      <v-tabs-window-item value="people">
        <div class="narrow-container mx-auto">
          <CircleMembers :circle="circle" @updated="update" />
          <CircleInvitations v-if="isManager(circle.role)" :circle-id="circle.id" />
        </div>
      </v-tabs-window-item>
    </v-tabs-window>
  </v-container>
</template>

<script setup lang="ts">
import { watchDebounced } from "@vueuse/core";
import CircleDialogEdit from "~/components/Domain/Circle/CircleDialogEdit.vue";
import CircleInvitations from "~/components/Domain/Circle/CircleInvitations.vue";
import CircleMembers from "~/components/Domain/Circle/CircleMembers.vue";
import CircleRecipeCard from "~/components/Domain/Circle/CircleRecipeCard.vue";
import { useCircleErrors, useCircleRoles, useCirclesApi } from "~/composables/use-circles";
import type { CircleOut, CircleRecipeSummary } from "~/lib/api/types/circles";

definePageMeta({
  middleware: ["auth"],
});

const RECIPES_PER_PAGE = 24;

const route = useRoute();
const router = useRouter();
const api = useCirclesApi();
const { isManager } = useCircleRoles();
const { showCircleError } = useCircleErrors();
const circleId = route.params.id as string;

const circle = ref<CircleOut>();
const isAlone = computed(() => circle.value?.memberCount === 1);
const tab = ref("recipes");
const editDialog = ref(false);
const leaveDialog = ref(false);
const deleteDialog = ref(false);

useSeoMeta({
  title: () => circle.value?.name ?? "",
});

const recipes = ref<CircleRecipeSummary[]>([]);
const loaded = ref(false);
const search = ref<string | null>("");
const page = ref(1);
const pages = ref(1);
let lastRequest = 0;

async function refreshRecipes() {
  const request = ++lastRequest;
  const { data } = await api.getRecipes(circleId, page.value, RECIPES_PER_PAGE, search.value ?? "");
  // A slower answer to an earlier search must not replace a newer one
  if (request !== lastRequest) {
    return;
  }
  recipes.value = data?.items ?? [];
  pages.value = data?.total_pages ?? 1;
  loaded.value = true;
}

function update(updated: CircleOut) {
  circle.value = updated;
  // Removing a member takes their recipes away too
  refreshRecipes();
}

async function leave() {
  const { error } = await api.leave(circleId);
  if (error) {
    return showCircleError(error);
  }
  router.push("/circles");
}

async function deleteCircle() {
  const { error } = await api.deleteOne(circleId);
  if (error) {
    return showCircleError(error);
  }
  router.push("/circles");
}

watch(page, refreshRecipes);
watchDebounced(search, () => {
  if (page.value === 1) {
    refreshRecipes();
  }
  else {
    page.value = 1;
  }
}, { debounce: 300 });

onMounted(async () => {
  const { data, error } = await api.getOne(circleId);
  if (!data) {
    showCircleError(error);
    return router.push("/circles");
  }
  circle.value = data;
  await refreshRecipes();
});
</script>
