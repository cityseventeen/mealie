<template>
  <div>
    <BaseDialog
      v-model="confirmDialog"
      :title="pending?.action === 'owner' ? $t('circles.make-owner') : $t('circles.remove-member')"
      :icon="$globals.icons.alertCircle"
      color="warning"
      can-confirm
      @confirm="runPending"
    >
      <v-card-text v-if="pending">
        {{ pending.action === "owner"
          ? $t("circles.make-owner-confirmation", { name: pending.member.name })
          : $t("circles.remove-member-confirmation", { name: pending.member.name }) }}
      </v-card-text>
    </BaseDialog>
    <v-list lines="two">
      <v-list-item v-for="member in circle.members" :key="member.userId" class="px-0">
        <template #prepend>
          <UserAvatar :user-id="member.userId" :tooltip="false" class="mr-4" />
        </template>
        <v-list-item-title>
          {{ member.name }}
          <span v-if="member.userId === userId" class="text-medium-emphasis">({{ $t("circles.you") }})</span>
        </v-list-item-title>
        <v-list-item-subtitle>{{ roleName(member.role) }}</v-list-item-subtitle>
        <template v-if="actionsFor(member).length" #append>
          <v-menu>
            <template #activator="{ props: menuProps }">
              <v-btn
                v-bind="menuProps"
                icon
                variant="text"
                :aria-label="`${$t('general.settings')}: ${member.name}`"
              >
                <v-icon>{{ $globals.icons.dotsVertical }}</v-icon>
              </v-btn>
            </template>
            <v-list density="compact">
              <v-list-item
                v-for="action in actionsFor(member)"
                :key="action.key"
                :title="action.title"
                @click="action.run"
              />
            </v-list>
          </v-menu>
        </template>
      </v-list-item>
    </v-list>
  </div>
</template>

<script setup lang="ts">
import UserAvatar from "~/components/Domain/User/UserAvatar.vue";
import { useCircleErrors, useCircleRoles, useCirclesApi } from "~/composables/use-circles";
import type { CircleMemberOut, CircleOut, CircleRole } from "~/lib/api/types/circles";

const props = defineProps<{ circle: CircleOut }>();
const emit = defineEmits<{ updated: [circle: CircleOut] }>();

const i18n = useI18n();
const api = useCirclesApi();
const auth = useMealieAuth();
const { roleName, isManager } = useCircleRoles();
const { showCircleError } = useCircleErrors();
const userId = computed(() => auth.user.value?.id);

type PendingAction = { action: "owner" | "remove"; member: CircleMemberOut };
const pending = ref<PendingAction>();
const confirmDialog = ref(false);

function ask(action: PendingAction["action"], member: CircleMemberOut) {
  pending.value = { action, member };
  confirmDialog.value = true;
}

/** What the current user may do with a member. The server applies the same rules. */
function actionsFor(member: CircleMemberOut) {
  const isOwner = props.circle.role === "owner";
  if (member.userId === userId.value || !isManager(props.circle.role)) {
    return [];
  }
  const remove = { key: "remove", title: i18n.t("circles.remove-member"), run: () => ask("remove", member) };
  if (!isOwner) {
    return isManager(member.role) ? [] : [remove];
  }
  return [
    member.role === "admin"
      ? { key: "member", title: i18n.t("circles.make-member"), run: () => setRole(member, "member") }
      : { key: "admin", title: i18n.t("circles.make-admin"), run: () => setRole(member, "admin") },
    { key: "owner", title: i18n.t("circles.make-owner"), run: () => ask("owner", member) },
    remove,
  ];
}

async function setRole(member: CircleMemberOut, role: CircleRole) {
  const { data, error } = await api.setRole(props.circle.id, member.userId, role);
  if (data) {
    emit("updated", data);
  }
  else {
    showCircleError(error);
  }
}

async function runPending() {
  if (!pending.value) {
    return;
  }
  const { action, member } = pending.value;
  if (action === "owner") {
    return await setRole(member, "owner");
  }
  const { data, error } = await api.removeMember(props.circle.id, member.userId);
  if (data) {
    emit("updated", data);
  }
  else {
    showCircleError(error);
  }
}
</script>
