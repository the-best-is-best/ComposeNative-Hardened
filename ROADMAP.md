# Maintenance roadmap

## 1. Local baseline

- [x] Pin CMP 1.13.0, Compose Native 1.13.0-2, Windows Skiko 0.156.1-mingw.1, Skia m156 and Expat 2.11.0. Keep the two upstream histories separate.
- [x] Replay the adapter patch, verify the imported Windows DLL and stage a private runtime classifier. Exercise debug, release and test resolution offline.
- [ ] Repeat the source build on a clean trusted Windows x64 host, compare against the imported reference and record the exact compiler, SDK, link map and outputs. The existing two identical builds predate this workspace.

## 2. Upstream and dependency maintenance

- [ ] Review upstream tag and commit ranges, including security fixes, before changing a pin. Check CMP plugin/core, Kotlin compiler and KLIB compatibility as one version matrix. Advance one reviewed revision at a time and retire patches when upstream incorporates them.
- [ ] Inventory linked code, build tools and runtime data separately. Track Skia DEPS, Expat, embedded zlib 1.3.0.1, image codecs, fonts, ICU and external SDL sources. Check upstream advisories and licenses, preserve changes and attribution, and obtain redistribution review for every deliverable. Keep unresolved findings visible.
- [ ] Build a small bridge integration around the pinned source. Its current WindowsSkiaDll.kt hardcodes the vendor group and provisions Debug and Release executables only. Its version override also derives the ICU version. Use a separate runtime dependency and verified ICU pin for both executable variants and Native tests. Prevent stock fallback, coordinate aliasing and stale copies.

## 3. Compatibility and samples

- [ ] Compare C entry points, names, ordinals, architecture, calling conventions, structure sizes, KLIB/API compatibility, runtime imports and ICU compatibility. Run a linked native caller and verify the loaded path and SHA-256 in the process.
- [ ] Create a small real Compose application and exercise startup, frame presentation, text shaping, Arabic RTL, font fallback, input, scaling, resize, SVG, image decoding and clean shutdown. Check packaged applications and debug tests separately without a runtime JVM.
- [ ] Windows x64 uses the MinGW target, Bitsycore bindings, a DLL and ICU sidecar. Linux x64/arm64 uses upstream Skiko 0.156.1 and OpenGL. macOS arm64 uses upstream Skiko 0.156.1 and Metal. Audit each platform's native libraries independently. Only Windows has local artifact evidence.

## 4. CI and adoption

- [ ] Start with manual jobs on repository-scoped trusted self-hosted runners, read-only source permissions, pinned actions, no fork PR execution, isolated workers and no publish credentials. Verify input hashes before build. Archive per-platform source, patch, toolchain, dependency, license and output checksum manifests with the SBOM, link map, test logs and loaded modules. Compare independent builds.
- [ ] Retain immutable local test coordinates. Before any wider distribution, review ownership, API policy, signing, update process and rollback. Assign distinct bridge and KLIB coordinates only when those components actually exist.
- [ ] After verification, integrate into a separate PrintCare review change. Update the bridge, testSkiko, native receipts, Gradle inventory, SBOM and advisory inputs together. Rebuild Full and Demo separately. Verify actual loaded modules, client ZIPs and custom Setup and reject any wrong vendor or derived identity. Keep Step 15 on hold pending that review.
