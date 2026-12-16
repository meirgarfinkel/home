// SPDX-License-Identifier: AGPL-3.0-or-later
// What HomePlay is on every phone (Kotlin Multiplatform): its rules, its YouTube Music reader and, in time, its
// screens. The Android app includes it from its Gradle project; the iPhone app gets it as HomePlayShared.xcframework.
plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("com.android.library")
}

kotlin {
    androidTarget()
    jvm("desktop") // (the tests run here, on any computer)
    listOf(iosArm64(), iosSimulatorArm64()).forEach { it.binaries.framework { baseName = "HomePlayShared" } }
    jvmToolchain(17)

    sourceSets {
        val desktopTest by getting {
            dependencies { implementation("junit:junit:4.13.2") }
        }
    }
}

android {
    namespace = "app.homeplay.shared"
    compileSdk = 35
    defaultConfig { minSdk = 30 }
}
