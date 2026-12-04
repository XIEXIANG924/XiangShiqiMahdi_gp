# Git workflow

Repository: [XIEXIANG924/XiangShiqiMahdi_gp](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp). Use `main` for reviewed shared changes.

| Contributor | Proposed development branch |
|---|---|
| Xiang | `feature/xiang-data-cleaning` |
| Shiqi | `feature/shiqi-road-candidates` |
| Mahdi | `feature/mahdi-hmm-evaluation` |

```sh
git clone https://github.com/XIEXIANG924/XiangShiqiMahdi_gp.git
cd XiangShiqiMahdi_gp
git switch main
git pull --ff-only origin main
git switch -c feature/xiang-data-cleaning  # Substitute your own branch.
# Implement and test only your agreed deliverables.
python -m pytest -q
git status --short
git add <your-files-and-handoff>
git diff --cached --stat
git diff --cached --check
git commit -m "feat(cleaning): detect implausible GPS jumps"
git push -u origin feature/xiang-data-cleaning
```

Check the staged diff and file list before pushing. Exclude raw and subset trajectories, data archives, local environment files, credentials, caches and generated notebook outputs with real traces. Inspect any intentionally shared fixture and confirm that it is synthetic or cleared for redistribution. The ignore rules are a guard against accidental staging.

Open a PR to `main`, for example `[Xiang][P1] Add GPS input validation and trajectory splitting`. Name the interface version, add the handoff link, list actual check commands and say what still needs review. Ask another member to check the code, tests, data policy and contract. Coordinate changes to shared files before editing. Update your branch from `main` without rewriting a teammate's work. Each member commits and pushes under their own authenticated identity.

For a new empty remote, a small README seed supplies the base for the first review PR. Member implementation branches should start from the reviewed bootstrap after it has merged.
