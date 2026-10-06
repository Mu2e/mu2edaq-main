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
