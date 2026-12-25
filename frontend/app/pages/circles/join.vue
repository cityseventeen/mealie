<template>
  <v-container class="narrow-container">
    <v-card v-if="invalid || invitation" class="mt-8 pa-4 text-center">
      <v-icon size="80" color="primary">
        {{ $globals.icons.group }}
      </v-icon>
      <v-card-text v-if="invalid" class="text-body-1">
        {{ $t("circles.invitation-invalid") }}
      </v-card-text>
      <template v-else-if="invitation">
        <v-card-text class="pb-0 text-body-1">
          {{ $t("circles.invited-you", { name: invitation.invitedBy }) }}
        </v-card-text>
        <h1 class="text-h5">
          {{ invitation.circleName }}
        </h1>
        <v-card-text>{{ $t("circles.join-explained") }}</v-card-text>

        <BaseButton
          v-if="loggedIn"
          color="primary"
          :loading="busy"
          @click="join"
        >
          <template #icon>
            {{ $globals.icons.group }}
          </template>
          {{ $t("circles.join") }}
        </BaseButton>

        <v-form v-else-if="registering" class="text-left" @submit.prevent="register">
          <p class="mb-4">
            {{ $t("circles.create-account-description") }}
          </p>
          <v-text-field
            v-model="account.fullName"
            :label="$t('user.full-name')"
            autocomplete="name"
            autofocus
          />
          <v-text-field
            v-model="account.username"
            :label="$t('user.username')"
            autocomplete="username"
          />
          <v-text-field
            v-model="account.email"
            :label="$t('user.email')"
            type="email"
            autocomplete="email"
          />
          <v-text-field
            v-model="account.password"
            :label="$t('user.password')"
            :hint="$t('circles.password-hint')"
            persistent-hint
            type="password"
            autocomplete="new-password"
          />
          <div class="d-flex justify-end ga-2 mt-4">
            <BaseButton cancel @click="registering = false" />
            <BaseButton type="submit" :loading="busy" :disabled="!complete">
              {{ $t("circles.create-account") }}
            </BaseButton>
          </div>
        </v-form>

        <template v-else>
          <p v-if="!invitation.canRegister" class="mb-4">
            {{ $t("circles.no-registration") }}
          </p>
          <div class="d-flex flex-wrap justify-center ga-2">
            <BaseButton color="primary" @click="router.push({ path: '/login', query: { redirect: route.fullPath } })">
              <template #icon>
                {{ $globals.icons.user }}
              </template>
              {{ $t("circles.have-account") }}
            </BaseButton>
            <BaseButton v-if="invitation.canRegister" secondary color="info" @click="registering = true">
              <template #icon>
                {{ $globals.icons.accountPlusOutline }}
              </template>
              {{ $t("circles.create-account") }}
            </BaseButton>
          </div>
        </template>
      </template>
    </v-card>
  </v-container>
</template>

<script setup lang="ts">
import { useCircleErrors, useCirclesApi } from "~/composables/use-circles";
import { alert } from "~/composables/use-toast";
import type { CircleInvitationPreview, CircleOut } from "~/lib/api/types/circles";

// People without an account can open this page, so it has no login requirement
definePageMeta({
  layout: "basic",
});

const i18n = useI18n();
const route = useRoute();
const router = useRouter();
const auth = useMealieAuth();
const api = useCirclesApi();
const { showCircleError } = useCircleErrors();
const loggedIn = computed(() => auth.loggedIn.value);
const token = route.hash.replace(/^#/, "");

useSeoMeta({
  title: i18n.t("circles.join"),
});

const invitation = ref<CircleInvitationPreview>();
const invalid = ref(false);
const registering = ref(false);
const busy = ref(false);
const account = reactive({ fullName: "", username: "", email: "", password: "" });
const complete = computed(() =>
  account.fullName.trim() && account.username.trim() && account.email.trim() && account.password.length >= 8,
);

function welcome(circle: CircleOut) {
  alert.success(i18n.t("circles.joined", { name: circle.name }));
  router.push(`/circles/${circle.id}`);
}

function fail(error: any) {
  if (error?.response?.status === 404) {
    invalid.value = true;
  }
  else {
    showCircleError(error);
  }
}

async function join() {
  busy.value = true;
  const { data, error } = await api.acceptInvitation(token);
  busy.value = false;
  if (data) {
    welcome(data);
  }
  else {
    fail(error);
  }
}

async function register() {
  busy.value = true;
  const { data, error } = await api.register({ token, ...account, locale: i18n.locale.value });
  if (data) {
    const credentials = new FormData();
    credentials.append("username", account.username);
    credentials.append("password", account.password);
    await auth.signIn(credentials);
    welcome(data);
  }
  else {
    fail(error);
  }
  busy.value = false;
}

onMounted(async () => {
  const { data } = await api.previewInvitation(token || "-");
  if (data) {
    invitation.value = data;
  }
  else {
    invalid.value = true;
  }
});
</script>
