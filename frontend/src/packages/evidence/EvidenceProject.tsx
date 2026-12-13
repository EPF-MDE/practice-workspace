import {
  useMutation,
  useQueryClient,
  useSuspenseQuery,
} from "@tanstack/react-query";
import type { ReactNode } from "react";
import {
  type Access,
  type Declaration,
  type EvidencePanel,
  PracticeService,
} from "@/client";
import { Button } from "@/components/ui/button";
import { courseQuery } from "@/course";
import { cn } from "@/lib/utils";
import { READ_LEFT_LOOK_UP_RIGHT } from "@/packages/shared/columns";
import { type EvidenceDraft } from "@/packages/shared/drafts";
import { errorMessage } from "@/packages/shared/errorMessage";
import {
  evidencePanelKey,
  evidencePanelsKey,
  useEvidencePanel,
} from "./lib/panel";
import { NewTabLink } from "./lib/NewTabLink";
import { Sentence } from "./lib/Sentence";
import { pathsKey } from "@/packages/shared/pathKeys";

function AccessView({ access }: { access: Access }) {
  return (
    <div data-testid="access" data-status={access.status}>
      <p className={access.status === "readable" ? "" : "font-semibold"}>
        <Sentence text={access.message} />
      </p>
      {access.how_to_make_readable && (
        <p className="text-muted-foreground">{access.how_to_make_readable}</p>
      )}
    </div>
  );
}

function useReadsNothing() {
  return (
    useSuspenseQuery(courseQuery).data.read_when_none_declared === "nothing"
  );
}

export function useDeclarable(draft: EvidenceDraft) {
  const readsNothing = useReadsNothing();
  const address = draft.url.trim() !== "" || !readsNothing;
  return address && draft.what_to_read.trim() !== "";
}

type Props = {
  competency: string;
  draft: EvidenceDraft;
  onDraft: (draft: EvidenceDraft | null) => void;
  ridesWithClose: boolean;
  over: boolean;
  children?: ReactNode;
};

function useEvidenceRequests({ competency, draft, onDraft }: Props) {
  const path = { competency };
  const queryClient = useQueryClient();
  const changed = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: evidencePanelsKey }),
      queryClient.invalidateQueries({ queryKey: pathsKey }),
    ]);
  const check = useMutation({
    mutationFn: async () =>
      (
        await PracticeService.checkProjectAccess({
          path,
          body: { url: draft.url },
        })
      ).data,
  });
  const declare = useMutation({
    mutationFn: async () =>
      (await PracticeService.declareEvidenceProject({ path, body: draft }))
        .data,
    onSuccess: () => {
      onDraft(null);
      return changed();
    },
  });
  const withdraw = useMutation({
    mutationFn: async () =>
      (await PracticeService.withdrawEvidenceProject({ path })).data,
    onSuccess: changed,
  });
  return { check, declare, withdraw };
}

type Requests = ReturnType<typeof useEvidenceRequests>;

function DeclaredProject({
  competency,
  declared,
}: {
  competency: string;
  declared: Declaration;
}) {
  return (
    <>
      <p>
        For {competency}, the Reading Day reads{" "}
        <NewTabLink href={declared.url}>{declared.url}</NewTabLink> (declared{" "}
        {declared.for_every_competency && "for every Competency, "}
        {new Date(declared.declared_at).toLocaleString()}). What to read:{" "}
        {declared.what_to_read}
      </p>
      {declared.for_every_competency && (
        <p className="text-muted-foreground" data-testid="for-every-competency">
          Declared before each Competency could have its own: declare another
          below to change {competency} alone.
        </p>
      )}
    </>
  );
}

function Declared({
  competency,
  declared,
  over,
  withdraw,
  readsNothing,
}: {
  readsNothing: boolean;
  competency: string;
  declared: Declaration;
  over: boolean;
  withdraw: Requests["withdraw"];
}) {
  const queryClient = useQueryClient();
  return (
    <div
      data-testid="declared"
      className="flex flex-col gap-2 rounded-md border p-3 text-sm"
    >
      <DeclaredProject competency={competency} declared={declared} />
      <AccessView access={declared.access} />
      <div className="flex flex-wrap gap-3">
        {declared.access.status !== "not-checkable" && (
          <Button
            size="sm"
            variant="outline"
            onClick={() =>
              queryClient.invalidateQueries({
                queryKey: evidencePanelKey(competency),
              })
            }
          >
            Check again
          </Button>
        )}
        {!declared.for_every_competency && (
          <WithdrawButton
            competency={competency}
            over={over}
            withdraw={withdraw}
            readsNothing={readsNothing}
          />
        )}
      </div>
    </div>
  );
}

function WithdrawButton({
  competency,
  over,
  withdraw,
  readsNothing,
}: {
  competency: string;
  over: boolean;
  withdraw: Requests["withdraw"];
  readsNothing: boolean;
}) {
  return (
    <Button
      size="sm"
      variant="outline"
      disabled={over || withdraw.isPending}
      onClick={() => withdraw.mutate()}
    >
      {readsNothing
        ? `Withdraw it: nothing is read for ${competency} until you declare another`
        : "Withdraw it: back to the one the roster names"}
    </Button>
  );
}

function NothingDeclared({ competency }: { competency: string }) {
  return (
    <p className="text-sm" data-testid="nothing-declared">
      Nothing declared for {competency}: nothing is read for it until you
      declare its Evidence Project below.
    </p>
  );
}

function RosterEvidenceProject({
  competency,
  repository,
}: {
  competency: string;
  repository?: string | null;
}) {
  return (
    <p className="text-sm" data-testid="roster-evidence-project">
      Nothing else declared for {competency}: the Reading Day reads the Evidence
      Project the roster names
      {repository && (
        <>
          , <code>{repository}</code>
        </>
      )}
      .
    </p>
  );
}

function DeclareHelp({ panel }: { panel: EvidencePanel }) {
  return (
    <aside
      className="flex flex-col gap-2 text-sm min-[900px]:col-start-2 min-[900px]:row-span-2 min-[900px]:row-start-1"
      data-testid="declare-help"
    >
      <h3 className="text-xl font-semibold">Instructor's Evidence Reading</h3>
      <p data-testid="notice">{panel.help.notice}</p>
      <p>{panel.help.password_example}</p>
      <p>{panel.help.documentation_advice}</p>
      <p>{panel.help.copy_notice}</p>
      <p>{panel.help.examples}</p>
    </aside>
  );
}

type FieldProps = {
  draft: EvidenceDraft;
  over: boolean;
  edit: (next: Partial<EvidenceDraft>) => void;
};

function WhatToReadField({ draft, over, edit }: FieldProps) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="font-semibold">
        A note saying what to read: a branch, a folder, a pull request, a file,
        other links
      </span>
      <textarea
        name="evidence-what-to-read"
        rows={3}
        className="rounded-md border p-2"
        value={draft.what_to_read}
        disabled={over}
        onChange={(event) => edit({ what_to_read: event.target.value })}
      />
    </label>
  );
}

function addressPlaceholder(
  readsNothing: boolean,
  rosterProject: string | null | undefined
) {
  if (readsNothing) return "https://…";
  return `https://…, or leave it empty for ${rosterProject ?? "the one the roster names"}`;
}

function DraftFields({
  draft,
  over,
  panel,
  edit,
}: FieldProps & { panel: EvidencePanel | undefined }) {
  const readsNothing = useReadsNothing();
  const declared = Boolean(panel?.declaration);
  const rosterProject = declared ? null : panel?.evidence_project;
  return (
    <>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-semibold">
          {declared ? "Another Evidence Project" : "The Evidence Project"}: its
          https address, a repository or any other link
        </span>
        <input
          name="evidence-url"
          className="rounded-md border p-2"
          placeholder={addressPlaceholder(readsNothing, rosterProject)}
          value={draft.url}
          disabled={over}
          onChange={(event) => edit({ url: event.target.value })}
        />
      </label>
      <WhatToReadField draft={draft} over={over} edit={edit} />
    </>
  );
}

function DraftActions({
  competency,
  draft,
  over,
  ridesWithClose,
  declared,
  requests: { check, declare },
}: Pick<Props, "competency" | "draft" | "over" | "ridesWithClose"> & {
  declared: boolean;
  requests: Requests;
}) {
  const filled = useDeclarable(draft);
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button
        size="sm"
        variant="outline"
        disabled={!draft.url.trim() || check.isPending}
        onClick={() => check.mutate()}
      >
        Check access
      </Button>
      {!ridesWithClose && (
        <Button
          size="sm"
          disabled={over || !filled || declare.isPending}
          onClick={() => declare.mutate()}
        >
          {declared
            ? `Change my Evidence Project for ${competency}`
            : `Declare this Evidence Project for ${competency}`}
        </Button>
      )}
      {ridesWithClose && filled && (
        <span className="text-sm text-muted-foreground">
          It is declared for {competency} with your Evidence Plan when you
          confirm it, below.
        </span>
      )}
    </div>
  );
}

function ProjectHead({
  competency,
  panel,
  over,
  withdraw,
}: {
  competency: string;
  panel: EvidencePanel | undefined;
  over: boolean;
  withdraw: Requests["withdraw"];
}) {
  const declared = panel?.declaration;
  const readsNothing = useReadsNothing();
  return (
    <div className="flex flex-col gap-3">
      <h3 className="text-xl font-semibold">
        Your Evidence Project for {competency}
      </h3>
      {declared ? (
        <Declared
          competency={competency}
          declared={declared}
          over={over}
          withdraw={withdraw}
          readsNothing={readsNothing}
        />
      ) : readsNothing ? (
        <NothingDeclared competency={competency} />
      ) : (
        <RosterEvidenceProject
          competency={competency}
          repository={panel?.evidence_project}
        />
      )}
    </div>
  );
}

export function EvidenceProject(props: Props) {
  const { competency, draft, onDraft, over } = props;
  const panel = useEvidencePanel(competency);
  const requests = useEvidenceRequests(props);
  const { check, declare, withdraw } = requests;
  const failed = check.error ?? declare.error ?? withdraw.error;
  const data = panel.data;
  const declared = data?.declaration;
  const edit = (next: Partial<EvidenceDraft>) => {
    check.reset();
    onDraft({ ...draft, ...next });
  };

  return (
    <div
      className={cn(
        "grid items-start gap-3",
        data && [READ_LEFT_LOOK_UP_RIGHT, "min-[900px]:grid-rows-[auto_1fr]"]
      )}
      data-testid="evidence-project"
    >
      <ProjectHead
        competency={competency}
        panel={data}
        over={over}
        withdraw={withdraw}
      />
      <div className="flex flex-col gap-3">
        <DraftFields draft={draft} over={over} panel={data} edit={edit} />
        <DraftActions
          {...props}
          declared={Boolean(declared && !declared.for_every_competency)}
          requests={requests}
        />
        {check.data && <AccessView access={check.data} />}
        {failed && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(failed)}
          </p>
        )}
        {props.children}
      </div>
      {data && <DeclareHelp panel={data} />}
    </div>
  );
}
