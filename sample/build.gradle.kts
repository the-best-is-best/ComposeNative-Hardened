plugins {
    kotlin("multiplatform") version "2.4.21"
    kotlin("plugin.compose") version "2.4.21"
    id("org.jetbrains.compose") version "1.13.0"
    id("local.composenative.hardened.bridge")
}

kotlin {
    mingwX64 {
        binaries.executable { entryPoint = "canvas.main" }
    }
    sourceSets {
        commonMain.dependencies {
            implementation("org.jetbrains.compose.runtime:runtime:${composeDesktopNative.composeRuntime}")
            implementation("org.jetbrains.compose.ui:ui:${composeDesktopNative.compose}")
            implementation("org.jetbrains.compose.foundation:foundation:${composeDesktopNative.compose}")
            implementation("org.jetbrains.compose.material3:material3:${composeDesktopNative.composeMaterial3}")
            implementation("com.bitsycore.compose:desktop-native-window:${composeDesktopNative.version}")
        }
        commonTest.dependencies { implementation(kotlin("test")) }
    }
}
