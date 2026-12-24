# Building a package

PUR deliberately does not execute build recipes during ordinary validation.

## Requirements

- Run as a non-root user. UID 0 is refused.
- bubblewrap (bwrap) with user namespaces enabled.
- dpkg and dpkg-query.
- Every item in dependencies.build already installed on the host.
- Network access for the HTTPS source download. The actual build sandbox has no network.

PUR does not install arbitrary dependencies or modify APT sources.

## Build commands

~~~sh
python3 tools/pur.py validate package-name
python3 tools/pur.py source-verify package-name
python3 tools/pur.py build package-name
python3 tools/pur.py build package-name --repeat
~~~

The repeat option performs two independent sandbox builds and compares the SHA-256 hashes of the resulting .deb files. Matching hashes are evidence for that tested environment and input; they are not a universal reproducibility guarantee.

## Recipe interface

The build script receives PUR_NAME and PUR_VERSION; PUR_ARCHITECTURE, set to all or the native Debian architecture; PUR_SOURCE_DIR, containing the safely extracted upstream archive; PUR_OUTPUT_DIR, the only writable output directory exposed in the work area; PUR_ARTIFACT, the expected artifact path; SOURCE_DATE_EPOCH=0; HOME under the temporary build workspace; and TMPDIR=/tmp.

The script must be deterministic and non-interactive. It must create exactly the filename declared in pur.toml. It also receives PUR_RUNTIME_DEPENDENCIES, PUR_OPTIONAL_DEPENDENCIES and PUR_BUILD_DEPENDENCIES as space-separated package names. PUR_DEPENDENCY_DIR contains the .deb artifacts built from the recipe's transitive PUR dependencies; the recipe may inspect or unpack them into its own unprivileged staging directory. PUR does not install these packages into the host. The output and dependency artifacts are copied to the caller's current directory under dist/, each accompanied by build metadata.

## Isolation behavior

The tool requires bubblewrap and uses --unshare-all, --new-session and --cap-drop ALL. It mounts /usr and the host toolchain read-only, creates an isolated /tmp, clears the environment, and binds only a temporary build directory as writable. It does not mount the user's home directory, SSH agent, Git credentials, project checkout outside the copied recipe, or environment secrets. The sandbox network namespace is unshared.

If bubblewrap or namespace creation is unavailable, the build fails. There is no fallback to executing the script directly. This is a practical local sandbox, not a substitute for a hardened disposable VM or a dedicated build farm.

## Source archive rules

PUR downloads one HTTPS tar archive and verifies SHA-256 before extraction. It refuses archive paths that escape the extraction directory, symlinks, hard links, device nodes, FIFOs, unsupported member types, more than 100,000 entries or more than 1 GiB of expanded regular files. ZIP and VCS sources are not supported by schema version 1.

## After a build

Inspect the artifact and build-info file. PUR does not install it or publish it to an APT repository. The project does not currently operate a binary distribution service.
