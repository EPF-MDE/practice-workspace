import type { QueryClient } from "@tanstack/react-query";
import { redirect } from "@tanstack/react-router";
import { AxiosError } from "axios";
import { type Me, SessionService } from "@/client";

function refusedWith(error: unknown, statuses: number[]): boolean {
  return (
    error instanceof AxiosError &&
    statuses.includes(error.response?.status ?? 0)
  );
}

export const meQuery = {
  queryKey: ["me"],
  queryFn: async (): Promise<Me | null> => {
    try {
      return (await SessionService.me()).data;
    } catch (error) {
      if (refusedWith(error, [401])) {
        return null;
      }
      throw error;
    }
  },
  staleTime: 60_000,
};

const instructorQuery = {
  queryKey: ["instructor"],
  queryFn: async (): Promise<boolean> => {
    try {
      await SessionService.instructor();
      return true;
    } catch (error) {
      if (refusedWith(error, [401, 403])) {
        return false;
      }
      throw error;
    }
  },
  staleTime: 60_000,
};

async function isInstructorOffTheRoster(queryClient: QueryClient) {
  return (
    !(await queryClient.fetchQuery(meQuery)) &&
    (await queryClient.fetchQuery(instructorQuery))
  );
}

export async function requireStudent(queryClient: QueryClient): Promise<Me> {
  const me = await queryClient.fetchQuery(meQuery);
  if (!me) {
    throw redirect({
      to: (await isInstructorOffTheRoster(queryClient))
        ? "/instructor"
        : "/sign-in",
    });
  }
  return me;
}

export async function sendInstructorToGroupSessions(queryClient: QueryClient) {
  if (await isInstructorOffTheRoster(queryClient)) {
    throw redirect({ to: "/instructor" });
  }
}

const signedIn = new AbortController();

export const untilSignOut = signedIn.signal;

export const dropWaitingRequests = () => signedIn.abort();
