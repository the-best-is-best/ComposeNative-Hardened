pluginManagement {
    includeBuild("../bridge")
    repositories {
        gradlePluginPortal()
        mavenCentral()
        google()
    }
}
dependencyResolutionManagement {
    repositories {
        exclusiveContent {
            forRepository { maven { url = uri("../build/native-repository") } }
            filter { includeGroup("local.composenative.hardened") }
        }
        maven("https://maven.bitsycore.com/releases") {
            content { includeGroupByRegex("com[.]bitsycore.*") }
        }
        google()
        mavenCentral()
    }
}
rootProject.name = "NativeCanvas"
