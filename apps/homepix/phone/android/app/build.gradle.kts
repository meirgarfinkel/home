// SPDX-License-Identifier: AGPL-3.0-or-later
// homepix's Android app. The core (Go: Tailscale, the page's way in, sending) comes in as app/libs/homepixcore.aar,
// built by ../build-core.sh.
import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

// The release key lives outside the repo (~/.config/homepix/release.properties, or HOMEPIX_RELEASE_PROPS): a
// release build without it is unsigned. See release.sh.
val releaseProps =
    Properties().apply {
        val f =
            file(
                System.getenv("HOMEPIX_RELEASE_PROPS")
                    ?: "${System.getProperty("user.home")}/.config/homepix/release.properties",
            )
        if (f.isFile) f.inputStream().use { load(it) }
    }

android {
    namespace = "app.homepix"
    compileSdk = 35

    defaultConfig {
        applicationId = "app.homepix"
        minSdk = 30
        targetSdk = 35
        versionCode = 4
        versionName = "0.4"
    }

    signingConfigs {
        if (releaseProps.containsKey("storeFile")) {
            create("release") {
                storeFile = file(releaseProps.getProperty("storeFile"))
                storePassword = releaseProps.getProperty("storePassword")
                keyAlias = releaseProps.getProperty("keyAlias")
                keyPassword = releaseProps.getProperty("keyPassword")
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }
    buildFeatures { compose = true }
}

dependencies {
    implementation(files("libs/homepixcore.aar"))
    implementation(project(":shell"))
    val bom = platform("androidx.compose:compose-bom:2025.06.00")
    implementation(bom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.browser:browser:1.8.0")
    implementation("androidx.work:work-runtime-ktx:2.10.1")
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303") // (the real org.json in JVM tests; Android's is a stub there)
}
