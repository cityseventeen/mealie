<template>
  <BaseDialog
    v-model="dialog"
    :title="circle ? $t('circles.edit-circle') : $t('circles.new-circle')"
    :icon="$globals.icons.group"
    :submit-text="circle ? $t('general.save') : $t('general.create')"
    :submit-disabled="!name.trim()"
    can-submit
    @submit="save"
  >
    <v-card-text>
      <v-text-field
        v-model="name"
        :label="$t('general.name')"
        maxlength="100"
        autofocus
      />
      <v-textarea
        v-model="description"
        :label="$t('circles.description')"
        maxlength="500"
        rows="2"
        auto-grow
        @keydown.enter.stop
      />
    </v-card-text>
  </BaseDialog>
</template>

<script setup lang="ts">
import { useCircleErrors, useCirclesApi } from "~/composables/use-circles";
import type { CircleOut } from "~/lib/api/types/circles";

const props = defineProps<{ circle?: CircleOut }>();
const emit = defineEmits<{ saved: [circle: CircleOut] }>();
const dialog = defineModel<boolean>({ default: false });

const api = useCirclesApi();
const { showCircleError } = useCircleErrors();
const name = ref("");
const description = ref("");

watch(dialog, (open) => {
  if (open) {
    name.value = props.circle?.name ?? "";
    description.value = props.circle?.description ?? "";
  }
});

async function save() {
  const payload = { name: name.value, description: description.value };
  const { data, error } = props.circle
    ? await api.updateOne(props.circle.id, payload)
    : await api.createOne(payload);
  if (data) {
    emit("saved", data);
  }
  else {
    showCircleError(error);
  }
}
</script>
