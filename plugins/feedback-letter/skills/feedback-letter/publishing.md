# Publishing a letter

Each Student has **one secret gist**, and each letter, whatever its version, is a revision of it: the link they were given first stays the only one. Each publication leaves one **mark**, a comment on the Student's issue in the Store. Everything here runs with the Instructor's own `gh`, whose token needs the `gist` scope.

## The mark

```text
<!-- feedback-letter version=2 date=2030-01-20 -->
Feedback Letter, version 2, published on 2030-01-20: https://gist.github.com/<owner>/<gist id>
```

Exactly these two lines, with the version, the publication's date in the Course's time zone and the gist's link; the letter's text stays in the gist. The Engine skips it, as any comment its Store App did not post (ADR-0005). It is the only thing this skill writes to the Store's issues.

It goes on the Student's issue with the lowest number. Look for it on all of them:

```sh
gh api --paginate "repos/$REPOSITORY/issues/$NUMBER/comments" \
  --jq '.[] | select(.user.type == "User" and (.body | startswith("<!-- feedback-letter version="))) | {at: .created_at, body}'
```

The Student's gist is the one the latest mark names. When two marks name different gists, ask the Instructor which one the Student reads, and revise that one.

## Before drafting: a gist or a question for every Student who gets a letter

Leave out the Students who get no letter: look for nothing and ask nothing for them.

1. Look for each Student's marks.
2. A Student whose marks already hold the version asked for: tell the Instructor, and ask whether to write it again.
3. For the Students with no mark, ask the Instructor whether a letter was already sent to each, and if so for its link, its version and its date. Say that you will mark each link they give. One question can list them all; a Student the answer does not cover is asked about again.
4. For each link given, check that it is a gist the Instructor can revise: `gh api "gists/<gist id>" --jq '{owner: .owner.login, public, files: (.files | keys)}'` answers, its owner is the login `gh api user --jq .login` gives, and it is secret. Then post its mark, with the version and date they gave: it is now the Student's gist. Otherwise say what is wrong with it, and ask whether to start a new gist.

Done when every Student who gets a letter has a gist, or the Instructor's word that this letter starts one.

## Once a letter has rested

The Instructor has reread the letter, nothing bothers them, and their judgement and the frame's dates are in it, as the skill's step 6 says. That covers the gist and its mark: do both. A gist keeps every revision readable, so what is published once cannot be taken back by the next version.

1. Check that `feedback-letter.md`, in the Student's folder, is the letter just shown, that its judgement is not empty and that no date placeholder is left in its frame; and look for the Student's marks again: one may date from after the approval. If a mark already holds this version, or names a gist other than the one `resting.md` gives, or any gist when it gives "no gist yet", ask the Instructor before going on.
2. With no gist yet, create it, which prints its link. Without `--public`, a gist is secret. The file's name and the description are the same for every Student, and name none:

   ```sh
   gh gist create --desc "Feedback Letter" <folder>/feedback-letter.md
   ```

   With a gist, replace its letter. `gh gist view <link> --files` gives the name of its file, `feedback-letter.md` unless the Instructor made it by hand; with several, ask which one is the letter:

   ```sh
   gh gist edit <link> --filename <the gist's file> <folder>/feedback-letter.md
   ```
3. Read it back, `gh gist view <link> --raw --filename <the gist's file>`, and compare it with that file. A revision that fails is that Student's failure: keep the gist, and never create a second one in its place.
4. Post the mark, from a file that holds its two lines:

   ```sh
   gh issue comment <number> --repo "$REPOSITORY" --body-file <folder>/mark.md
   ```

   When it fails, try once more. Still failing, or with no issue in the Store to mark, the letter is **published but not marked**: keep its link for the summary, since the next version will have no other way to find it.
