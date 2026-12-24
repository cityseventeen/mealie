<template>
  <v-container class="narrow-container">
    <CircleDialogEdit v-model="editDialog" @saved="circle => router.push(`/circles/${circle.id}`)" />
    <BaseDialog
      v-model="joinDialog"
      :title="$t('circles.join-with-link')"
      :icon="$globals.icons.link"
      :submit-text="$t('general.next')"
      :submit-disabled="!joinToken"
      can-submit
      @submit="router.push({ path: '/circles/join', hash: `#${joinToken}` })"
    >
      <v-card-text>
        <v-text-field
          v-model="joinLink"
          :label="$t('circles.invitation-link')"
          autofocus
        />
      </v-card-text>
    </BaseDialog>

    <BasePageTitle divider>
      <template #header>
        <v-icon size="80" color="primary">
          {{ $globals.icons.group }}
        </v-icon>
      </template>
      <template #title>
        {{ $t("circles.circles") }}
      </template>
      {{ $t("circles.circles-description") }}
    </BasePageTitle>

    <div class="d-flex flex-wrap justify-end ga-2 mb-4">
      <BaseButton secondary color="info" @click="joinLink = ''; joinDialog = true">
        <template #icon>
          {{ $globals.icons.link }}
        </template>
        {{ $t("circles.join-with-link") }}
      </BaseButton>
      <BaseButton create @click="editDialog = true">
        {{ $t("circles.new-circle") }}
      </BaseButton>
    </div>

    <AppLoader v-if="!circles" />
    <p v-else-if="!circles.length" class="text-center my-8">
      {{ $t("circles.no-circles") }}
    </p>
    <v-card
      v-for="circle in circles"
      v-else
      :key="circle.id"
      :to="`/circles/${circle.id}`"
      class="mb-3"
    >
      <v-card-title class="text-wrap">
        {{ circle.name }}
      </v-card-title>
      <v-card-text>
        <p v-if="circle.description" class="mb-2">
          {{ circle.description }}
        </p>
        <span class="text-medium-emphasis">
          {{ roleName(circle.role) }}
          · {{ $t("circles.members-count", { count: circle.memberCount }, circle.memberCount) }}
          · {{ $t("circles.recipes-count", { count: circle.recipeCount }, circle.recipeCount) }}
        </span>
      </v-card-text>
    </v-card>
  </v-container>
</template>

<script setup lang="ts">
import CircleDialogEdit from "~/components/Domain/Circle/CircleDialogEdit.vue";
import { useCircleRoles, useCirclesApi } from "~/composables/use-circles";
import type { CircleSummary } from "~/lib/api/types/circles";

definePageMeta({
  middleware: ["auth"],
});

const i18n = useI18n();
const router = useRouter();
const api = useCirclesApi();
const { roleName } = useCircleRoles();

useSeoMeta({
  title: i18n.t("circles.circles"),
});

const circles = ref<CircleSummary[]>();
const editDialog = ref(false);
const joinDialog = ref(false);
const joinLink = ref("");
/** Accepts the whole link, or only the part after the # */
const joinToken = computed(() => joinLink.value.trim().split("#").pop() ?? "");

onMounted(async () => {
  const { data } = await api.getAll();
  circles.value = data ?? [];
});
</script>
