import { INSTRUCTOR_GITHUB_ID } from "../../frontend/instance.ts";
import { GROUP } from "./group.js";

const signIn = async (baseURL, githubId) => {
  let cookie = "";
  let page = `${baseURL}/auth/login?github_id=${githubId}`;
  for (const _step of ["login", "callback"]) {
    const answer = await fetch(page, {
      redirect: "manual",
      headers: { cookie },
    });
    cookie = answer.headers.get("set-cookie")?.split(";")[0] ?? "";
    page = new URL(answer.headers.get("location") ?? "", page).href;
  }
  return async (path, body) => {
    const answer = await fetch(`${baseURL}${path}`, {
      method: body ? "POST" : "GET",
      headers: { cookie, "content-type": "application/json" },
      body: body && JSON.stringify(body),
    });
    if (!answer.ok)
      throw new Error(`${path}: ${answer.status} ${await answer.text()}`);
    return answer.json();
  };
};

export const openTheSession = async (baseURL) => {
  const ask = await signIn(baseURL, INSTRUCTOR_GITHUB_ID);
  const opened = await ask(`/api/instructor/groups/${GROUP}/open`, {});
  if (opened.without_question_set.length > 0)
    throw new Error(`No question set: ${opened.without_question_set}`);
  return {
    proposals: async () => {
      const { rows } = await ask(`/api/instructor/groups/${GROUP}/dashboard`);
      return rows.flatMap(({ github_id: githubId, points: [point] }) =>
        point && !point.pending ? [{ githubId, level: point.level }] : []
      );
    },
  };
};

export const reachTheFirstQuestion = async (baseURL, student) => {
  const ask = await signIn(baseURL, student.githubId);
  for (const screen of ["rules", "sample"])
    await ask("/api/eval/passed", { screen });
  const { question } = await ask("/api/eval/question");
  return () =>
    ask("/api/eval/answer", { number: question.number, text: student.text });
};
