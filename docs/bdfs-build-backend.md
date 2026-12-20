# BDFS Build Backend Contract

## Decision

The Waydroid Toolkit delegates Android image-build orchestration to BDFS. The
previous `penguins-eggs` subprocess integration and global npm auto-install
path are removed from this build adapter. The toolkit does not install, update,
or silently substitute a build engine.

BDFS is intended to be the shared OS build-engine layer. The toolkit remains a
consumer: it owns Waydroid/Incus lifecycle and user-facing management, while
BDFS owns source resolution, build orchestration, packaging, and build
provenance under its own versioned contracts.

The Android adapter must fit the common BDFS OS-build API described in
[BDFS docs/os-build-api.md](https://github.com/Interested-Deving-1896/btrfs-dwarfs-framework/blob/feat/os-family-build-engine-contract/docs/os-build-api.md)
and the family ownership model in
[BDFS docs/os-build-engine-families.md](https://github.com/Interested-Deving-1896/btrfs-dwarfs-framework/blob/feat/os-family-build-engine-contract/docs/os-build-engine-families.md).
The first BDFS implementation lane is the existing Debian/Devuan/Ubuntu
pipeline (#29/#102), not a new parallel builder. BDFS PR #169 contributes a
nine-target daemon/CLI compile matrix; it does not yet prove rootfs/image
building or Android backend availability.

## Adapter protocol: `bdfs.android-build.v1`

The current toolkit adapter invokes the configured executable without a shell. Its `bdfs.android-build.v1` request is a family-specific consumer profile, not yet the common `bdfs.os-build.v1` envelope:

```text
bdfs-os build android --request-stdin
```

The executable is resolved from `BDFS_OS_BUILD_EXECUTABLE` (default: `bdfs-os`).
It receives one UTF-8 JSON object on stdin and must return one JSON image
manifest on stdout. Human-readable logs and diagnostics go to stderr. A
non-zero exit code is failure. The toolkit never forwards arbitrary command
arguments.

Request fields:

| Field | Meaning |
|---|---|
| `protocol` | Exact protocol identifier, `bdfs.android-build.v1` |
| `operation` | `build` |
| `family` | `android` |
| `variant` | Requested Android product family |
| `architecture` | Requested ABI |
| `output_directory` | Absolute output directory |
| `avb_sign` | Boolean request, subject to BDFS policy |

The response is currently the version-1 Waydroid image manifest understood by
`AndroidShared`, rather than the future common OS-build result envelope. BDFS
must not claim success until declared artifacts exist and their
hashes/provenance are recorded. The toolkit validates the manifest version
and variant and writes it to `waydroid-image-manifest.json`. A later protocol
migration must preserve this family manifest as a typed result within the
common API; do not break the consumer wire contract before both sides have
schema and fixture compatibility tests.

## Fail-closed behavior

- Missing BDFS executable is an error; no npm/pip/global auto-install occurs.
- Unsupported or unqualified targets must be rejected by BDFS.
- Build scripts, manifests, toolchains, and source revisions are BDFS policy,
  not caller-supplied shell fragments.
- Signing is a request only; BDFS must enforce its own key custody and signing
  authorization. The toolkit must never receive private signing keys.
- Build output is not a qualified release merely because the subprocess exits
  successfully. Provenance, artifact integrity, tests, and target qualification
  remain separate evidence.

## BDFS implementation status

This repository defines the consumer-side protocol. It does not assert that
the BDFS `bdfs-os build android --request-stdin` command is already implemented.
BDFS must implement and test the protocol before this adapter can perform a
real build. Until then, `wdt build` fails clearly when no compatible BDFS
executable is installed.

## Relationship to other projects

- BDFS: shared OS build engine and authoritative build provenance.
- Gkilinux: GKI base/overlay contracts, Android target/source inventory and
  qualification gates.
- Waydroid Toolkit: Incus/Waydroid runtime management and BDFS consumer adapter.
- Penguins-Eggs: independent project; not a required dependency of this build
  path. Existing Penguins-Eggs development and releases remain independent.


## Executable namespace

The native `bdfs` executable is reserved for BTRFS/DwarFS filesystem operations. The separate `eggs-ai` executable is an AI assistant for the Penguins-Eggs project. Neither is the OS-family build API. The OS build service must expose its own `bdfs-os` executable so these products remain independently versioned and do not collide.
