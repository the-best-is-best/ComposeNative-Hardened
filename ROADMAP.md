# Maintenance roadmap

## 1. Local baseline

- [x] Pin CMP 1.13.0, Compose Native 1.13.0-2, Windows Skiko 0.156.1-mingw.1, Skia m156 and Expat 2.11.0. Keep the two upstream histories separate.
- [x] Replay the adapter patch, verify the imported Windows DLL and stage a private runtime classifier. Exercise debug, release and test resolution offline.
- [x] Rebuild in a clean Windows x64 output directory and compare the DLL to the pinned reference. The source build matched all 970 exports and the expected DLL SHA-256. See [Windows evidence](evidence/windows-x64.json).
- [ ] Confirm reproducibility on a second independently provisioned trusted host.

## 2. Upstream and dependency maintenance

- [ ] Review upstream tag and commit ranges, including security fixes, before changing a pin. Check CMP plugin/core, Kotlin compiler and KLIB compatibility as one version matrix. Advance one reviewed revision at a time and retire patches when upstream incorporates them.
- [ ] Inventory linked code, build tools and runtime data separately. Track Skia DEPS, Expat, embedded zlib 1.3.0.1, image codecs, fonts, ICU and external SDL sources. Check upstream advisories and licenses, preserve changes and attribution, and obtain redistribution review for every deliverable. Keep unresolved findings visible.
- [x] Build the local bridge from pinned sources with Kotlin 2.4.21. Provision verified DLL and ICU for both executable variants and Native tests. Stale replacement and three failure cases passed in an isolated file repository.

## 3. Compatibility and samples

- [x] Compare export names, ordinals and imports. Verify the selected Kotlin 2.4.20 KLIBs with the maintained Kotlin 2.4.21 sample and inspect actual loaded DLL and mapped ICU in both variants.
- [ ] Expand ABI coverage to calling conventions, structure sizes, other entry points and independent build hosts.
- [x] Run the standalone Native Canvas application in Debug and Release. Verify rendered frames, RTL, text input, theme, Compose scaling, resizing, SVG and PNG, shutdown and absence of JVM modules in both checks.
- [ ] Verify exact fallback font selection, physical monitor scale changes, IME input and packaged application behavior separately.
- [ ] Windows x64 uses the MinGW target, Bitsycore bindings, a DLL and ICU sidecar. Linux x64/arm64 uses upstream Skiko 0.156.1 and OpenGL. macOS arm64 uses upstream Skiko 0.156.1 and Metal. Audit each platform's native libraries independently. Only Windows has local artifact evidence.

## 4. CI and adoption

- [ ] Start with manual jobs on repository-scoped trusted self-hosted runners, read-only source permissions, pinned actions, no fork PR execution, isolated workers and no publish credentials. Verify input hashes before build. Archive per-platform source, patch, toolchain, dependency, license and output checksum manifests with the SBOM, link map, test logs and loaded modules. Compare independent builds.
- [ ] Retain immutable local test coordinates. Before any wider distribution, review ownership, API policy, signing, update process and rollback. The bridge has a local ID and the original KLIBs keep their vendor coordinates. Assign new KLIB coordinates only for independently maintained builds.
- [ ] After verification, integrate into a separate PrintCare review change. Update the bridge, testSkiko, native receipts, Gradle inventory, SBOM and advisory inputs together. Rebuild Full and Demo separately. Verify actual loaded modules, client ZIPs and custom Setup and reject any wrong vendor or derived identity. Keep Step 15 on hold pending that review.
