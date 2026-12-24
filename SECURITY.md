# Security

Report security issues privately through the Security tab on GitHub. Include the version, operating system, and steps to reproduce with a minimal synthetic scene. Keep credentials and private show data out of public issues.

Use trusted Blender files, add-ons and executables. ZIP structure checks cannot authenticate a publisher. Verify release hashes against an independent trusted source when available. This software previews animation and does not certify flight safety.

Online updates query the public Kimyobu/FormationToolKit GitHub Releases API without credentials. No scene or drone data is sent. GitHub receives ordinary HTTPS request metadata. Disable periodic checks in Formation → 12 Setting, or disable online access in Blender. Download verification compares the asset with the SHA-256 digest from the GitHub API or the repository’s Stable release manifest, which cannot independently authenticate a compromised publisher. Automatic installation is off by default. Local ZIPs and rollback snapshots require a trusted source.
