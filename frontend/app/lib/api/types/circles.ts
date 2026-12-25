/* tslint:disable */
/* eslint-disable */
/**
/* This file was automatically generated from pydantic models by running pydantic2ts.
/* Do not modify it by hand - just update the pydantic models and then re-run the script
*/

export type CircleRole = "owner" | "admin" | "member";

export interface CircleCopyOrigin {
  name: string;
  owner: string;
  circle: string;
  copiedAt: string | null;
}
export interface CircleCopyOut {
  slug: string;
  created: boolean;
}
export interface CircleCreate {
  name: string;
  description?: string;
}
export interface CircleFood {
  name: string;
  pluralName: string | null;
}
export interface CircleIngredient {
  title: string | null;
  quantity: number | null;
  unit: CircleUnit | null;
  food: CircleFood | null;
  note: string | null;
  display: string;
  substitutions: CircleSubstitution[];
  referenceId: string;
}
export interface CircleUnit {
  name: string;
  pluralName: string | null;
  fraction: boolean;
  abbreviation: string;
  pluralAbbreviation: string | null;
  useAbbreviation: boolean;
  standardQuantity: number | null;
  standardUnit: string | null;
}
export interface CircleSubstitution {
  substituteFood: CircleFood | null;
  note: string | null;
}
export interface CircleInvitationCreate {
  days?: number | null;
  uses?: number;
}
export interface CircleInvitationCreated {
  id: string;
  createdBy: string;
  usesLeft: number;
  expiresAt: string;
  token: string;
}
export interface CircleInvitationOut {
  id: string;
  createdBy: string;
  usesLeft: number;
  expiresAt: string;
}
export interface CircleInvitationPreview {
  circleName: string;
  invitedBy: string;
  expiresAt: string;
  canRegister: boolean;
}
export interface CircleInvitationToken {
  token: string;
}
export interface CircleMemberOut {
  userId: string;
  name: string;
  role: CircleRole;
  joinedAt: string | null;
}
export interface CircleMemberUpdate {
  role: CircleRole;
}
export interface CircleNote {
  title: string;
  text: string;
  referenceId: string;
}
export interface CircleOut {
  id: string;
  name: string;
  description: string;
  role: CircleRole;
  memberCount: number;
  recipeCount: number;
  members: CircleMemberOut[];
}
export interface CircleRecipeOut {
  id: string;
  circleId: string;
  circleName: string;
  name: string;
  ownerName: string;
  isMine: boolean;
  myRecipe: string | null;
  canRemove: boolean;
  image: string | null;
  description: string;
  recipeServings: number;
  recipeYieldQuantity: number;
  recipeYield: string | null;
  totalTime: string | null;
  prepTime: string | null;
  performTime: string | null;
  totalTimeSeconds: number | null;
  prepTimeSeconds: number | null;
  performTimeSeconds: number | null;
  categories: string[];
  tags: string[];
  sharedAt: string | null;
  sourceUrl: string | null;
  tools: string[];
  ingredients: CircleIngredient[];
  steps: CircleStep[];
  notes: CircleNote[];
  nutrition: Nutrition | null;
}
export interface CircleStep {
  title: string | null;
  summary: string | null;
  text: string;
  durationSeconds: number | null;
}
export interface Nutrition {
  calories?: string | null;
  carbohydrateContent?: string | null;
  cholesterolContent?: string | null;
  fatContent?: string | null;
  fiberContent?: string | null;
  proteinContent?: string | null;
  saturatedFatContent?: string | null;
  sodiumContent?: string | null;
  sugarContent?: string | null;
  transFatContent?: string | null;
  unsaturatedFatContent?: string | null;
}
export interface CircleRecipeSummary {
  id: string;
  circleId: string;
  circleName: string;
  name: string;
  ownerName: string;
  isMine: boolean;
  myRecipe: string | null;
  canRemove: boolean;
  image: string | null;
  description: string;
  recipeServings: number;
  recipeYieldQuantity: number;
  recipeYield: string | null;
  totalTime: string | null;
  prepTime: string | null;
  performTime: string | null;
  totalTimeSeconds: number | null;
  prepTimeSeconds: number | null;
  performTimeSeconds: number | null;
  categories: string[];
  tags: string[];
  sharedAt: string | null;
}
export interface CircleRegistration {
  token: string;
  username: string;
  fullName: string;
  email: string;
  password: string;
  locale?: string;
}
export interface CircleShareCreate {
  recipeId: string;
}
export interface CircleShareOut {
  id: string;
  circleId: string;
  circleName: string;
  memberCount: number;
}
export interface CircleSummary {
  id: string;
  name: string;
  description: string;
  role: CircleRole;
  memberCount: number;
  recipeCount: number;
}
export interface CircleUpdate {
  name: string;
  description?: string;
}
export interface CirclesInfo {
  enabled: boolean;
}
export interface RecipeCircles {
  canShare: boolean;
  shares: CircleShareOut[];
  copiedFrom: CircleCopyOrigin | null;
}
export interface MealieOutModel {}
