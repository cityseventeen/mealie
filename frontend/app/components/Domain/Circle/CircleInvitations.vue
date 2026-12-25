<template>
  <div>
    <BaseDialog
      v-model="dialog"
      :title="$t('circles.invite')"
      :icon="$globals.icons.accountPlusOutline"
      :submit-text="$t('circles.create-invitation')"
      :can-submit="!link"
      :cancel-text="link ? $t('general.close') : undefined"
      keep-open
      @submit="create"
    >
      <v-card-text v-if="link">
        <p class="mb-3">
          {{ $t("circles.invitation-created") }}
        </p>
        <div class="d-flex align-center">
          <v-text-field
            :model-value="link"
            :label="$t('circles.invitation-link')"
            readonly
            hide-details
            @focus="$event.target.select()"
          />
          <AppButtonCopy :copy-text="link" btn-class="ml-2" />
        </div>
      </v-card-text>
      <v-card-text v-else>
        <v-select
          v-model="days"
          :label="$t('circles.invitation-valid-for')"
          :items="dayOptions"
        />
        <v-number-input
          v-model="uses"
          :label="$t('circles.invitation-uses')"
          :min="1"
          :max="50"
        />
      </v-card-text>
    </BaseDialog>

    <div class="d-flex align-center mt-6">
      <h2 class="text-h6">
        {{ $t("circles.invitations") }}
      </h2>
      <BaseButton class="ml-auto" @click="open">
        <template #icon>
          {{ $globals.icons.accountPlusOutline }}
        </template>
        {{ $t("circles.invite") }}
      </BaseButton>
    </div>
    <v-list lines="two">
      <v-list-item v-for="invitation in invitations" :key="invitation.id" class="px-0">
        <v-list-item-title class="text-wrap">
          {{ $t("circles.invitation-status", {
            count: invitation.usesLeft,
            date: $d(new Date(invitation.expiresAt)),
          }, invitation.usesLeft) }}
        </v-list-item-title>
        <v-list-item-subtitle>{{ $t("circles.invitation-by", { name: invitation.createdBy }) }}</v-list-item-subtitle>
        <template #append>
          <v-btn
            icon
            variant="text"
            :aria-label="$t('circles.revoke-invitation')"
            @click="revoke(invitation.id)"
          >
            <v-icon color="error">
              {{ $globals.icons.delete }}
            </v-icon>
          </v-btn>
        </template>
      </v-list-item>
    </v-list>
  </div>
</template>

<script setup lang="ts">
import { useCircleErrors, useCirclesApi } from "~/composables/use-circles";
import type { CircleInvitationOut } from "~/lib/api/types/circles";

const props = defineProps<{ circleId: string }>();

const i18n = useI18n();
const { $config } = useNuxtApp();
const api = useCirclesApi();
const { showCircleError } = useCircleErrors();

const invitations = ref<CircleInvitationOut[]>([]);
const dialog = ref(false);
const link = ref("");
const days = ref(7);
const uses = ref(1);
const dayOptions = computed(() =>
  [1, 7, 30].map(value => ({ value, title: i18n.t("circles.days", { count: value }, value) })),
);

function open() {
  link.value = "";
  uses.value = 1;
  dialog.value = true;
}

async function refresh() {
  const { data } = await api.getInvitations(props.circleId);
  invitations.value = data ?? [];
}

async function create() {
  const { data, error } = await api.createInvitation(props.circleId, { days: days.value, uses: uses.value });
  if (!data) {
    return showCircleError(error);
  }
  // After the #, so that the token is never sent to a server or written to its log when the page opens
  link.value = `${window.location.origin}${$config.public.SUB_PATH}/circles/join#${data.token}`;
  await refresh();
}

async function revoke(id: string) {
  const { error } = await api.deleteInvitation(props.circleId, id);
  if (error) {
    showCircleError(error);
  }
  await refresh();
}

onMounted(refresh);
</script>
