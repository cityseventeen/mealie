import { expect, test } from "vitest";
import enUS from "./en-US.json";
import itIT from "./it-IT.json";

function flatten(value: object, prefix = ""): Record<string, string> {
  return Object.fromEntries(Object.entries(value).flatMap(([key, entry]) =>
    typeof entry === "string" ? [[prefix + key, entry]] : Object.entries(flatten(entry, `${prefix}${key}.`)),
  ));
}

const english = flatten(enUS);
const italian = flatten(itIT);

test("both languages have the same texts", () => {
  expect(Object.keys(italian).sort()).toEqual(Object.keys(english).sort());
});

test.each(Object.keys(english))("%s uses the same values and plural forms in both languages", (key) => {
  const values = (text: string) => [...new Set(text.match(/\{\w+\}/g) ?? [])].sort();
  expect(values(italian[key]!)).toEqual(values(english[key]!));
  expect(italian[key]!.split(" | ").length).toBe(english[key]!.split(" | ").length);
});
