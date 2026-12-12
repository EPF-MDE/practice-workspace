# practice-workspace

## 0.2.1

### Patch Changes

- [#250](https://github.com/EPF-MDE/practice-workspace/pull/250) [`42a8f09`](https://github.com/EPF-MDE/practice-workspace/commit/42a8f09a32a5bed5ffe44b0aa63c944adc696ab9) - A Step with a Competency Check can be sent only once every field is answered, its text fields included: it is sent once, so a question left blank stayed blank for good. Until then "Send my answer" is disabled and a line beside it says why; once one field is answered, it also names those still missing, such as `Still to answer: “Why that order?”, “Your estimate”`. The line is hidden once the workspace has closed. Other Steps can still be sent with one field answered ([#245](https://github.com/EPF-MDE/practice-workspace/issues/245)).
  
  **For a Course:** nothing to change in your content. On a Step holding a field with `correct=`, no field can be marked optional: put a question Students may skip in a Step of its own, with `optional=yes`. Answers already stored, incomplete ones included, stay as they are and cannot be completed. If a test or script of yours calls the API, `POST /api/competencies/{c}/steps/{step}/answer` now answers 422, names the blank fields by id and stores nothing when such a Step is incomplete. Each Step the API returns gains a boolean, `has_competency_check`.

- [#247](https://github.com/EPF-MDE/practice-workspace/pull/247) [`1479da9`](https://github.com/EPF-MDE/practice-workspace/commit/1479da9b68b55f1946e8e41425a3306c31a53c0e) - A release no longer reruns the full check before it builds: it requires that the tagged commit is on `main`, and refuses a tag on any other commit ([#244](https://github.com/EPF-MDE/practice-workspace/issues/244)).

- [#247](https://github.com/EPF-MDE/practice-workspace/pull/247) [`1479da9`](https://github.com/EPF-MDE/practice-workspace/commit/1479da9b68b55f1946e8e41425a3306c31a53c0e) - Releases are made with Changesets. Each version's notes are its section in [`CHANGELOG.md`](https://github.com/EPF-MDE/practice-workspace/blob/main/CHANGELOG.md), which the GitHub Release repeats; the notes of v0.2.0 and earlier stay in `docs/releases/`. A change a Course must act on has a paragraph starting **For a Course:** in its entry. The version is now in the root `package.json`, and tags stay `vX.Y.Z`.
