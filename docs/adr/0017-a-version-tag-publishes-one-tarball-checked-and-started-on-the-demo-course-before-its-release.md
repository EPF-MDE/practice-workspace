# A version tag publishes one tarball, checked and started on the Demo course before its release

ADR-0001 has a Course pin a released version of the Engine, and says each tag publishes an artefact without saying what it is. A Course's maintainer must be able to start it on their own machine and on their own host, with nothing but their Course folder and Instance settings, and a version once pinned must not change under them. **So a version tag, `vX.Y` or `vX.Y.Z`, runs `release.yml`: `npm run check`, then the build of one tarball, then its start on the Demo course with the memory Store and fake sign-in until `/api/health` answers with the tag, and only then the GitHub Release, with the tarball attached and `docs/releases/<tag>.md` as its notes.** A release that cannot start is never published.

- **The tarball holds `app/`, the front end's build as `static/`, the back end's Python packages in `vendor/`, `REVISION` and the licence, and no Course folder.** The packages are vendored for the Python and platform the Engine targets, Python 3.13 on x86_64 Linux, from `backend/uv.lock` with their hashes, as wheels only, so starting it downloads nothing and needs only that Python. The build refuses a tarball holding a `course.toml`, a `roster.csv` or the Demo course.
- **The health job starts the tarball as a Course does:** it checks out only the Demo course, not the Engine, and runs the extracted `app` with `PYTHONPATH=vendor`. Anything the tarball forgets fails there, not on a Course's host.
- **Each tag has its notes, written before it, with a "For a Course" section** listing the settings and content directives added or changed, which is what a Course reads to decide whether to move its pin. A tag without them stops at the first job, before anything is built.
- **The only token is the workflow's own**, with `contents: write` on the release job alone. Nothing goes to a package registry, so there is nothing else to publish to and no other secret to hold.
- **No cache is read or written.** A release is rare, and building from the lock files alone keeps a cache another workflow wrote (ADR-0014) out of what a Course runs.

## Considered options

- **A container image in GitHub's registry.** Rejected: it publishes to a package registry, and it ties a Course's host to a container runtime, when a tarball runs anywhere Python 3.13 does.
- **A wheel of the Engine on PyPI.** Rejected: a package registry again, and the front end's build and the Python version would have to ride in package data.
- **Release on the tag without starting the artefact.** Rejected: `npm run check` runs the Engine from the repository, not from the artefact, so a file the build forgot would only show on a Course's host.
