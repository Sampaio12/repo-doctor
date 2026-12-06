# repo-doctor 🩺

**Audit the health of any local Git repository — in seconds, with zero setup.**

`repo-doctor` scans your own repository and gives it a **score from 0 to 100**
(grade A–F) based on hygiene, security and documentation. It is a defensive
developer tool: it only reads your files, never modifies them, and never
prints secret values — it reports *where* a possible secret is, so you can
remove it and rotate it.

## What it checks

| Area | Checks |
| --- | --- |
| **Git** | dirty working tree, unpushed / unpulled commits, no commits in 30 days, stale branches (90+ days), contributor count |
| **Security** | accidentally committed secrets (AWS keys, GitHub tokens, JWTs, private keys, passwords, database URLs with credentials), sensitive files (`.env`, `id_rsa`, `*.pem`) |
| **Files** | files larger than 1 MB, file count, total size, languages, lines of code |
| **Code** | `TODO` / `FIXME` / `XXX` / `HACK` markers |
| **Docs** | missing `README.md`, `LICENSE`, `.gitignore`, dependency manifests |

## Installation

Requires Python 3.9+ and `git` (optional — the audit still works without a repo).

```bash
git clone https://github.com/Sampaio12/repo-doctor.git
cd repo-doctor
pip install -e .
```

No third-party dependencies: standard library only.

## Usage

```bash
# Audit the current directory
repo-doctor

# Audit another repository
repo-doctor ~/projects/my-app

# Markdown report to a file
repo-doctor ~/projects/my-app --format md --output report.md

# JSON report (for CI or dashboards)
repo-doctor . --format json --output report.json

# HTML report
repo-doctor . --format html --output report.html

# Fail CI when the score drops below 80
repo-doctor . --fail-under 80

# Tweak the thresholds
repo-doctor . --large-file-mb 5 --stale-branch-days 30
```

### Example output

```
repo-doctor  /home/user/projects/my-app
Score: 82/100  (grade B)

Repository
  branch:        main
  commits:       214 total, 12 in the last 30 days
  contributors:  3
  working tree:  dirty

Files
  files:         148
  lines of code: 9420
  total size:    2.4 MB
  languages:     Python (96), Markdown (12), Shell (4)

Findings
  [!] [git] Working tree is dirty: 0 staged, 2 modified, 1 untracked
      -> Commit or stash changes so the tree is clean.
  [!] [docs] Missing recommended files: LICENSE
      -> README, LICENSE and .gitignore make a repo usable by others.
  [i] [code] 7 TODO/FIXME markers in the code
      -> Triage them into issues so they are not forgotten.
```

## Use it in CI

```yaml
# .github/workflows/repo-health.yml
- name: Repo health check
  run: |
    pip install -e .
    repo-doctor . --fail-under 75 --format md --output health.md
```

## How scoring works

Start at 100 and lose points: **−20** for possible committed secrets,
**−15** per sensitive file (`.env`, private keys…), **−10** for not being a
git repo, **−5** per missing doc file, dirty tree, stale branches, large
files or being behind the remote. Grades: A ≥ 90, B ≥ 75, C ≥ 60, D ≥ 40,
otherwise F.

## Safety & privacy

- **Read-only.** `repo-doctor` only runs `git status`, `git log` and
  `git branch`. It never commits, pushes or edits anything.
- **Secrets are never printed.** Findings contain file, line and pattern
  name only. If a secret is found, remove it with
  [`git filter-repo`](https://github.com/newren/git-filter-repo) or BFG
  **and rotate the credential** — deleting the file alone is not enough.
- **Local only.** Nothing is uploaded anywhere. Reports stay on your machine.

## Development

```bash
python -m unittest discover -s tests -v   # run the test suite
python -m repo_doctor .                    # audit this repo (dogfooding)
```

## Project structure

```
repo-doctor/
├── repo_doctor/
│   ├── __init__.py      # version & metadata
│   ├── __main__.py      # python -m repo_doctor
│   ├── cli.py           # argument parsing & exit codes
│   ├── checks.py        # file inventory, hygiene checks, scoring
│   ├── gitinfo.py       # read-only git inspection
│   ├── report.py        # text / Markdown / JSON / HTML rendering
│   └── secrets.py       # defensive secret-pattern detection
├── tests/               # unittest suite (real temp git repos)
└── examples/            # sample reports
```

## License

MIT — see [LICENSE](LICENSE).

---

## 🇧🇷 Em português

O **repo-doctor** é uma ferramenta de linha de comando em Python que faz um
"check-up" de qualquer repositório Git local e dá uma **nota de 0 a 100**.

Ele verifica: árvore suja, commits não enviados, branches abandonadas,
arquivos grandes demais, `TODO`s esquecidos, falta de `README`/`LICENSE`/
`.gitignore` e — o mais importante — **segredos commitados por acidente**
(chaves AWS, tokens do GitHub, JWTs, senhas, chaves privadas, `.env`).

É uma ferramenta **defensiva**: só lê os arquivos, nunca modifica nada e
nunca mostra o valor do segredo encontrado — só o arquivo e a linha, para
você remover e trocar a credencial.

```bash
repo-doctor                 # audita o diretório atual
repo-doctor . --format md --output relatorio.md
repo-doctor . --fail-under 80   # falha no CI se a nota for menor que 80
```
