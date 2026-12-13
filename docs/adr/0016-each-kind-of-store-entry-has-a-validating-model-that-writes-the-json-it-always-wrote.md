# Each kind of Store entry has a validating model that writes the JSON it always wrote

Every Store entry's payload was a plain dict, and what each kind held was only written in comments beside its kind. Nothing checked it: a caller could store a field under another name, and every reader indexed the dict by string. A Send is a GitHub comment that is never rewritten (ADR-0005; one exception is below), so the shapes cannot change under the entries already stored. **So each kind of entry has one Pydantic model in `app.store`, which every send takes and every read of the record returns, and which writes exactly the JSON the dicts wrote.**

- **Pydantic, not TypedDict.** What GitHub answers is untrusted input, parsed with a schema at the edge (CODING_STANDARDS.md), and a TypedDict validates nothing at runtime.
- **A field left at its default is not written.** An optional field is written only when it holds something, so no `null` or `false` key appears that the dicts never wrote. A Self-assessment level's `link` has no default, so it is written as `null` as before.
- **Reading is lenient on what it does not know.** An unknown kind is skipped, and a key no model names is ignored, so an older Engine reads entries a newer one wrote. A drawing's `commit` is optional, since the memory Store writes none; the GitHub Store reads a drawing without one from the data branch's tip.
- **A Send whose payload does not parse is skipped**, like an unknown kind, rather than failing the Student's whole record.
- **Withdrawing a declaration is its own method and its own model**, still written as an empty payload under the `declaration` kind, so its versions count with the declarations'.
- **The model is the payload, read by type.** A record is asked for the entries of a model, such as `record.latest(AnswerPayload, competency, step)`, and returns entries typed by it. The kind stays the stored string; each model names its own.
- **The snapshot of the Evidence panel stays a dict.** `app.evidence_panel` imports the Store, so the Store cannot import its model without a cycle.
- **The order of keys may differ** from what an earlier Engine wrote for an Evidence Plan. No reader depends on it.

## A renamed stored field is still read under its former name

The Store never rewrites an entry (but for the one exception below), so a field renamed after entries were written under its former name is **written under its new name and read under either**. In November 2026 the declaration's `note` became `what_to_read`, `access` became `access_when_declared` and `repository` became `repository_path` (#49, #58). `DeclarationPayload` reads each through a validation alias beside the field, and the Store's contract suite holds both shapes. The front end's `evidenceDrafts` does the same for a draft kept in the browser as `{url, note}`: dropping it would lose a draft the Student typed, for a rename they cannot see. Rewriting the stored entries was rejected, since a person may point at the comment that holds one. Renaming only the Evidence panel's response, and keeping `note` in the request and the Store, was rejected too: the same idea would have two names, which CODING_STANDARDS.md's "One name per idea" refuses.

The Evidence panel snapshot kept with an Evidence Plan is the exception: the Engine never reads it back, so it takes the new names and older snapshots keep the former ones.

## Amended: one course rewrites five field ids in its Store, once

In one course, five Competency Check field ids carried the prefix of the wrong point. **In December 2026 its Instructor decided to rename them in the Course folder and to rewrite the stored answers that hold them: a single exception to "The Store never rewrites an entry".**

- **What is rewritten: the names of five keys**, in the `answer` entries of two Steps of one Competency. Each entry is edited in place, so a link to its comment still leads to it, and its values, version, author and creation time stay unchanged.
- **Unlike a renamed payload field, the ids are not read under either name.** They belong to the course's material, not to the Engine's models, and the Instructor chose to leave no second name behind.
- **How it is kept safe.** A private copy of each entry is made first, each rewritten entry is read back and compared with its copy, and the rewrite runs on staging's Store before production's.
- **The rule stands for everything else.** A renamed payload field is still read under its former name, and the Engine gets no tool for migrating the Store.

## Considered options

- **TypedDicts.** Rejected: no runtime check, and an absent key still reads as a `KeyError` far from the Store.
- **Strict reading, refusing an unknown key.** Rejected: it would drop entries an older or a newer Engine wrote.
