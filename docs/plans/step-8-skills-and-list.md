# Step 8: skills, documents and the full list

- **Goal:** an agent that knows nothing about Vas can operate it with one skill, and every point of "Testing and when it is done" has a result.
- **Written late.** This plan was written after the documents, not before them.

## Choices

- `docs/tools.md` is made from the program by `tools/make-docs.py`, so it cannot differ from it.
- `tools/check-errors.sh` compares the codes in the program with `docs/errors.md`.
- The test with a fresh agent is only prepared. `tools/fresh-agent.py` builds the cluster and plants the faults, and a rehearsal on GitHub without an agent shows that the faults are there and can be repaired.

## Tasks

- [x] The operator skill and the developer skill
- [x] `docs/tools.md` and `docs/errors.md`
- [x] README: install, switch, and what does not work yet
- [x] `evals/fresh-agent.md`, for the owner to run
- [ ] The rehearsal of the fresh-agent test on GitHub
- [x] `tests/official.py`: the official network tests of Kubernetes
- [ ] `tests/speed.py`: speed, size and memory
- [ ] The full list in [the progress file](progress.md)

## End check

Each point of the list has a result. What was not tested says so.
