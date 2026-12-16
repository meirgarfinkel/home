// SPDX-License-Identifier: AGPL-3.0-or-later
// What HomePlay is on every phone (Kotlin Multiplatform): its rules, its YouTube Music reader and, in time, its
// screens. The Android app includes it from its Gradle project; the iPhone app gets it as HomePlayShared.xcframework.
plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("com.android.library")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.compose")
}

kotlin {
    androidTarget()
    jvm("desktop") // (the tests run here, on any computer)
    listOf(iosArm64(), iosSimulatorArm64()).forEach {
        it.binaries.framework {
            baseName = "HomePlayShared"
            isStatic = true // (linked into the app: nothing to embed or sign apart)
        }
    }
    jvmToolchain(17)

    sourceSets {
        commonMain.dependencies {
            api("com.github.MetrolistGroup.innertubex:innertubex:v0.14.0") // YouTube Music (GPL-3.0)
            api(project(":paper"))
            implementation(compose.components.resources) // (so that its icons get their accessors)
        }
        androidMain.dependencies {
            implementation("io.ktor:ktor-client-okhttp:3.6.2")
            implementation("androidx.activity:activity-compose:1.10.1")
        }
        val desktopMain by getting { dependencies { implementation("io.ktor:ktor-client-okhttp:3.6.2") } }
        iosMain.dependencies { implementation("io.ktor:ktor-client-darwin:3.6.2") }
        val desktopTest by getting {
            dependencies { implementation("junit:junit:4.13.2") }
        }
    }
}

android {
    namespace = "app.homeplay.shared"
    compileSdk = 37
    compileSdkMinor = 2
    defaultConfig { minSdk = 30 }
}

compose.resources {
    publicResClass = true
    packageOfResClass = "app.homeplay.resources"
}
