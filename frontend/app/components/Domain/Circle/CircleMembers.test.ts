import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import CircleMembers from "./CircleMembers.vue";
import enUS from "~/lang/circles/en-US.json";
import { i18n } from "~/tests/setup";
import type { CircleOut, CircleRole } from "~/lib/api/types/circles";

const api = vi.hoisted(() => ({ setRole: vi.fn(), removeMember: vi.fn() }));

vi.mock("~/composables/use-circles", () => ({
  useCirclesApi: () => api,
  useCircleErrors: () => ({ showCircleError: vi.fn() }),
  useCircleRoles: () => ({
    roleName: (role: string) => role,
    isManager: (role: string) => role === "owner" || role === "admin",
  }),
}));

beforeEach(() => {
  i18n.global.mergeLocaleMessage("en-US", enUS);
  vi.stubGlobal("useMealieAuth", () => ({ user: { value: { id: "me" } } }));
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

function mountAs(role: CircleRole, others: CircleRole[]) {
  const members = [role, ...others].map((memberRole, index) => ({
    userId: index ? `user-${index}` : "me",
    name: index ? `Person ${index}` : "Me",
    role: memberRole,
    joinedAt: null,
  }));
  const circle: CircleOut = {
    id: "circle", name: "Family", description: "", role, memberCount: members.length, recipeCount: 0, members,
  };
  return mount(CircleMembers, {
    props: { circle },
    global: {
      mocks: { $globals: { icons: {} } },
      stubs: {
        BaseDialog: { template: "<div class='dialog' @click=\"$emit('confirm')\"><slot /></div>", emits: ["confirm"] },
        UserAvatar: true,
        VBtn: true,
        VCardText: { template: "<p><slot /></p>" },
        VIcon: true,
        VList: { template: "<div><slot /></div>" },
        VListItem: {
          props: ["title"],
          template: "<div :class=\"title ? 'action' : 'member'\" @click=\"$emit('click')\">{{ title }}<slot /><slot name='append' /></div>",
        },
        VListItemSubtitle: { template: "<span><slot /></span>" },
        VListItemTitle: { template: "<span><slot /></span>" },
        VMenu: { template: "<div><slot /></div>" },
      },
    },
  });
}

function actions(wrapper: ReturnType<typeof mountAs>) {
  return wrapper.findAll(".member").map(member => member.findAll(".action").map(action => action.text()));
}

test("a member gets no actions", () => {
  expect(actions(mountAs("member", ["owner", "admin", "member"]))).toEqual([[], [], [], []]);
});

test("an admin can only remove members", () => {
  expect(actions(mountAs("admin", ["owner", "admin", "member"]))).toEqual([[], [], [], ["Remove From Circle"]]);
});

test("the owner can change every other person's role", () => {
  expect(actions(mountAs("owner", ["admin", "member"]))).toEqual([
    [],
    ["Make Member", "Make Owner", "Remove From Circle"],
    ["Make Admin", "Make Owner", "Remove From Circle"],
  ]);
});

test("giving the circle away and removing someone ask first", async () => {
  api.setRole.mockResolvedValue({ data: { id: "circle" } });
  api.removeMember.mockResolvedValue({ data: { id: "circle" } });
  const wrapper = mountAs("owner", ["member"]);
  const [, makeOwner, remove] = wrapper.findAll(".action");

  await makeOwner!.trigger("click");
  expect(wrapper.find(".dialog").text()).toContain("Make Person 1 the owner");
  expect(api.setRole).not.toHaveBeenCalled();
  await wrapper.find(".dialog").trigger("click");
  expect(api.setRole).toHaveBeenCalledWith("circle", "user-1", "owner");

  await remove!.trigger("click");
  expect(api.removeMember).not.toHaveBeenCalled();
  await wrapper.find(".dialog").trigger("click");
  await flushPromises();
  expect(api.removeMember).toHaveBeenCalledWith("circle", "user-1");
  expect(wrapper.emitted("updated")).toHaveLength(2);
});
