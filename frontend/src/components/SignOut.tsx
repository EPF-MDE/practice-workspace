import { Button } from "@/components/ui/button";
import { dropWaitingRequests } from "@/session";

export function SignOut() {
  return (
    <form method="post" action="/auth/logout" onSubmit={dropWaitingRequests}>
      <Button variant="outline" size="sm" type="submit">
        Sign out
      </Button>
    </form>
  );
}
