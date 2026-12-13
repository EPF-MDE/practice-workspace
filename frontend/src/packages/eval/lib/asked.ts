import type { Asked } from "@/client";

type Shown = { number: number; asked: Asked };

export const questionKey = ({ number, asked }: Shown) => `${number}-${asked}`;

export const isFollowUp = (asked: Asked) => asked === "follow-up";
