import * as fs from "node:fs";
import { z } from "zod/v4";
import { required } from "../shared/common";
import {
  type Ask,
  answerAsksForReview,
  answerReviewDidNotRead,
  type People,
} from "./threads";

const readJson = (file: string): unknown =>
  JSON.parse(fs.readFileSync(file, "utf8"));

const comments = readJson(required("THREAD_COMMENTS"));
const people: People = {
  reviewer: fs.readFileSync(required("REVIEWER_FILE"), "utf8").trim(),
  author: required("PR_AUTHOR"),
  writers: z.array(z.string()).parse(readJson(required("WRITERS_FILE"))),
};

const { ask, why }: Ask = process.env.COMMENT_ID
  ? answerAsksForReview(
      comments,
      people,
      z.coerce.number().int().positive().parse(process.env.COMMENT_ID)
    )
  : answerReviewDidNotRead(
      comments,
      people,
      readJson(required("READ_COMMENTS"))
    );

console.error(`${ask ? "Ask for a review" : "No review asked for"}: ${why}.`);
fs.appendFileSync(required("GITHUB_OUTPUT"), `ask=${ask}\n`);
