# Wave 2 inputs — cross-cutting items collected during Wave 1

Each item spans packages, so it is filed once, in the owning repo, in Wave 2.
Sources are the per-package reports; verify before filing.

## Ports

| Port | Claimants | Source |
|---|---|---|
| 8080 | resource-manager (binds); heartbeatmonitor code default; snapshot-viewer code default; fts bare-run default; downtime-logger's mock SOAP server | resource-manager, HBM-006, snapshot-viewer, fts, downtime-logger reviews |
| 8001 | snapshot-viewer `server.yaml`; downtime-logger `local.yaml` (the config the control-room launch actually runs) | SV-012, DTL-013 |
| 5003 | fts (binds via start script); heartbeatmonitor's shipped YAML | fts review, HBM-006 |
| 1973 | shifter-tools `resource_manager_port`; resource-manager never binds it | resource-manager review (pending shifter-tools side) |

Recommendation to evaluate: generate every package's port from one registry (desktop `apps.yaml`) instead of
code defaults + YAML + start-script exports that each disagree.

## Topology — copies that disagree on MC-2 node counts

| Source | trk | calo | Notes |
|---|---|---|---|
| mu2edaq-diskwatcher `tools/make-node-configs.sh:48-49` | 14 | 8 | strict subset |
| mu2edaq-operations `scripts/nodes_config.yaml:55-56` | 18 | 14 | |
| mu2edaq-power-recovery `config/topology.yaml:95-96` | 18 | 14 | |
| mu2edaq-power-recovery `config/power-sequence.yaml:97-98` | 14 | 11 | same package as topology.yaml |
| mu2edaq-cluster-tools `config/mu2e_daq.yaml` | ? | ? | pending |
| shifter docs `cold-start.md` / `flash-firmware.md` | — | 01..14 / 01..12+14 / 01..12 | flagged on the live site |

## Cross-package defects already resolved to one owner

- **reaper ↔ fts data loss** — filed once as FR-002 (S1) in file-reaper, cross-ref FTS-001; FR-001 (path-only gate) + FTS-002 (no re-transfer of a known path).
- **downtime-logger SUB vs dashboard PULL** — DTL-001 (S3) owns it; DASH-002 superseded.
- **bigredbox requirements.txt names discovery** — DISC-016 owns it; BRB-004 retired (same fingerprint). Regression: removed in `45805cc`, restored by merge `6ed76a5`, shipped by PR #15 `c557be3`.
- **file-reaper's Big Red Box call uses the wrong keyword** — FR-011 owns it; BRB-005 retired.
- **phone-notification ZeroMQ listener vs dashboard schema** — PNS-001 (S3); dashboard side needs no issue.

## Superproject and documentation corrections (mu2edaq-main / mu2edaq-documentation)

- `DAQ-ControlRoom-Testing.md:88` says heartbeatmonitor takes only `-c`; the parser accepts `--config` too
  (`heartbeat_monitor.py:467`) and the start script passes `--config`.
- `mu2edaq-fts/docs/INTERFACES.md` — two small inaccuracies found by the file-reaper review: an
  already-absent file is a `vanished` skip in the reaper, not a success; `filepath` is absolute only if
  fts's `source_directory` is (`fts/config.py:163` does not apply `abspath`).
- `mu2edaq-controlroom-setup/config/apps.yaml:44` runs bigredbox in both `shift-main` and `shift-aux`
  (displays :1 and :2, same host and account); the shared `/tmp/daq_alert.pid` stops the second listener.
- The live pager runs from this superproject checkout (`org.mu2edaq.notify-server`) — a deployment finding
  for the superproject README, beyond PNS-007.

## Suite-wide patterns (one tracking issue each, in mu2edaq-main)

- No CI on packages with large test suites (diskwatcher 314, snapshot-viewer 101, bigredbox 110,
  file-reaper 199, phone-notification 185, discovery 60, ...).
- LICENSE says MIT while `pyproject.toml` says BSD-3-Clause or Apache-2.0 (discovery, snapshot-viewer,
  phone-notification, downtime-logger).
- `SO_REUSEADDR` on UDP listeners defeats single-instance guards on Linux (heartbeatmonitor, bigredbox).
- Flask development server used in production (dashboard, diskwatcher, heartbeatmonitor).
- Unauthenticated destructive or secret-revealing web routes (dashboard `/api/clear`, fts `/config`,
  file-reaper `/config`, phone-notification admin with OIDC off, snapshot-viewer forgeable session).

## From the control-room review (2026-10-06)

- **Session layout conflict.** `mu2edaq-controlroom-setup` changed to three sessions on mu2e-mgr-01
  (`dcs-main` :1/5951, `shift-main` :2/5952, `trig-main` :3/5953) in `da08771` (2026-06-25); the superproject's
  `DAQ-ControlRoom-Instructions.md` and `DAQ-ControlRoom-Testing.md` still describe the old six-session layout,
  and the smoke test's `--session daq-dl2` exits 1 against the shipped config. Staged as CRS-002; the superproject
  docs need their own correction once the live layout is confirmed.
- **CRS-001 (verified by orchestrator):** `crs-app:118` execs start scripts via their `~/controlroom/bin` symlink;
  no app start script resolves symlinks (`SCRIPT_DIR` via `dirname BASH_SOURCE`, no `readlink`/`pwd -P`), so the
  `cd "$SCRIPT_DIR"` lands in `~/controlroom/bin`. One fix in crs-app (exec the realpath) covers all twelve.
- `mu2edaq-desktop/docs/INTERFACES.md` §1.5 says "nine of twelve" apps lack a session; correct count is eight.
- `mu2edaq-discovery/doc/INTERFACES.md` §1.4 says no package sends unsolicited ANNOUNCE; the VNC sidecar does,
  every 30 s by default (`mu2edaq-controlroom-setup/server/start-vnc-session.sh:15,63`).
- **Retiring mu2edaq-controlroom** needs an unattended-renewal mode in mu2edaq-kerberos first. Route a new issue to
  `Mu2e/mu2edaq-kerberos` (currently only described inside CR-001). Seven doc references still name
  `mu2e-krb-cron.py` as the remedy: controlroom-setup (CRS-008), reverse-proxy, and the superproject.
- `mu2edaq-controlroom` cron (CR-002) `kdestroy`s the operator's personal ticket; CR-003: keytab paths hard-coded to
  one user's home, and `GetTicket.sh` is configured for a DUNE principal.

## From the identity review (2026-10-06)

- **Wave 4 hazard — mu2edaq-kerberos.** The review branch sits on `66e7b7f` (the three never-pushed commits
  `f89d521`, `8a1ca5a`, `66e7b7f`, written on `feature/standards-cleanup`). Local `main` has since advanced to
  `00724ad` (v1.2.0), 5 commits ahead of `origin/main`, none pushed. v1.1.0 already closes the signal, KRB-012 and
  KRB-013 gaps on the native paths. Before pushing: decide with the owner whether to rebase the review commits onto
  `main` and re-validate each finding against v1.2.0 (KRB-001 is confirmed still present at v1.2.0 line 350), and
  note that pushing the branch publishes those three commits.
- `mu2edaq-power-recovery/src/.../creds/ticketsource.py:13-15` says `vault-client identities` needs no Vault token;
  it does. `vault-client list` is the token-free command. Belongs to power-recovery — check its review caught it.
- **BOOT-001 (S2):** Bootstrap's default `Host *` sets `ForwardAgent yes` and `ForwardX11Trusted yes`, and the
  `*.fnal.gov` block delegates GSSAPI credentials, all reaching shared `mu2edaq`/`mu2eshift`/`mu2edcs` accounts.
  Cross-check against controlroom-setup's CRS-007 (credentials delegated into shared accounts) — same pattern.
- Bootstrap has no ssh entries for `g2gateway01` or `mu2e-mc1-worker-NN`; cluster-tools routes `mu2e-dl-01` directly
  while Bootstrap jumps — a routing disagreement between the two ssh-config sources.

## Wave 4 — packages whose default branch moved after the review branch was cut

Review commits are docs-only and almost entirely new files, so each should rebase cleanly; re-validate
findings against the new head before filing.

| Package | Review branch base | Current head | Notes |
|---|---|---|---|
| mu2edaq-power-recovery | `8f1746f` | `origin/main` `dc91bb2` (v0.2.0, 2026-10-06, PRs #26-#33, closed #1-#24) | Reviewed against `dc91bb2` already. Foreign dirty `requirements.txt` blocks a fast-forward — resolve with the owner first. Superproject gitlink still `40fbe02`. |
| mu2edaq-kerberos | `66e7b7f` | local `main` `00724ad` (v1.2.0), unpushed | Pushing publishes 3 never-pushed commits. |
| mu2edaq-file-reaper | fast-forwarded to `main` `b4524a1` on 2026-10-06 | — | already current |

Also: PWR-004 — `mu2e-mgr-01` is in power-recovery's topology but missing from `daq-operations`
`nodes_config.yaml` (the only difference between those two files). PWR-012 corrects the brief: power-recovery
does **not** pass `--org mu2e`; the organisation comes from `VAULT_ORG` or mu2edaq-kerberos's default.
power-sequence skips 12 MC-2 inventory nodes (10 with BMCs); only `trk-15..18` is recorded as deliberate.

## From the operations / shifter-tools review (2026-10-06)

- **Foreign commit on the review branch.** `mu2edaq-shifter-tools` `4cc46ad` (2026-10-06 13:05) black-formats
  `tests/conftest.py` and `tests/test_tools.py`; made by another session before this review ran. Decide with the
  owner whether it rides in the review PR or is moved to its own branch before Wave 4.
- **Live-site overwrite hazard.** `mu2edaq-operations/shifter/deploy.sh` rsyncs to the same path as
  `mu2edaq-documentation` (`mu2egpvm02:/web/sites/m/mu2e-exp.fnal.gov/htdocs/online/`). Running it would publish
  the July copy over the corrected site. Raises the urgency of OPS-008 (pointer README) — surface to the user.
- **IPMI safety, calibrate together.** PWR-001 (S1: `mu2e-ipmi-tool` misses the two-word `power off` alias and
  skips dry-run and protection) and OPS-003 (S3: `mu2e_ipmi.sh` spares core nodes only for the exact string
  `chassis power off`, so `power cycle|reset|soft` hit both gateways, dcs-01 and mgr-01). Cycling the gateways
  cuts all remote access to MC-2; consider OPS-003 at S2 when filing. power-recovery passes the BMC password on
  stdin (`ipmitool -E`), so OPS-002's argv exposure does not apply there.
- **Two more topology copies:** operations `scripts/node_list.sh` (used by every shell script; differs from
  `nodes_config.yaml`, which only the Python tools read) and shifter-tools `data/daq_nodes.json` (30 of 38 names
  do not resolve). Total is now eight.
- **Port 1973** is only ever printed (`daq-read-config resource-manager-port`); nothing connects to it. RM-008
  owns it; shifter-tools appended evidence.
- **STM / calo setup argument.** shifter-tools' example passes `calorimeter`; `setup_ots.sh` accepts only `calo`
  (ST-007). The otsdaq-mu2e-config review is checking what `setup_ots.sh` accepts for STM.
- No tunnel forwards :8443 on either gateway — no evidence for the OTS gateway01/02 dispute from the tunnels.
- ST-011: `tunnels.yaml` gives gateway01 and gateway02 the same offset, so only one binds.

## From the CFOControl / runlog-db / dataformat-viewer review (2026-10-06)

- `DAQ-ControlRoom-Testing.md:92` says dataformat-viewer "announces only while listening"; it announces at
  launch (DFV-006). Fix the doc line, or let the DFV-006 fix make it true.
- RL-001 (S1) applies to production mode (Docker, 0.0.0.0, open allauth signup). Every control-room launch is
  forced into development mode (`start-mu2e-rundb-viewer:39`, ahead of `.env`) — RL-002. Before filing, establish
  whether any host runs production mode; if none, RL-001 is latent and S2 may be the fair rating.
- The MacroMaker UDP :5000 listener is otsdaq-utilities' `MacroMakerSupervisor` (`RemoteControlWorkLoop`), not
  `CFOFrontEndInterface`; it runs every UDP request as `NO-USER` with `allUsers: 255`. otsdaq-utilities is not in
  the superproject.
- artdaq-core-mu2e lead (passed to its agent): `DTC_DMAPacket::ConvertToDataPacket` writes the subsystem ID to
  word 1 bits 14:12 (`DTC_DMAPacket.cpp:21`); the reader takes word 2 bits 15:13 (`:43`).
- Data Header subsystem-ID labels: YAML and spec say 7 = TDAQ, 3 and 6 reserved; the overlay enum says
  3 = Other, 6 = MobileSync, 7 = Unused.
- runlog-db's data source is otsdaq-mu2e `RunInfoPlugins/DBRunInfo` (shared PostgreSQL, schema
  `OTSDAQ_RUNINFO_DATABASE_SCHEMA`); manifest edge uses `via: postgres-read`, now in the contract vocabulary.

## Wave 4 decision for the user — where security write-ups may go

Visibility: `mu2edaq-main` **public**; `mu2edaq-documentation` private; packages mixed (public: phone-notification,
runlog-db, power-recovery, file-reaper, ...; private: dashboard, fts, snapshot-viewer, config, ...). The published
site `mu2e-exp.fnal.gov/online/` is behind Fermilab SSO (redirects to the Shibboleth IdP), so readable by every
Fermilab account.

- Pushing a package's `ISSUES-PENDING.md` (and, for some, ARCHITECTURE/INTERFACES prose) to a **public** repo
  discloses unfixed S1/S2 defects exactly as filing public issues would.
- `mu2edaq-main/docs/mega-review/` (WAVE2-NOTES, PROJECT-STATUS.html, tracker-template, the doc-repo staged issues)
  names S1 defects; pushing the superproject branch publishes them.
- Wave 3 policy already applied: the published daq-expert site carries no finding-level detail; full detail
  lives only in `daq-expert-markdown/` in the private documentation repo.

Options to put to the user before any push: (a) push as-is (equivalent to public filing); (b) keep
`ISSUES-PENDING.md` and `docs/mega-review/` out of public repos and move them to the private documentation repo;
(c) push with S1/S2 security items redacted until fixed.

## From the commandline-tools / cluster-tools review (2026-10-06)

- **Committed otsdaq CookieCode (verified by orchestrator, value not recorded):** `otsdaq-mu2e-crv/UserWebGUI/js/mu2e.js:21`,
  512 hex chars, tracked in a PUBLIC repo since `384409a` (2024-12-05); reportedly grants configuration writes.
  Passed to the crv agent to assess and stage. Already public ~10 months, so filing adds no disclosure; the otsdaq
  admin should invalidate it regardless of whether it still works.
- **TFM port default (CLT-001, S2):** every commandline-tools profile without `tfm_url` resolves the TFM to port 3047,
  a CRV-specific constant, so `daq-state --instance tracker` silently shows CRV state. Same class as the shifter
  `-L 3025` bug.
- **FEMacros format disagreement (CLT-006):** commandline-tools parses `FEMacros` on `:` with no tooltip;
  `otsdaq-mu2e/.../Mu2eHardware.js:153` and CFOControl parse `;` with a tooltip. Answers the open question in
  `mu2edaq-CFOControl/docs/INTERFACES.md` §2.1.
- **OTS URL scheme/ports (CLT-008):** commandline-tools' HOWTO uses `https://localhost:3075`; the shifter docs use
  `http`, put CRV on 3085, and forward neither gateway+1 nor 3047.
- **Topology:** cluster-tools `config/mu2e_daq.yaml` = 14 trk / 8 calo (matches diskwatcher), and `mu2edaq-config`
  vendors three identical copies. Running list: 14/8 (diskwatcher, cluster-tools ×4 incl. config copies),
  18/14 (operations YAML, power-recovery topology), 14/11 (power-sequence), node_list.sh, daq_nodes.json, shifter docs.
- Closeable: `Mu2e/mu2edaq-cluster-tools#4` (fixed by `905d344`).
