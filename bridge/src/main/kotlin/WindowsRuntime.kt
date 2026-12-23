package com.bitsycore.compose.sdl.gradle

import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.Project
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.*
import org.gradle.work.DisableCachingByDefault
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption.REPLACE_EXISTING
import java.security.MessageDigest

private const val RUNTIME = "local.composenative.hardened:skiko-runtime:0.156.1-mingw.1-expat.2.11.0-r2"
private const val DLL = "d3da983988e00634f97001821a10b18bfb8002039e79b2d9e5c39988c4f221f2"
private const val ICU = "d1ebb55298e6f72e483224341c610da5153eb4035fb70dea33aa139b435784fa"

private fun verified(file: File, expected: String): ByteArray {
    val bytes = file.readBytes()
    val hash = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
    if (hash != expected) throw GradleException("Unexpected SHA-256 for ${file.name}")
    return bytes
}

@DisableCachingByDefault(because = "Verify both files at the point of use")
abstract class ProvisionWindowsRuntime : DefaultTask() {
    @get:InputFiles @get:PathSensitive(PathSensitivity.NONE)
    abstract val runtime: ConfigurableFileCollection
    @get:InputFiles @get:PathSensitive(PathSensitivity.NONE)
    abstract val data: ConfigurableFileCollection
    @get:OutputFile abstract val dll: RegularFileProperty
    @get:OutputFile abstract val icu: RegularFileProperty

    @TaskAction fun stage() {
        val binary = verified(runtime.singleFile, DLL)
        val intl = verified(data.singleFile, ICU)
        install(binary, dll.get().asFile, DLL)
        install(intl, icu.get().asFile, ICU)
    }

    private fun install(bytes: ByteArray, target: File, expected: String) {
        val path = target.toPath()
        Files.createDirectories(path.parent)
        val tmp = Files.createTempFile(path.parent, "runtime", ".tmp")
        try {
            Files.write(tmp, bytes)
            Files.move(tmp, path, REPLACE_EXISTING)
            verified(target, expected)
        } finally {
            Files.deleteIfExists(tmp)
        }
    }
}

internal fun installWindowsSkiaDll(inProject: Project) {
    fun artifact(name: String, suffix: String) = inProject.configurations.create(name).apply {
        isCanBeConsumed = false
        isCanBeResolved = true
        isTransitive = false
        dependencies.add(inProject.dependencies.create("$RUNTIME:$suffix"))
    }
    val dll = artifact("hardenedWindowsDll", "windows-x64@dll")
    val icu = artifact("hardenedWindowsIcu", "icu@dat")
    for (variant in listOf("DebugExecutable", "ReleaseExecutable", "DebugTest")) {
        val output = inProject.layout.buildDirectory.dir("bin/mingwX64/${variant.replaceFirstChar { it.lowercaseChar() }}")
        val stage = inProject.tasks.register("provision${variant}MingwX64", ProvisionWindowsRuntime::class.java) { t ->
            t.runtime.from(dll)
            t.data.from(icu)
            t.dll.set(output.map { it.file("skiko-windows-x64.dll") })
            t.icu.set(output.map { it.file("icudtl.dat") })
            t.outputs.upToDateWhen { false }
        }
        val runName = if (variant == "DebugTest") "mingwX64Test" else "run${variant}MingwX64"
        inProject.tasks.matching { it.name == "link${variant}MingwX64" }.configureEach { it.finalizedBy(stage) }
        inProject.tasks.matching { it.name == runName }.configureEach { it.dependsOn(stage) }
    }
}
