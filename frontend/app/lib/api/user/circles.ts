import type { AxiosRequestConfig } from "axios";
import { BaseAPI } from "../base/base-clients";
import { route } from "~/lib/api/base/route";
import type { PaginationData } from "~/lib/api/types/non-generated";
import type {
  CircleCopyOut,
  CircleCreate,
  CircleInvitationCreate,
  CircleInvitationCreated,
  CircleInvitationOut,
  CircleInvitationPreview,
  CircleOut,
  CircleRecipeOut,
  CircleRecipeSummary,
  CircleRegistration,
  CircleRole,
  CircleShareOut,
  CircleSummary,
  RecipeCircles,
} from "~/lib/api/types/circles";

const prefix = "/api/circles";

const routes = {
  circles: prefix,
  circle: (id: string) => `${prefix}/${id}`,
  leave: (id: string) => `${prefix}/${id}/leave`,
  member: (id: string, userId: string) => `${prefix}/${id}/members/${userId}`,
  invitations: (id: string) => `${prefix}/${id}/invitations`,
  invitation: (id: string, invitationId: string) => `${prefix}/${id}/invitations/${invitationId}`,
  previewInvitation: `${prefix}/invitations/preview`,
  acceptInvitation: `${prefix}/invitations/accept`,
  register: `${prefix}/invitations/register`,
  recipes: (id: string) => `${prefix}/${id}/recipes`,
  recipeCircles: (recipeId: string) => `${prefix}/recipes/${recipeId}`,
  shares: (id: string) => `${prefix}/${id}/shares`,
  share: (shareId: string) => `${prefix}/shares/${shareId}`,
  copy: (shareId: string) => `${prefix}/shares/${shareId}/copy`,
  pdf: (shareId: string) => `${prefix}/shares/${shareId}/exports/pdf`,
  image: (shareId: string, size: string) => `${prefix}/shares/${shareId}/images/${size}.webp`,
};

/** The pages explain a failure in their own words, so the client's generic notice stays quiet. */
const quiet: AxiosRequestConfig = { suppressAlert: true };

export class CirclesAPI extends BaseAPI {
  async getAll() {
    return await this.requests.get<CircleSummary[]>(routes.circles);
  }

  async getOne(id: string) {
    return await this.requests.get<CircleOut>(routes.circle(id));
  }

  async createOne(payload: CircleCreate) {
    return await this.requests.post<CircleOut>(routes.circles, payload, quiet);
  }

  async updateOne(id: string, payload: CircleCreate) {
    return await this.requests.put<CircleOut, CircleCreate>(routes.circle(id), payload, quiet);
  }

  async deleteOne(id: string) {
    return await this.requests.delete<null>(routes.circle(id), quiet);
  }

  async leave(id: string) {
    return await this.requests.post<null>(routes.leave(id), {}, quiet);
  }

  async setRole(id: string, userId: string, role: CircleRole) {
    return await this.requests.put<CircleOut, { role: CircleRole }>(routes.member(id, userId), { role }, quiet);
  }

  async removeMember(id: string, userId: string) {
    return await this.requests.delete<CircleOut>(routes.member(id, userId), quiet);
  }

  async getInvitations(id: string) {
    return await this.requests.get<CircleInvitationOut[]>(routes.invitations(id));
  }

  async createInvitation(id: string, payload: CircleInvitationCreate) {
    return await this.requests.post<CircleInvitationCreated>(routes.invitations(id), payload, quiet);
  }

  async deleteInvitation(id: string, invitationId: string) {
    return await this.requests.delete<null>(routes.invitation(id, invitationId), quiet);
  }

  async previewInvitation(token: string) {
    return await this.requests.post<CircleInvitationPreview>(routes.previewInvitation, { token }, quiet);
  }

  async acceptInvitation(token: string) {
    return await this.requests.post<CircleOut>(routes.acceptInvitation, { token }, quiet);
  }

  async register(payload: CircleRegistration) {
    return await this.requests.post<CircleOut>(routes.register, payload, quiet);
  }

  async getRecipes(id: string, page: number, perPage: number, search: string) {
    return await this.requests.get<PaginationData<CircleRecipeSummary>>(
      route(routes.recipes(id), { page, perPage, ...(search ? { search } : {}) }),
    );
  }

  /** The circles that one of the user's own recipes is shared with */
  async getRecipeCircles(recipeId: string) {
    return await this.requests.get<RecipeCircles>(routes.recipeCircles(recipeId));
  }

  async getShare(shareId: string) {
    return await this.requests.get<CircleRecipeOut>(routes.share(shareId));
  }

  async shareRecipe(id: string, recipeId: string) {
    return await this.requests.post<CircleShareOut>(routes.shares(id), { recipeId }, quiet);
  }

  async deleteShare(shareId: string) {
    return await this.requests.delete<null>(routes.share(shareId), quiet);
  }

  async copyShare(shareId: string) {
    return await this.requests.post<CircleCopyOut>(routes.copy(shareId), {}, quiet);
  }

  getPdfUrl(shareId: string) {
    return routes.pdf(shareId);
  }

  getImageUrl(shareId: string, size: "original" | "min-original" | "tiny-original") {
    return routes.image(shareId, size);
  }
}
