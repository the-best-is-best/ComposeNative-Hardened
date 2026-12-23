# ComposeNative Hardened

Windows x64 maintenance workspace for Compose Multiplatform 1.13.0.
The maintained Gradle bridge and sample use **Kotlin 2.4.21**. The original
Bitsycore catalog and published KLIBs retain their Kotlin 2.4.20 provenance.
The desktop application runs as a native executable with Skiko and SDL.
Gradle needs a build-time JDK.

## Run the Windows sample

Start at the repository root in a VS x64 Developer PowerShell. The source
path does not require any private comparison bundle. Use Python 3.14,
Git, MSVC 14.52.37025, SDK 10.0.26100.0, CMake 4.4.4, Ninja 1.13.2,
Gradle 9.9.4 on JDK 21 and PowerShell 7.4 or later. Stop on any failed
command. On a fresh checkout, fetch the locked public inputs, then build
once into a new `build/build-r3` directory.

~~~powershell
python -B tools/sources.py --fetch-missing
python -B tools/windows.py build
~~~

When that source build already exists, start here. Staging checks the
source receipt, hashes, exports, link map and SVG behavior. The first Gradle
build needs the plugin, dependencies, native toolchain and bundled fonts.
Use `--offline` once the prerequisites are cached.

~~~powershell
python -B tools/stage_source.py
gradle -p sample --max-workers=2 mingwX64Test
gradle -p sample --max-workers=2 linkDebugExecutableMingwX64 linkReleaseExecutableMingwX64
gradle -p sample --offline -I ../tools/klib.init.gradle recordNativeInputs
python -B tests/check_provisioning.py
~~~

Run the sample manually from `sample/build/bin/mingwX64/releaseExecutable/NativeCanvas.exe`
or run both visible checks on an unlocked Windows desktop with the pointer idle.
The checks briefly position the sample on top, click its controls, send synthetic
Arabic characters to its window and close it. Keep the sample unobscured.

~~~powershell
./tools/smoke_windows.ps1 -Variant debugExecutable
./tools/smoke_windows.ps1 -Variant releaseExecutable
python -B tools/record_windows.py
~~~

The final command refreshes [the review record](evidence/windows-x64.json).
It checks hashes against the corresponding local outputs. Review generated
changes before committing. Only the source, small patch, notices and sanitized
evidence belong in Git. Keep binaries, private references, generated resources,
screenshots, build logs and machine paths out of the repository.

### What is integrated

[The included bridge](bridge/build.gradle) compiles the pinned MIT plugin's
actual sources, excluding its stock Windows provisioner. It carries the MIT
notice and uses the local plugin ID `local.composenative.hardened.bridge`,
version `1.13.0-2-hardened.2`. The bundled properties keep substitutions on
the original port version. [WindowsRuntime.kt](bridge/src/main/kotlin/WindowsRuntime.kt)
resolves only the source-built module
`local.composenative.hardened:skiko-runtime:0.156.1-mingw.1-expat.2.11.0-r3`
from the exclusive file repository in `build/native-repository/`.
The DLL and ICU classifiers are `windows-x64@dll` and `icu@dat`. Both are
hash-checked on provisioning for Debug, Release and debugTest. The ICU
file comes from the pinned Windows Skia archive. No global Maven installation
or plugin publication is needed.

The [isolated negative checks](tests/check_provisioning.py) replace stale
test sidecars and reject the stock DLL, wrong ICU and missing DLL. The
[smoke harness](tools/smoke_windows.ps1) checks the loaded DLL and mapped ICU
by full path and digest, checks for JVM modules at startup and after input,
then records only portable evidence. The Native pixel test exercises the
SVG-to-PNG path and verifies three colors. The executable checks also cover
a mirrored layout, dark theme, 125% Compose density, window resize, Arabic
input and normal shutdown. A manual Release image check showed joined Arabic
text alongside Latin and Greek. The precise font fallback face, physical
monitor DPI changes, IME behavior and complete ABI coverage remain open.

The source build reproduced the upstream comparison DLL exactly. Static
archives and linker maps are recorded individually for each build.
Each build has its own evidence. A second independently provisioned host,
Linux, macOS, distribution and downstream applications remain outside this run.

## Sources and ownership

| Input | Source | Revision |
| --- | --- | --- |
| Compose Multiplatform | [JetBrains plugin](https://github.com/JetBrains/compose-multiplatform/tree/v1.13.0) and [core](https://github.com/JetBrains/compose-multiplatform-core/tree/v1.13.0) | 1.13.0 |
| Compose Desktop Native | [Bitsycore bridge](https://github.com/bitsycore/compose-desktop-native/tree/v1.13.0-2) | 16b6dbe34c7b65715101ef3908511776562dc48b |
| Windows Skiko | [Bitsycore Skiko](https://github.com/bitsycore/skiko/tree/v0.156.1-mingw.1) | a2806950de0731a17849c7d472a0724b8d0a208a |
| Skia | [JetBrains m156](https://github.com/JetBrains/skia/tree/m156-6416302ae5) | 6416302ae5e66d164eb51100efb06c9eee332b99 |
| XML parser | [Expat after 2.11.0](https://github.com/libexpat/libexpat/commit/d2fde09e5503f8ff70750f92f37292be2748b15c) | Official Git archive pinned by commit and SHA-256 |

[sources.lock.json](sources.lock.json) records the tag commits, upstream catalog
(Kotlin 2.4.20), toolchain, archive hashes, original notices and known output.
The two sparse Git clones under `upstream/` preserve tag ancestry, license
files and upstream fetch URLs. Push URLs are disabled. Historical blobs outside
the sparse checkout may require network access. JetBrains CMP refs are recorded
without cloning JetBrains' repositories. Do not edit cached inputs.

Keep [Compose MIT](licenses/compose-MIT.md), [Skiko Apache 2.0](licenses/skiko-LICENSE)
and [Skiko NOTICE](licenses/skiko-NOTICE) intact. The source build notices directory includes the
Skia, Expat and other native notices collected for this private build, a change
notice and the upstream revision. The adapter patch is in patches/. Original authors retain their rights. No separate
distribution license for our work or redistribution approval has been granted.

## Revision 3 source and advisory evidence

The upstream parser still reports 2.11.0. The suffix r3 belongs to this
local build. The archive contains the complete unmodified upstream tree
through merge #1575. No individual Expat changes were reapplied. The
separate Skia adapter patch is unchanged. The archive includes the
[Expat authors' MIT notice](https://github.com/libexpat/libexpat/blob/d2fde09e5503f8ff70750f92f37292be2748b15c/expat/COPYING).
The build copies it verbatim and identifies the commit in CHANGES.txt.
The lock and review.json bind each CVE to its upstream PR and merge SHA.

| CVE-2026- | Upstream PR | Merge |
| --- | --- | --- |
| 137951 | [#1534](https://github.com/libexpat/libexpat/pull/1534) | `e263ba0223b802e24d2541f6140f667cef505e86` |
| 137992 | [#1537](https://github.com/libexpat/libexpat/pull/1537) | `ae1ada35c87169f48202ac37b007c27c92cc5a61` |
| 139881 | [#1542](https://github.com/libexpat/libexpat/pull/1542) | `506dc1424afcfea4837f3b402aa9de0ce44e08b4` |
| 141595 | [#1535](https://github.com/libexpat/libexpat/pull/1535) | `d6febd894fd9e1df62af203d16bd478f7e7e50b4` |
| 141596 | [#1545](https://github.com/libexpat/libexpat/pull/1545) | `c878885fe8fbee8b63ab2d7068be70c83cd7f1b4` |
| 154165 | [#1575](https://github.com/libexpat/libexpat/pull/1575) | `d2fde09e5503f8ff70750f92f37292be2748b15c` |

On 23 December 2026 GitHub reported all six PRs merged. Each of the
first five was the merge base when compared to the sixth. The independent
comparison passed 5,736 upstream checks and produced the same DLL SHA-256
as this build. The static archive hash differs. Check the upstream suite
from the repository root in a fresh test directory with the same VS shell.

~~~powershell
$src = 'build/build-r3/libexpat-d2fde09e5503f8ff70750f92f37292be2748b15c/expat'
cmake -S $src -B build/expat-tests-r3 -G Ninja -DCMAKE_BUILD_TYPE=Release -DEXPAT_SHARED_LIBS=OFF -DEXPAT_MSVC_STATIC_CRT=ON -DEXPAT_BUILD_TOOLS=OFF -DEXPAT_BUILD_EXAMPLES=OFF -DEXPAT_BUILD_TESTS=ON -DEXPAT_BUILD_DOCS=OFF
cmake --build build/expat-tests-r3 --target runtests
ctest --test-dir build/expat-tests-r3 -R '^runtests$' --no-tests=error --output-on-failure
~~~

## Historical revision 1 comparison only

The original reference.lock.json and manifest pins remain mandatory for
this comparison. Use a fresh output directory for the historical stage
when the recipe itself has changed. Existing evidence is immutable.

These optional checks require the original private comparison inputs. Python 3.14, Git,
MSVC 14.52.37025, SDK 10.0.26100.0, CMake 4.4.4 and Ninja 1.13.2 match the
reviewed environment. The Gradle probe uses Gradle 9.9.4 and a build-time JDK.
The Windows deployment runs Kotlin/Native and Skia without a JVM.

~~~powershell
python -B tools/sources.py
python -B tools/windows.py verify
python -B tools/windows.py stage
python -B -m unittest discover -s tests -v
$env:GRADLE_USER_HOME = "$PWD/build/probe-gradle-home"
gradle -p tests/consumer --offline --no-daemon --max-workers=1 --no-watch-fs --project-cache-dir "$PWD/build/probe-cache" verifyRuntime
~~~

Stop on an error. The first command checks both histories, 96 binding files
against Git objects, 13 locked inputs and the patch. The reference commands
use the privately transferred `inputs/reference/` bundle and verify its
pinned manifest and member hashes before loading the DLL. Repeating stage
compares existing files and rejects changes. The probe resolves the explicit
classifier in three independent configurations. It does not launch Compose.

The workspace-local file repository lives in `build/repository/`. Its
[Gradle classifier](https://docs.gradle.org/current/userguide/how_to_resolve_specific_artifacts.html)
is `local.composenative.hardened:skiko-runtime:0.156.1-mingw.1-expat.2.11.0-r1:windows-x64@dll`.
The associated `review` ZIP and POM follow the
[Maven layout](https://maven.apache.org/repositories/layout.html).
The DLL is a runtime sidecar. Applications still need compatible bindings,
SDL, `icudtl.dat` and their own resources. No files go to the user Maven cache.

## Source build details

In a fresh Git workspace, `python -B tools/sources.py --fetch-missing` is the
explicit network step for pinned public inputs. This does not recover private
evidence. Keep a verified backup of that bundle for the reference commands.
The build path is independent of that bundle.

~~~powershell
python -B tools/windows.py prepare
python -B tools/windows.py build
~~~

Each command needs a new output directory under `build/` (`prepare-r3`
or `build-r3`). Build does its
own preparation and can run independently. Preserve prior evidence before
a repeat. The source build compiles static Expat, applies the
[small Skia adapter patch](patches/skia-m156-expat-salt.patch) and rebuilds
the native Skiko C++ layer against the pinned Skia Windows archive. It
does not recompile all Skia or Kotlin. The adapter lets Expat supply its own
16-byte salt. The link map must exclude legacy parser objects embedded
inside Skia as well as the old salt API. The program checks exact output
identity, exports, imports and two SVG documents before writing a held
review record. Investigate differences before revising a pin.

See [historical verification](evidence/verification.json) and [roadmap](ROADMAP.md).
