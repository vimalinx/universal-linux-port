# Legal, Authorization, Privacy and Safety

This Skill supports interoperability, migration, preservation, security review, authorized reverse engineering, and reimplementation. It does not grant rights to software or data.

## Before analysis

Establish, to the extent practical:

- who owns or licenses the target;
- whether source, binaries, data, protocols and assets may be analyzed or redistributed;
- whether the intended jurisdiction permits interoperability reverse engineering;
- whether third-party codecs, fonts, models, trademarks, media, or patented formats have separate terms;
- whether user data contains secrets or regulated information.

Keep original artifacts immutable and record hashes.

## Unknown binaries

Do not execute unknown software directly on the host. Prefer a disposable VM with no sensitive accounts, isolated networking, controlled shared folders and snapshot rollback. A container or Wine prefix is not automatically a complete security boundary.

Static inspection scripts in this Skill never execute the target.

## Restricted mechanisms

Do not bypass DRM, activation, anti-cheat, access controls, or licensing checks merely to make an unauthorized copy work. Where such a dependency blocks a lawful migration, document it and choose an authorized compatibility path, replacement, clean-room reimplementation, or a reduced-scope product.

Kernel drivers, privileged services, hardware protocols and security software require additional threat modeling and testing.

## Clean-room boundaries

When legal or organizational policy requires clean-room work, separate behavior/specification capture from implementation, preserve provenance, and avoid copying protected expression. Reimplement documented interfaces and observable behavior with independently written code.

## Data and telemetry

Default to local authority over user data. Make network use, telemetry, crash reporting and AI access explicit. Agent adapters should operate under capability-scoped permissions and must not exfiltrate application data as a side effect of review or debugging.

## Truthfulness

Mark assumptions, compatibility wrappers, untested workflows and missing evidence. Never claim full parity, native implementation, performance improvement, or legal clearance without support.
