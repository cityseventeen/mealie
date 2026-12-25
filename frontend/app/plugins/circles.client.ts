import axios from "axios";
import type { VueI18n } from "vue-i18n";
import { circlesEnabled } from "~/composables/use-circles";
import enUS from "~/lang/circles/en-US.json";
import itIT from "~/lang/circles/it-IT.json";

/** Adds the texts of the circles pages, and asks the server whether circles are turned on. */
export default defineNuxtPlugin((nuxtApp) => {
  const i18n = nuxtApp.$i18n as unknown as VueI18n;
  i18n.mergeLocaleMessage("en-US", enUS);
  i18n.mergeLocaleMessage("it-IT", itIT);

  // Not awaited: the rest of the app must not wait for it
  axios.get<{ enabled?: boolean }>("/api/circles/about")
    .then(({ data }) => {
      // Without circles the server answers this address with the app's HTML page
      circlesEnabled.value = data?.enabled === true;
    })
    .catch(() => {
      circlesEnabled.value = false;
    });
});
