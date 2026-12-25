import type { Composer } from "vue-i18n";
import { useRequests } from "~/composables/api/api-client";
import { alert } from "~/composables/use-toast";
import { CirclesAPI } from "~/lib/api/user/circles";
import type { CircleRole } from "~/lib/api/types/circles";
import type { SideBarLink } from "~/types/application-types";

/** Set once at startup by the circles plugin. Stays false when the server has circles turned off. */
export const circlesEnabled = ref(false);

export function useCirclesApi(i18n?: Composer) {
  return new CirclesAPI(useRequests(i18n));
}

export function useCircleSidebarLinks() {
  const i18n = useI18n();
  const { $globals } = useNuxtApp();
  return computed<SideBarLink[]>(() => circlesEnabled.value
    ? [{
        icon: $globals.icons.group,
        title: i18n.t("circles.circles"),
        to: "/circles",
        restricted: true,
      }]
    : []);
}

export function useCircleRoles() {
  const i18n = useI18n();
  function roleName(role: CircleRole) {
    return i18n.t(`circles.role.${role}`);
  }
  function isManager(role: CircleRole | undefined) {
    return role === "owner" || role === "admin";
  }
  return { roleName, isManager };
}

export function useCircleErrors() {
  const i18n = useI18n();

  /** Explains why a circles request failed. Validation messages from the server are shown as they are. */
  function showCircleError(error: any) {
    const detail = error?.response?.data?.detail;
    if (detail?.code === "owner_must_transfer") {
      alert.error(i18n.t("circles.owner-must-transfer"));
    }
    else if (typeof detail?.message === "string") {
      // The client already showed it
    }
    else if (error?.response?.status === 403) {
      alert.error(i18n.t("circles.not-allowed"));
    }
    else if (error?.response?.status === 404) {
      alert.error(i18n.t("circles.no-longer-available"));
    }
    else {
      alert.error(i18n.t("events.something-went-wrong"));
    }
  }

  return { showCircleError };
}
