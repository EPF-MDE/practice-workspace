import { describe, expect, it } from "vitest";
import { capOf, DEFAULT_AGENT_SLOTS } from "./slots";

describe("the cap the repository variable AGENT_SLOTS sets", () => {
  it.each(["1", "3", "12", " 3 "])("takes %j as the cap", (variable) => {
    expect(capOf(variable)).toEqual({
      slots: Number(variable),
      warning: null,
    });
  });

  it.each([undefined, "", "  "])(
    "falls back to the default, silently, when it is %j",
    (variable) => {
      expect(capOf(variable)).toEqual({
        slots: DEFAULT_AGENT_SLOTS,
        warning: null,
      });
    }
  );

  it.each(["0", "-1", "two", "2.5", "3x", "1e3"])(
    "falls back to the default, warning once with the value, when it is %j",
    (variable) => {
      const { slots, warning } = capOf(variable);

      expect(slots).toBe(DEFAULT_AGENT_SLOTS);
      expect(warning).toMatch(/^::warning::/);
      expect(warning).toContain(JSON.stringify(variable));
      expect(warning?.split("\n")).toHaveLength(1);
    }
  );
});
