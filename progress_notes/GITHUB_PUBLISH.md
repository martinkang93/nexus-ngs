# Publishing this repo to GitHub

Local git is initialized on `main` with an initial commit. **Pushing requires your GitHub account** (the environment used for automation was not logged into `gh`).

## Option A — GitHub CLI (recommended)

1. Log in (one-time):

   ```bash
   gh auth login
   ```

2. From the repo root, create the remote repository and push:

   ```bash
   cd /Users/martinkang/projects/nexus_ngs
   gh repo create nexus-ngs --public --source=. --remote=origin \
     --description "Nexus multimodal variant interpretation prototype (v0.5 slice)" \
     --push
   ```

   Use a different name if `nexus-ngs` is taken: e.g. `nexus-ngs-prototype`.

   If the repo already exists on GitHub under your account:

   ```bash
   git remote add origin https://github.com/YOUR_USERNAME/nexus-ngs.git
   git push -u origin main
   ```

## Option B — GitHub website

1. Create a **new** repository on GitHub (empty, no README/license if you want a clean push).
2. Then:

   ```bash
   cd /Users/martinkang/projects/nexus_ngs
   git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git
   git branch -M main
   git push -u origin main
   ```

## SSH

If you use SSH remotes:

```bash
git remote add origin git@github.com:YOUR_USERNAME/nexus-ngs.git
git push -u origin main
```

## Note on git identity

This repo was given a local `user.name` of `martinkang` only so commits could be created without a global `user.name`. Adjust if you prefer:

```bash
git config user.name "Your Name"
```
